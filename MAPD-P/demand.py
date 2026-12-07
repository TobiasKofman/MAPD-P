import math
import random

import numpy

meal_windows = [(150, 250), (650, 750), (1150, 1250)]


def pickup_rates(param, rate_scale, t):
    # Expected new tasks at each pickup at time t. Uniform for now, step 3 adds weights, meal spikes and urgent tasks
    starts = param['map']['start_locations']
    return {tuple(p): rate_scale / len(starts) for p in starts}


def generate_tasks(param, rate_scale, t_day):
    tasks = []
    for t in range(t_day):
        for p, rate in pickup_rates(param, rate_scale, t).items():
            for i in range(numpy.random.poisson(rate)):
                tasks.append({'start_time': t, 'start': list(p), 'goal': random.choice(param['map']['goal_locations']),
                              'task_name': 'task' + str(len(tasks) + 1), 'urgent': False})
    return tasks


def build_distribution(param, tasks, rate_scale, belief, t_day):
    # After t_day this is all zeros for both beliefs and TP-m2 clips it's window to the array so t_day is long enough
    w, h = param['map']['dimensions']
    task_distribution = numpy.zeros((w, h, t_day), dtype=numpy.float32)
    if belief == 'oracle':
        for task in tasks:
            task_distribution[task['start'][0], task['start'][1], task['start_time']] = 1.0
    elif belief == 'forecast':
        for t in range(t_day):
            for p, rate in pickup_rates(param, rate_scale, t).items():
                task_distribution[p[0], p[1], t] = 1 - math.exp(-rate)
    return task_distribution
