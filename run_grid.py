import argparse
import itertools
import json
import multiprocessing
import os
import subprocess
import time
import traceback

from run_experiment import get_root, run

map_yaml = os.path.join('Environments', 'ward.yaml')
beliefs = ['none', 'forecast', 'oracle']
urgencies = ['off', 'L1', 'L2']
fleet_sizes = [5, 10, 15]
rates = [0.05, 0.125]  # low/high from the step 3 calibration
sweep_rates = [0.025, 0.075, 0.1, 0.15]  # extra points for service time vs rate (without urgency)
key_fields = ['map', 'n_agents', 'rate_scale', 'belief', 'urgency', 'seed', 't_day', 'preemption_radius']


def make_configs(seeds, t_day):
    configs = []
    # Seed is the outer loop so partial grid still has every cell
    for seed in range(seeds):
        # Main factorial
        for belief, urgency, n_agents, rate in itertools.product(beliefs, urgencies, fleet_sizes, rates):
            configs.append([n_agents, rate, belief, urgency, seed, 3])
        # Rate sweep for service time vs rate
        for belief, n_agents, rate in itertools.product(beliefs, fleet_sizes, sweep_rates):
            configs.append([n_agents, rate, belief, 'off', seed, 3])
        # Preemption radius 1 sensitivity (each hatch its own zone)
        for belief, n_agents, rate in itertools.product(['forecast', 'oracle'], fleet_sizes, rates):
            configs.append([n_agents, rate, belief, 'off', seed, 1])
    return [dict(zip(key_fields, [map_yaml] + c[:5] + [t_day] + c[5:])) for c in configs]


def key(row):
    return tuple(row[f] for f in key_fields)


def work(config):
    try:
        return run(config['map'], config['n_agents'], config['rate_scale'], config['belief'], config['urgency'],
                   config['seed'], config['t_day'], config['preemption_radius'])
    except Exception:
        return dict(config, error=traceback.format_exc())


def git_version():
    try:
        return subprocess.run(['git', 'describe', '--always', '--dirty'], cwd=get_root(), capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-seeds', help='Seeds 0..seeds-1 for every cell', default=20, type=int)
    parser.add_argument('-t_day', help='Tasks are released in [0, t_day)', default=1500, type=int)
    parser.add_argument('-workers', help='Parallel runs', default=max(1, os.cpu_count() - 2), type=int)
    parser.add_argument('-out', help='Results as json lines, finished runs are skipped on restart',
                        default=os.path.join('results', 'grid.jsonl'))
    args = parser.parse_args()

    out = os.path.join(get_root(), args.out)
    errors_name = os.path.splitext(args.out)[0] + '_errors.jsonl'
    errors = os.path.join(get_root(), errors_name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    done = set()
    if os.path.exists(out):
        with open(out) as out_file:
            done = set(key(json.loads(line)) for line in out_file if line.strip())
    todo = [c for c in make_configs(args.seeds, args.t_day) if key(c) not in done]
    version = git_version()
    print('Code', version, '-', len(done), 'runs already in', args.out, '-', len(todo), 'to do on',
          args.workers, 'workers', flush=True)

    start = time.time()
    n_errors = 0
    n_incomplete = 0
    with multiprocessing.Pool(args.workers) as pool, open(out, 'a') as out_file:
        for i, result in enumerate(pool.imap_unordered(work, todo), 1):
            result['code_version'] = version
            if 'error' in result:
                # Collisions and crashes go to a separate file so plots only see good runs
                n_errors += 1
                print('ERROR', key(result), result['error'].strip().splitlines()[-1], flush=True)
                with open(errors, 'a') as error_file:
                    error_file.write(json.dumps(result) + '\n')
                continue
            n_incomplete += not result['completed_all']
            out_file.write(json.dumps(result) + '\n')
            out_file.flush()
            if i % 100 == 0 or i == len(todo):
                elapsed = time.time() - start
                print(i, '/', len(todo), 'done,', round(elapsed / 60, 1), 'min,', 'eta',
                      round(elapsed / i * (len(todo) - i) / 60, 1), 'min', flush=True)
    print('Finished:', n_errors, 'errors (see', errors_name + '),', n_incomplete, 'runs hit the step cap')
