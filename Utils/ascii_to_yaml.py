import argparse
import os

import yaml

def get_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# K kitchen, P pharmacy, S supply are pickups. R patient room, N nurse station are deliveries. E robot dock.
types = {'K': 'kitchen_locations', 'P': 'pharmacy_locations', 'S': 'supply_locations',
         'R': 'room_locations', 'N': 'nurse_locations'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-map', help='ASCII map', default=os.path.join('maps', 'ward.txt'))
    parser.add_argument('-output', help='Output yaml', default=os.path.join('Environments', 'ward.yaml'))
    parser.add_argument('-agents', help='Number of agents, placed on the first docks', default=10, type=int)
    args = parser.parse_args()

    with open(os.path.join(get_root(), args.map)) as ascii_map:
        lines = [line.rstrip('\n') for line in ascii_map if line.strip()]
    h = len(lines)
    w = len(lines[0])
    yaml_dic = {'agents': [], 'map': {'dimensions': [w, h], 'obstacles': [], 'non_task_endpoints': [],
                                      'start_locations': [], 'goal_locations': []}}
    for key in types.values():
        yaml_dic['map'][key] = []
    # Same coordinates as map_converter.py: x is the column, y counts up from the bottom row
    for i in range(h):
        for j in range(w):
            c = lines[i][j]
            x, y = j, h - 1 - i
            if c == '#':
                yaml_dic['map']['obstacles'].append((x, y))
            elif c == 'E':
                yaml_dic['map']['non_task_endpoints'].append((x, y))
            elif c in types:
                yaml_dic['map'][types[c]].append([x, y])
                if c in 'KPS':
                    yaml_dic['map']['start_locations'].append([x, y])
                else:
                    yaml_dic['map']['goal_locations'].append([x, y])
            elif c != '.':
                print('Unknown character', c, 'at row', i, 'col', j)
                exit(1)
    if args.agents > len(yaml_dic['map']['non_task_endpoints']):
        print('Not enough docks for', args.agents, 'agents')
        exit(1)
    for i in range(args.agents):
        dock = yaml_dic['map']['non_task_endpoints'][i]
        yaml_dic['agents'].append({'start': [dock[0], dock[1]], 'name': 'agent' + str(i)})

    with open(os.path.join(get_root(), args.output), 'w') as param_file:
        yaml.dump(yaml_dic, param_file, default_flow_style=None, sort_keys=False)

    # Render the yaml back to ASCII to check the coordinate order
    with open(os.path.join(get_root(), args.output)) as param_file:
        param = yaml.load(param_file, Loader=yaml.FullLoader)
    grid = [['.'] * w for _ in range(h)]
    for o in param['map']['obstacles']:
        grid[h - 1 - o[1]][o[0]] = '#'
    for e in param['map']['non_task_endpoints']:
        grid[h - 1 - e[1]][e[0]] = 'E'
    for c, key in types.items():
        for loc in param['map'][key]:
            grid[h - 1 - loc[1]][loc[0]] = c
    rendered = [''.join(row) for row in grid]
    if rendered != lines:
        print('\n'.join(rendered))
        print('Round trip does not match the ASCII map')
        exit(1)
    print('Wrote', args.output, 'with', args.agents, 'agents,', len(param['map']['start_locations']), 'pickups,',
          len(param['map']['goal_locations']), 'deliveries,', len(param['map']['non_task_endpoints']), 'docks')
