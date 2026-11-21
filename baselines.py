"""Static permutation baselines sharing the MILP parser and earliest-start decoder."""
import argparse
import csv
import json
import time
from pathlib import Path
from solve import ROOT, read_instance, metrics, plot


def sequencing_order(p, due, rule):
    jobs = range(len(p))
    if rule == 'FCFS':
        return list(jobs)  # All release times are zero; file order breaks ties.
    if rule == 'SPT':
        return sorted(jobs, key=lambda j: (sum(p[j]), j))
    if rule == 'EDD':
        if due is None:
            raise ValueError('EDD requires due dates')
        return sorted(jobs, key=lambda j: (due[j], j))
    raise ValueError(f'Unknown rule: {rule}')


def evaluate(p, due, rule):
    start = time.perf_counter()
    order = sequencing_order(p, due, rule)
    sequencing_seconds = time.perf_counter()-start
    values, records = metrics(p, order, due)
    elapsed = time.perf_counter()-start
    result = dict(method=rule, jobs=len(p), machines=len(p[0]),
                  order=[j+1 for j in order], sequencing_seconds=sequencing_seconds,
                  sequencing_and_decode_seconds=elapsed, **values)
    return result, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', type=Path)
    parser.add_argument('--data-dir', type=Path, default=ROOT/'data'/'due_dates')
    parser.add_argument('--rules', nargs='+', choices=['FCFS','SPT','EDD'], default=['FCFS','SPT','EDD'])
    parser.add_argument('--plot', action='store_true', help='Also export Gantt charts')
    args = parser.parse_args()
    paths = [args.instance] if args.instance else sorted(args.data_dir.glob('*.txt'), key=lambda p: (int(p.stem.split('_')[0]) if p.stem.split('_')[0].isdigit() else 10**9, p.name))
    if not paths:
        parser.error('No input files found')
    instances = [(path, *read_instance(path)) for path in paths]
    if 'EDD' in args.rules and any(due is None for _,_,due in instances):
        parser.error('EDD requires due dates in every selected file')
    out = ROOT/'results'/'baselines'
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for path, p, due in instances:
        for rule in dict.fromkeys(args.rules):
            result, records = evaluate(p, due, rule)
            result['instance'] = path.name
            stem = f'{path.stem}_{rule}'
            (out/f'{stem}.json').write_text(json.dumps(result, indent=2)+'\n')
            with (out/f'{stem}_schedule.csv').open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(records[0]))
                writer.writeheader(); writer.writerows(records)
            if args.plot:
                plot(records, out/f'{stem}_gantt.png')
            summary.append({k:v for k,v in result.items() if k != 'order'})
    # Separate single-instance and full-batch summaries to avoid accidental overwrites.
    name = f'{paths[0].stem}_summary.csv' if args.instance else 'batch_summary.csv'
    with (out/name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader(); writer.writerows(summary)
    print(f'Evaluated {len(paths)} instances, {len(summary)} schedules. Summary: {out/name}')
    if args.instance:
        for row in summary:
            print(json.dumps(row))


if __name__ == '__main__':
    main()
