import argparse
import json
import os
from collections import deque

import yaml

def get_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-map', help='Map yaml, defaults to the one in config.json', default=None)
    parser.add_argument('-max_agents', help='Largest number of agents that will be used', default=15, type=int)
    args = parser.parse_args()
    if args.map is None:
        with open(os.path.join(get_root(), 'config.json'), 'r') as json_file:
            config = json.load(json_file)
        args.map = os.path.join(config['input_path'], config['input_name'])

    with open(os.path.join(get_root(), args.map)) as param_file:
        param = yaml.load(param_file, Loader=yaml.FullLoader)
    w, h = param['map']['dimensions']
    obstacles = set(tuple(o) for o in param['map']['obstacles'])
    endpoints = set()
    n = 0
    for key in ['non_task_endpoints', 'start_locations', 'goal_locations']:
        for loc in param['map'][key]:
            endpoints.add(tuple(loc))
            n += 1

    def where(loc):
        return str(tuple(loc)) + ' (row ' + str(h - 1 - loc[1]) + ' col ' + str(loc[0]) + ')'

    ok = True
    if len(param['map']['non_task_endpoints']) < args.max_agents:
        print('Only', len(param['map']['non_task_endpoints']), 'non task endpoints for', args.max_agents, 'agents')
        ok = False
    if n != len(endpoints):
        print(n - len(endpoints), 'locations are in more than one endpoint list')
        ok = False
    for e in endpoints:
        if e in obstacles or not (0 <= e[0] < w and 0 <= e[1] < h):
            print('Endpoint', where(e), 'is an obstacle or outside the map')
            ok = False

    # Every endpoint must reach every other one without passing through a third endpoint
    failures = []
    for u in sorted(endpoints):
        visited = {u}
        queue = deque([u])
        reached = set()
        while queue:
            x, y = queue.popleft()
            for nb in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]:
                if nb in visited or nb in obstacles or not (0 <= nb[0] < w and 0 <= nb[1] < h):
                    continue
                if nb in endpoints:
                    reached.add(nb)
                else:
                    visited.add(nb)
                    queue.append(nb)
        missing = endpoints - reached - {u}
        if missing:
            failures.append((u, sorted(missing)))
    # Most cut off endpoints first, those r usually the ones to fix
    failures.sort(key=lambda f: -len(f[1]))
    for u, missing in failures[:10]:
        print('From', where(u), 'cannot reach', len(missing), 'endpoints, e.g.', ', '.join(where(m) for m in missing[:3]))
    if len(failures) > 10:
        print('...', len(failures) - 10, 'more endpoints with failures')
    if failures:
        ok = False

    if not ok:
        exit(1)
    print('Well-formed:', len(endpoints), 'endpoints,', len(param['map']['non_task_endpoints']), 'non task endpoints')
