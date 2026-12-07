import argparse
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import yaml

def get_root(): # one folder out (Utils/x.py)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

colors = {'pickup': "#3c87e2", 'delivery': "#ea7c50", 'dock': "#19bc83", 'wall': '#383835', 'floor': '#fcfcfb',
          'grid': '#d8d7d0', 'text': '#1a1a19'}
letters = {'kitchen_locations': 'K', 'pharmacy_locations': 'P', 'supply_locations': 'S', 'room_locations': 'R',
           'nurse_locations': 'N', 'non_task_endpoints': 'E'}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-map', help='Map yaml', default=os.path.join('Environments', 'ward.yaml'))
    parser.add_argument('-output', help='Output png', default=os.path.join('maps', 'ward.png'))
    args = parser.parse_args()

    with open(os.path.join(get_root(), args.map)) as param_file:
        param = yaml.load(param_file, Loader=yaml.FullLoader)
    w, h = param['map']['dimensions']
    fill = {}
    for loc in param['map']['start_locations']:
        fill[tuple(loc)] = colors['pickup']
    for loc in param['map']['goal_locations']:
        fill[tuple(loc)] = colors['delivery']
    for loc in param['map']['non_task_endpoints']:
        fill[tuple(loc)] = colors['dock']
    obstacles = set(tuple(o) for o in param['map']['obstacles'])

    fig, ax = plt.subplots(figsize=(w / 5, h / 5 + 0.8))
    ax.set_facecolor(colors['wall'])
    for x in range(w):
        for y in range(h):
            if (x, y) not in obstacles:
                ax.add_patch(Rectangle((x - 0.5, y - 0.5), 1, 1, facecolor=fill.get((x, y), colors['floor']),
                                       edgecolor=colors['grid'], linewidth=0.5))
    # Letters only there if the yaml came from ascii_to_yaml.py
    for key, letter in letters.items():
        for loc in param['map'].get(key, []):
            ax.text(loc[0], loc[1], letter, ha='center', va='center', fontsize=7, color=colors['text'])
    ax.set_xlim(-0.5, w - 0.5)
    ax.set_ylim(-0.5, h - 0.5)
    ax.set_aspect('equal')
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    handles = [Patch(facecolor=colors['pickup'], label='Pickup: K kitchen, P pharmacy, S supply'),
               Patch(facecolor=colors['delivery'], label='Delivery: R patient room, N nurse station'),
               Patch(facecolor=colors['dock'], label='E robot dock (non-task endpoint)'),
               Patch(facecolor=colors['wall'], label='Wall')]
    ax.legend(handles=handles, loc='upper center', bbox_to_anchor=(0.5, 0), ncol=2, frameon=False, fontsize=8,
              labelcolor=colors['text'])
    fig.savefig(os.path.join(get_root(), args.output), dpi=200, bbox_inches='tight')
    print('Saved', args.output)
