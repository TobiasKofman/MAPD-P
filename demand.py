import math
import random

import numpy

weights = {'kitchen_locations': 1.0, 'supply_locations': 1.0, 'pharmacy_locations': 0.5}
meal_windows = [(150, 250), (650, 750), (1150, 1250)]
meal_factor = 5
urgent_share = 0.1


def in_meal(t):
    return any(a <= t < b for a, b in meal_windows)


def regular_rates(param, rate_scale, t):
    # Expected new regular tasks at each pickup at time = t
    n = len(param['map']['start_locations'])
    rates = {}
    for key, w in weights.items():
        for p in param['map'][key]:
            rates[tuple(p)] = rate_scale * w / n
            if key == 'kitchen_locations' and in_meal(t):
                rates[tuple(p)] *= meal_factor
    return rates


def urgent_rate(param, rate_scale, t_day):
    # Constant rate per pharmacy cell - set so urgent tasks are urgent_share fraction of all tasks in expectation
    regular = sum(sum(regular_rates(param, rate_scale, t).values()) for t in range(t_day))
    return regular * urgent_share / ((1 - urgent_share) * (t_day * len(param['map']['pharmacy_locations'])))


def generate_tasks(param, rate_scale, t_day):
    tasks = []
    u = urgent_rate(param, rate_scale, t_day)
    kitchen = set(tuple(k) for k in param['map']['kitchen_locations'])
    for t in range(t_day):
        for p, rate in regular_rates(param, rate_scale, t).items():
            # Meals only go to patient rooms
            goals = param['map']['room_locations'] if p in kitchen else param['map']['goal_locations']
            for i in range(numpy.random.poisson(rate)):
                tasks.append({'start_time': t, 'start': list(p), 'goal': random.choice(goals),
                              'task_name': 'task' + str(len(tasks) + 1), 'urgent': False})
        for p in param['map']['pharmacy_locations']:
            for i in range(numpy.random.poisson(u)):
                tasks.append({'start_time': t, 'start': list(p), 'goal': random.choice(param['map']['goal_locations']),
                              'task_name': 'task' + str(len(tasks) + 1), 'urgent': True})
    return tasks


def build_distribution(param, tasks, rate_scale, belief, t_day):
    # After t_day: all zeros for both beliefs & TP-m2 clips window to the array so t_day is long enough
    w, h = param['map']['dimensions']
    task_distribution = numpy.zeros((w, h, t_day), dtype=numpy.float32)
    if belief == 'oracle':
        for task in tasks:
            task_distribution[task['start'][0], task['start'][1], task['start_time']] = 1.0
    elif belief == 'forecast':
        # Combined regular+urgent rate from the generator's parameters not the drawn tasks!
        u = urgent_rate(param, rate_scale, t_day)
        pharmacy = set(tuple(p) for p in param['map']['pharmacy_locations'])
        for t in range(t_day):
            for p, rate in regular_rates(param, rate_scale, t).items():
                if p in pharmacy:
                    rate += u
                task_distribution[p[0], p[1], t] = 1 - math.exp(-rate)
    return task_distribution
