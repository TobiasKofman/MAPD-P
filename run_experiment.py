import argparse
import json
import os
import random

import numpy
import yaml

import demand
from Simulation.TP_with_recovery import TokenPassingRecovery
from Simulation.simulation_new_recovery import SimulationNewRecovery


def get_root():
    return os.path.dirname(os.path.abspath(__file__))


def check_collisions(actual_paths):
    names = list(actual_paths.keys())
    for t in range(len(actual_paths[names[0]])):
        now = {}
        moves = {}
        for name in names:
            a = (actual_paths[name][t]['x'], actual_paths[name][t]['y'])
            if a in now:
                raise RuntimeError('Vertex collision ' + now[a] + ' ' + name + ' at ' + str(a) + ' time ' + str(t))
            now[a] = name
            if t + 1 < len(actual_paths[name]):
                b = (actual_paths[name][t + 1]['x'], actual_paths[name][t + 1]['y'])
                if a != b and (b, a) in moves:
                    raise RuntimeError('Edge collision ' + moves[(b, a)] + ' ' + name + ' at ' + str(a) + ' time ' + str(t))
                moves[(a, b)] = name


def mean_or_none(values):
    return float(numpy.mean(values)) if values else None


def p95_or_none(values):
    return float(numpy.percentile(values, 95)) if values else None


def run(map_yaml, n_agents, rate_scale, belief, urgency, seed, t_day=1500, preemption_radius=3, visual=False):
    if belief not in ['none', 'forecast', 'oracle']:
        raise ValueError('Unknown belief ' + belief)
    if urgency not in ['off', 'L1', 'L2']:
        raise ValueError('Unknown urgency ' + urgency)
    random.seed(seed)
    numpy.random.seed(seed)
    with open(os.path.join(get_root(), map_yaml)) as param_file:
        param = yaml.load(param_file, Loader=yaml.FullLoader)
    dimensions = param['map']['dimensions']
    non_task_endpoints = param['map']['non_task_endpoints']
    agents = []
    for i in range(n_agents):
        agents.append({'start': list(non_task_endpoints[i]), 'name': 'agent' + str(i)})
    # rate_scale is calibrated for 10 agents. scale with the fleet so low/high mean about the same load per agent
    task_rate = rate_scale * n_agents / 10
    # Tasks drawn first so every belief / urgency with the same seed and fleet size gets same tasks
    tasks = demand.generate_tasks(param, task_rate, t_day)
    if belief == 'none':
        task_distribution = numpy.zeros((dimensions[0], dimensions[1], 1), dtype=numpy.float32)
    else:
        task_distribution = demand.build_distribution(param, tasks, task_rate, belief, t_day)
    m2 = belief != 'none'

    simulation = SimulationNewRecovery(tasks, agents, task_distribution)
    tp = TokenPassingRecovery(agents, dimensions, param['map']['obstacles'], non_task_endpoints, simulation,
                              param['map']['start_locations'], a_star_max_iter=5000, path_2_modified=m2,
                              preemption_radius=preemption_radius if m2 else 0,
                              preemption_duration=3 if m2 else 0, urgency=urgency)
    max_time = 10 * t_day
    busy = 0
    while tp.get_completed_tasks() != len(tasks) and simulation.get_time() < max_time:
        simulation.time_forward(tp)
        if simulation.get_time() <= t_day:
            for assignment in tp.get_token()['agents_to_tasks'].values():
                if assignment['task_name'] not in ['test', 'safe_idle']:
                    busy += 1
    check_collisions(simulation.get_actual_paths())

    token = tp.get_token()
    service = {}
    for name, end in token['completed_tasks_times'].items():
        service[name] = end - token['start_tasks_times'][name]
    kitchen = set(tuple(k) for k in param['map'].get('kitchen_locations', []))
    urgent, nonurgent, meal = [], [], []
    for task in tasks:
        if task['task_name'] not in service:
            continue
        s = service[task['task_name']]
        if task['urgent']:
            urgent.append(s)
        else:
            nonurgent.append(s)
        if tuple(task['start']) in kitchen and demand.in_meal(task['start_time']):
            meal.append(s)
    steps = max(simulation.get_time(), 1)
    result = {'map': map_yaml, 'n_agents': n_agents, 'rate_scale': rate_scale, 'task_rate': task_rate,
              'belief': belief, 'urgency': urgency,
              'seed': seed, 't_day': t_day, 'preemption_radius': preemption_radius, 'n_tasks': len(tasks), 'n_urgent': sum(t['urgent'] for t in tasks),
              'completed_all': len(service) == len(tasks),
              'service_time_mean': mean_or_none(list(service.values())),
              'service_time_p95': p95_or_none(list(service.values())),
              'urgent_service_mean': mean_or_none(urgent), 'urgent_service_p95': p95_or_none(urgent),
              'nonurgent_service_mean': mean_or_none(nonurgent),
              'makespan': max(token['completed_tasks_times'].values(), default=0),
              'runtime_ms_per_step': simulation.get_algo_time() / steps * 1000,
              'throughput': 100 * sum(1 for end in token['completed_tasks_times'].values() if end < t_day) / t_day,
              'meal_window_service_mean': mean_or_none(meal),
              'utilization': busy / (n_agents * min(steps, t_day))}

    if visual:
        # Same files demo.py writes, for Utils/visualize.py
        param['agents'] = agents
        param['tasks'] = tasks
        with open(os.path.join(get_root(), map_yaml + '_visual'), 'w') as param_file:
            yaml.safe_dump(param, param_file)
        with open(os.path.join(get_root(), 'output.yaml'), 'w') as output_yaml:
            yaml.safe_dump({'schedule': simulation.get_actual_paths(),
                            'completed_tasks_times': token['completed_tasks_times']}, output_yaml)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-map', help='Map yaml', default=os.path.join('Environments', 'ward.yaml'))
    parser.add_argument('-agents', help='Number of agents', default=10, type=int)
    parser.add_argument('-rate_scale', help='Base task rate for 10 agents, scaled by agents / 10, see demand.py',
                        default=0.1, type=float)
    parser.add_argument('-belief', help='Task distribution given to TP-m2', default='none',
                        choices=['none', 'forecast', 'oracle'])
    parser.add_argument('-urgency', help='Urgent task rule', default='off', choices=['off', 'L1', 'L2'])
    parser.add_argument('-seed', help='Random seed', default=0, type=int)
    parser.add_argument('-t_day', help='Tasks are released in [0, t_day)', default=1500, type=int)
    parser.add_argument('-preemption_radius', help='TP-m2 preemption radius', default=3, type=int)
    parser.add_argument('-visual', help='Write output.yaml and the map for Utils/visualize.py', default=False,
                        action='store_true')
    parser.add_argument('-out', help='Append the result as a json line to this file', default=None)
    args = parser.parse_args()

    result = run(args.map, args.agents, args.rate_scale, args.belief, args.urgency, args.seed, args.t_day,
                 args.preemption_radius, args.visual)
    print(json.dumps(result))
    if args.out is not None:
        os.makedirs(os.path.dirname(os.path.join(get_root(), args.out)), exist_ok=True)
        with open(os.path.join(get_root(), args.out), 'a') as out_file:
            out_file.write(json.dumps(result) + '\n')
