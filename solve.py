"""Position-based PFSP MILP. Internal indices are zero-based; exports are one-based."""
import argparse
import csv
import itertools
import json
import time
from pathlib import Path
from ortools.linear_solver import pywraplp

ROOT = Path(__file__).resolve().parent


def read_instance(path):
    lines = [line.strip() for line in Path(path).read_text().splitlines() if line.strip()]
    n, m = map(int, lines[0].split())
    if n <= 0 or m <= 0 or len(lines) < n + 1:
        raise ValueError('Invalid instance dimensions')
    p = []
    for line in lines[1:n+1]:
        row = list(map(int, line.split()))
        if len(row) != 2*m or row[::2] != list(range(m)) or any(v <= 0 for v in row[1::2]):
            raise ValueError('Expected positive machine/time pairs in fixed route order')
        p.append(row[1::2])
    tail = lines[n+1:]
    due = None
    if tail:
        if tail[0].lower() != 'duedate':
            raise ValueError('Expected Duedate section')
        due = [int(value) for line in tail[1:] for value in line.split()]
        if len(due) != n or any(d < 0 for d in due):
            raise ValueError('Expected one nonnegative due date per job')
    return p, due


def metrics(p, order, due=None):
    makespan, records = schedule(p, order)
    completion = [0]*len(p)
    for row in records:
        completion[row['job']-1] = max(completion[row['job']-1], row['end'])
    values = dict(makespan=makespan)
    if due is not None:
        tardiness = [max(0, c-d) for c, d in zip(completion, due)]
        values.update(total_tardiness=sum(tardiness), tardy_jobs=sum(t > 0 for t in tardiness),
                      maximum_lateness=max(c-d for c,d in zip(completion,due)))
        for row in records:
            j = row['job']-1
            row.update(due_date=due[j], job_completion=completion[j], job_tardiness=tardiness[j])
    return values, records


def schedule(p, order):
    """Independent earliest-start decoder, also reusable by future RL/baselines."""
    if sorted(order) != list(range(len(p))):
        raise ValueError('Order must be a permutation of every job')
    available = [0] * len(p[0])
    records = []
    for r, j in enumerate(order):
        previous = 0
        for k, duration in enumerate(p[j]):
            start = max(previous, available[k])
            end = start + duration
            records.append(dict(position=r+1, job=j+1, machine=k+1, start=start, duration=duration, end=end))
            previous = available[k] = end
    return available[-1], records


def solve(p, seconds=60, lp_path=None, due=None, objective="makespan"):
    if seconds <= 0:
        raise ValueError('Time limit must be positive')
    n, m = len(p), len(p[0])
    if objective not in ('makespan', 'total_tardiness'):
        raise ValueError('Unknown objective')
    if due is not None and (len(due) != n or any(d < 0 for d in due)):
        raise ValueError('Invalid due dates')
    if objective == 'total_tardiness' and due is None:
        raise ValueError('Total tardiness requires due dates')
    solver = pywraplp.Solver.CreateSolver('SCIP')
    if solver is None:
        raise RuntimeError('SCIP backend unavailable')
    solver.SetNumThreads(1)
    solver.SetTimeLimit(round(seconds*1000))
    solver.SetSolverSpecificParametersAsString('randomization/randomseedshift = 0')
    horizon = sum(map(sum, p))
    x = [[solver.BoolVar(f'x_{j+1}_{r+1}') for r in range(n)] for j in range(n)]
    c = [[solver.NumVar(0, horizon, f'C_{r+1}_{k+1}') for k in range(m)] for r in range(n)]
    for j in range(n):
        solver.Add(sum(x[j]) == 1)
    for r in range(n):
        solver.Add(sum(x[j][r] for j in range(n)) == 1)
        for k in range(m):
            q = sum(p[j][k]*x[j][r] for j in range(n))
            solver.Add(c[r][k] >= (c[r-1][k] if r else 0) + q)
            solver.Add(c[r][k] >= (c[r][k-1] if k else 0) + q)
    if objective == 'total_tardiness':
        t = [solver.NumVar(0, horizon, f'T_{r+1}') for r in range(n)]
        for r in range(n):
            solver.Add(t[r] >= c[r][-1] - sum(due[j]*x[j][r] for j in range(n)))
        solver.Minimize(sum(t))
    else:
        solver.Minimize(c[-1][-1])
    # Supply a valid initial permutation, not a restriction on the search.
    hint_order = sorted(range(n), key=lambda j: (due[j], j)) if due is not None else list(range(n))
    _, hint_records = schedule(p, hint_order)
    hint_values = { (row['position']-1, row['machine']-1): row['end'] for row in hint_records }
    hint_vars, hint_vals = [], []
    for j in range(n):
        for r in range(n):
            hint_vars.append(x[j][r]); hint_vals.append(int(hint_order[r] == j))
    for r in range(n):
        for k in range(m):
            hint_vars.append(c[r][k]); hint_vals.append(hint_values[r,k])
    if objective == 'total_tardiness':
        hint_vars.extend(t)
        hint_vals.extend(max(0, hint_values[r,m-1]-due[hint_order[r]]) for r in range(n))
    solver.SetHint(hint_vars, hint_vals)
    if lp_path:
        Path(lp_path).write_text(solver.ExportModelAsLpFormat(False))
    start = time.perf_counter()
    status = solver.Solve()
    elapsed = time.perf_counter()-start
    names = {solver.OPTIMAL:'OPTIMAL', solver.FEASIBLE:'FEASIBLE', solver.INFEASIBLE:'INFEASIBLE', solver.UNBOUNDED:'UNBOUNDED', solver.ABNORMAL:'ABNORMAL', solver.NOT_SOLVED:'NOT_SOLVED'}
    result = dict(objective=objective, status=names.get(status, str(status)), jobs=n, machines=m, solve_seconds=elapsed,
                  time_limit_seconds=seconds, threads=1, solver=solver.SolverVersion(),
                  variables=solver.NumVariables(), constraints=solver.NumConstraints())
    if status not in (solver.OPTIMAL, solver.FEASIBLE):
        return result, []
    if not solver.VerifySolution(1e-6, True):
        raise AssertionError('Solver solution verification failed')
    order = [max(range(n), key=lambda j: x[j][r].solution_value()) for r in range(n)]
    values, records = metrics(p, order, due)
    solver_objective = solver.Objective().Value()
    decoded_objective = values[objective]
    if decoded_objective > solver_objective + 1e-5:
        raise AssertionError('Independent schedule is worse than MILP objective')
    if status == solver.OPTIMAL and abs(decoded_objective-solver_objective) > 1e-5:
        raise AssertionError('Optimal objective disagrees with independent decoder')
    bound = solver.Objective().BestBound()
    if bound > decoded_objective + 1e-5:
        raise AssertionError('Bound exceeds feasible objective')
    result.update(values)
    result.update(order=[j+1 for j in order], objective_value=decoded_objective,
                  solver_objective=solver_objective, lower_bound=bound,
                  relative_gap=max(0, (decoded_objective-bound)/max(abs(decoded_objective), 1e-10)),
                  independently_verified=True)
    return result, records


def validate():
    import random
    rng = random.Random(20261121)
    cases = [[[3,2],[2,4],[4,1]], [[7]], [[2,3,1]], [[2],[4],[1]], [[2,2],[2,2],[2,2]]]
    cases += [[[rng.randint(1,20) for _ in range(m)] for _ in range(n)] for n,m in [(4,3),(5,3),(6,4)]]
    checks = []
    for p in cases:
        due = [rng.randint(0, sum(map(sum, p))+5) for _ in p]
        for objective in ('makespan', 'total_tardiness'):
            expected = min(metrics(p, order, due)[0][objective] for order in itertools.permutations(range(len(p))))
            result, _ = solve(p, 30, due=due, objective=objective)
            assert result['status'] == 'OPTIMAL' and result['objective_value'] == expected
            checks.append(dict(jobs=len(p), machines=len(p[0]), objective=objective,
                               exhaustive_optimum=expected, passed=True))
    return checks


def plot(records, path):
    import os
    os.environ.setdefault('MPLCONFIGDIR', '/tmp/flowshop-matplotlib')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(12,4))
    for row in records:
        color = plt.get_cmap('tab20')((row['job']-1)%20)
        ax.barh(row['machine'], row['duration'], left=row['start'], color=color, edgecolor='white')
        ax.text(row['start']+row['duration']/2, row['machine'], str(row['job']), ha='center', va='center', fontsize=7)
    ax.set(xlabel='Time (benchmark units)', ylabel='Machine', title='PFSP schedule (labels: job IDs)', yticks=sorted({r['machine'] for r in records}))
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description='PFSP MILP with makespan or total tardiness objective')
    parser.add_argument('--instance', type=Path)
    parser.add_argument('--data-dir', type=Path, default=ROOT/'data'/'due_dates')
    parser.add_argument('--objective', choices=['makespan', 'total_tardiness', 'both'], default='makespan')
    parser.add_argument('--time-limit', type=float, default=60)
    parser.add_argument('--validate', action='store_true')
    parser.add_argument('--validate-only', action='store_true')
    parser.add_argument('--check-data', action='store_true', help='Validate input files without solving')
    args = parser.parse_args()
    out = ROOT/'results'/'due_dates'
    out.mkdir(parents=True, exist_ok=True)
    if args.validate or args.validate_only:
        checks = validate()
        (out/'validation.json').write_text(json.dumps(checks, indent=2)+'\n')
        print(f'Passed {len(checks)} exhaustive model/objective validation checks')
        if args.validate_only:
            return
    paths = [args.instance] if args.instance else sorted(args.data_dir.glob('*.txt'), key=lambda p: (int(p.stem.split('_')[0]) if p.stem.split('_')[0].isdigit() else 10**9, p.name))
    if not paths:
        parser.error('No instance files found')
    inventory = []
    # Parse all inputs before starting any costly solve.
    instances = [(path, *read_instance(path)) for path in paths]
    for path, p, due in instances:
        inventory.append(dict(instance=path.name, jobs=len(p), machines=len(p[0]), has_due_dates=due is not None))
    if args.check_data:
        (out/'inventory.json').write_text(json.dumps(inventory, indent=2)+'\n')
        print(f'Validated {len(inventory)} files; {sum(r["has_due_dates"] for r in inventory)} contain due dates')
        return
    objectives = ['makespan', 'total_tardiness'] if args.objective == 'both' else [args.objective]
    if 'total_tardiness' in objectives and any(due is None for _, _, due in instances):
        parser.error('Selected objective requires due dates in every input file')
    for path, p, due in instances:
        for objective in objectives:
            stem = f'{path.stem}_{objective}'
            result, records = solve(p, args.time_limit, out/f'{stem}.lp', due, objective)
            result['instance'] = path.name
            (out/f'{stem}.json').write_text(json.dumps(result, indent=2)+'\n')
            csv_path, png_path = out/f'{stem}_schedule.csv', out/f'{stem}_gantt.png'
            if records:
                with csv_path.open('w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=list(records[0]))
                    writer.writeheader(); writer.writerows(records)
                plot(records, png_path)
            else:
                csv_path.unlink(missing_ok=True); png_path.unlink(missing_ok=True)
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
