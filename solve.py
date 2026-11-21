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
    rows = [list(map(int, line.split())) for line in Path(path).read_text().splitlines() if line.strip()]
    n, m = rows[0]
    if n <= 0 or m <= 0 or len(rows) != n + 1:
        raise ValueError('Invalid instance dimensions')
    p = []
    for row in rows[1:]:
        if len(row) != 2*m or row[::2] != list(range(m)) or any(v <= 0 for v in row[1::2]):
            raise ValueError('Expected positive machine/time pairs in fixed route order')
        p.append(row[1::2])
    return p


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


def solve(p, seconds=60, lp_path=None):
    if seconds <= 0:
        raise ValueError('Time limit must be positive')
    n, m = len(p), len(p[0])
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
    solver.Minimize(c[-1][-1])
    if lp_path:
        Path(lp_path).write_text(solver.ExportModelAsLpFormat(False))
    start = time.perf_counter()
    status = solver.Solve()
    elapsed = time.perf_counter()-start
    names = {solver.OPTIMAL:'OPTIMAL', solver.FEASIBLE:'FEASIBLE', solver.INFEASIBLE:'INFEASIBLE', solver.UNBOUNDED:'UNBOUNDED', solver.ABNORMAL:'ABNORMAL', solver.NOT_SOLVED:'NOT_SOLVED'}
    result = dict(status=names.get(status, str(status)), jobs=n, machines=m, solve_seconds=elapsed,
                  time_limit_seconds=seconds, threads=1, solver=solver.SolverVersion(),
                  variables=solver.NumVariables(), constraints=solver.NumConstraints())
    if status not in (solver.OPTIMAL, solver.FEASIBLE):
        return result, []
    if not solver.VerifySolution(1e-6, True):
        raise AssertionError('Solver solution verification failed')
    order = [max(range(n), key=lambda j: x[j][r].solution_value()) for r in range(n)]
    makespan, records = schedule(p, order)
    objective = solver.Objective().Value()
    if abs(makespan-objective) > 1e-5:
        raise AssertionError('Independent schedule disagrees with MILP objective')
    bound = solver.Objective().BestBound()
    result.update(order=[j+1 for j in order], makespan=makespan, lower_bound=bound,
                  relative_gap=max(0, (objective-bound)/max(abs(objective), 1e-10)),
                  independently_verified=True)
    return result, records


def validate():
    import random
    rng = random.Random(20261121)
    cases = [[[3,2],[2,4],[4,1]], [[7]], [[2,3,1]], [[2],[4],[1]], [[2,2],[2,2],[2,2]]]
    cases += [[[rng.randint(1,20) for _ in range(m)] for _ in range(n)] for n,m in [(4,3),(5,3),(6,4)]]
    checks = []
    for p in cases:
        expected = min(schedule(p, order)[0] for order in itertools.permutations(range(len(p))))
        result, _ = solve(p, 30)
        assert result['status'] == 'OPTIMAL' and result['makespan'] == expected
        checks.append(dict(jobs=len(p), machines=len(p[0]), exhaustive_optimum=expected, passed=True))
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
    parser = argparse.ArgumentParser()
    parser.add_argument('--instance', type=Path)
    parser.add_argument('--time-limit', type=float, default=60)
    parser.add_argument('--validate', action='store_true')
    args = parser.parse_args()
    out = ROOT/'results'
    out.mkdir(exist_ok=True)
    if args.validate:
        checks = validate()
        (out/'validation.json').write_text(json.dumps(checks, indent=2)+'\n')
        print(f'Passed {len(checks)} exhaustive validation cases')
    paths = [args.instance] if args.instance else sorted((ROOT/'data').glob('VFR*.txt'))
    for path in paths:
        result, records = solve(read_instance(path), args.time_limit, out/f'{path.stem}.lp')
        result['instance'] = path.name
        (out/f'{path.stem}.json').write_text(json.dumps(result, indent=2)+'\n')
        if records:
            with (out/f'{path.stem}_schedule.csv').open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
            plot(records, out/f'{path.stem}_gantt.png')
        print(json.dumps(result))


if __name__ == '__main__':
    main()
