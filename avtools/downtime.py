"""
Downtime for the players page: the Player Core tables behind Earn Income,
Craft, Learn a Spell and rune upgrades, and the party's projects (Borbo's
lessons, the cult folios, Aklo...), which are this campaign's own 10-minute
and downtime activities that add up over time.

The tables are rules text, copied from Archives of Nethys (Player Core, Table
4-2 Income Earned, Table 4-3 Learning a Spell, the fundamental rune entries).
The projects' presets live in etc/downtime_projects.json, taken from the GM's
campaign notes; the projects in play are saved by the web app in
DATA_DIR/state/projects.json.
"""

import copy
import re
import uuid

from avtools.data import etc_path, read_json

# Level-based DCs (GM Core table 10-5), level 0-25
LEVEL_DC = [14, 15, 16, 18, 19, 20, 22, 23, 24, 26, 27, 28, 30, 31, 32, 34, 35, 36, 38, 39, 40, 42, 44, 46, 48, 50]
RARITY_DC = {'common': 0, 'uncommon': 2, 'rare': 5, 'unique': 10}

# Table 4-2: Income Earned, per day, in copper. Rows are task levels 0-20, then
# "20 (critical success)"; columns are failed, trained, expert, master, legendary.
RANKS = ('trained', 'expert', 'master', 'legendary')
INCOME = [
    (1, 5, 5, 5, 5),
    (2, 20, 20, 20, 20),
    (4, 30, 30, 30, 30),
    (8, 50, 50, 50, 50),
    (10, 70, 80, 80, 80),
    (20, 90, 100, 100, 100),
    (30, 150, 200, 200, 200),
    (40, 200, 250, 250, 250),
    (50, 250, 300, 300, 300),
    (60, 300, 400, 400, 400),
    (70, 400, 500, 600, 600),
    (80, 500, 600, 800, 800),
    (90, 600, 800, 1000, 1000),
    (100, 700, 1000, 1500, 1500),
    (150, 800, 1500, 2000, 2000),
    (200, 1000, 2000, 2800, 2800),
    (250, 1300, 2500, 3600, 4000),
    (300, 1500, 3000, 4500, 5500),
    (400, 2000, 4500, 7000, 9000),
    (600, 3000, 6000, 10000, 13000),
    (800, 4000, 7500, 15000, 20000),
    (None, 5000, 9000, 17500, 30000),
]

# Table 4-3: Learning a Spell (rank 1 also covers cantrips): price in gp, typical DC
LEARN_SPELL = {1: (2, 15), 2: (6, 18), 3: (16, 20), 4: (36, 23), 5: (70, 26),
               6: (140, 28), 7: (300, 31), 8: (650, 34), 9: (1500, 36), 10: (7000, 41)}

# Fundamental runes, in upgrade order: (name, item level, price in gp, AoN page)
WEAPON_RUNES = {
    'potency': [('none', 0, 0, None), ('+1 weapon potency', 2, 35, '/Equipment.aspx?ID=2830'),
                ('+2 weapon potency', 10, 935, '/Equipment.aspx?ID=2830'),
                ('+3 weapon potency', 16, 8935, '/Equipment.aspx?ID=2830')],
    'striking': [('none', 0, 0, None), ('striking', 4, 65, '/Equipment.aspx?ID=2829'),
                 ('greater striking', 12, 1065, '/Equipment.aspx?ID=2829'),
                 ('major striking', 19, 31065, '/Equipment.aspx?ID=2829')],
}
ARMOR_RUNES = {
    'potency': [('none', 0, 0, None), ('+1 armor potency', 5, 160, '/Equipment.aspx?ID=2785'),
                ('+2 armor potency', 11, 1060, '/Equipment.aspx?ID=2785'),
                ('+3 armor potency', 18, 20560, '/Equipment.aspx?ID=2785')],
    'resilient': [('none', 0, 0, None), ('resilient', 8, 340, '/Equipment.aspx?ID=2786'),
                  ('greater resilient', 14, 3440, '/Equipment.aspx?ID=2786'),
                  ('major resilient', 20, 49440, '/Equipment.aspx?ID=2786')],
}


def income(task_level, rank, result='success'):
    """Copper earned per day of Earn Income (or per extra day of Craft, with your
    level as the task level). rank: trained..legendary; result: critical, success,
    failure, critical failure."""
    if result == 'critical failure':
        return 0
    row = INCOME[max(0, min(20, task_level))]
    if result == 'failure':
        return row[0]
    if result == 'critical':
        row = INCOME[min(21, max(0, task_level) + 1)]
    return row[1 + RANKS.index(rank)]


def rune_upgrade(table, kind, have, want):
    """(price in gp, rune level) to go from one fundamental rune to a better one:
    you pay the difference in Price, and the Craft DC is the new rune's level."""
    runes = table[kind]
    if not 0 <= have < want < len(runes):
        return None
    return runes[want][2] - runes[have][2], runes[want][1]


def tables():
    """Everything the downtime page's calculators need, as plain JSON."""
    return {
        'level_dc': LEVEL_DC, 'rarity_dc': RARITY_DC, 'ranks': RANKS, 'income': INCOME,
        'learn_spell': {str(k): v for k, v in LEARN_SPELL.items()},
        'weapon_runes': WEAPON_RUNES, 'armor_runes': ARMOR_RUNES,
    }


# ------------------------------------------------------------------ projects
# A project counts up: Borbo's steps, folios decoded, words of Aklo. Each has a
# goal, what one try costs and needs, and milestones along the way. "secret"
# milestones read "???" to the players until the party gets there; gm_notes
# never reach the players page.

MAX_PROJECTS = 30
TEXT_FIELDS = {'owner': 60, 'title': 80, 'time': 120, 'check': 160, 'success': 160, 'critical': 160,
               'failure': 160, 'unit': 30, 'notes': 600, 'gm_notes': 1500}
MAX_GOAL = 999
LOG_KEEP = 40


class ProjectError(ValueError):
    """A change that doesn't fit (unknown project, bad value)."""


def presets():
    """{party key: {"name", "projects": [...]}} from etc/downtime_projects.json."""
    return read_json(etc_path('downtime_projects.json'))['parties']


def preset(party, preset_id):
    for p in presets().get(party, {}).get('projects', []):
        if p['id'] == preset_id:
            return p
    raise ProjectError(f'No preset {preset_id} for {party}')


def _text(value, limit):
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:limit]


def _whole(value, low, high, name):
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ProjectError(f'{name} must be a whole number')
    if not low <= value <= high:
        raise ProjectError(f'{name} must be between {low} and {high}')
    return value


def clean_project(raw, project_id=None):
    """A project from the GM's form or a preset, with every field checked."""
    if not isinstance(raw, dict):
        raise ProjectError('Send the project as an object')
    project = {'id': project_id or f'p{uuid.uuid4().hex[:8]}', 'preset': _text(raw.get('preset') or raw.get('id'), 40)}
    for field, limit in TEXT_FIELDS.items():
        project[field] = _text(raw.get(field), limit)
    if not project['title']:
        raise ProjectError('A project needs a title')
    goal = raw.get('goal')
    project['goal'] = _whole(goal, 1, MAX_GOAL, 'goal') if goal not in (None, '', 0) else None
    project['progress'] = _whole(raw.get('progress') or raw.get('start') or 0, 0, MAX_GOAL, 'progress')
    project['draft'] = bool(raw.get('draft'))
    milestones = raw.get('milestones') or []
    if not isinstance(milestones, list) or len(milestones) > 20:
        raise ProjectError('Up to 20 milestones')
    project['milestones'] = sorted(
        ({'at': _whole(m.get('at'), 0, MAX_GOAL, 'milestone'), 'text': _text(m.get('text'), 200),
          'secret': bool(m.get('secret'))} for m in milestones if isinstance(m, dict) and _text(m.get('text'), 200)),
        key=lambda m: m['at'])
    project['log'] = [entry for entry in raw.get('log', []) if isinstance(entry, dict)][-LOG_KEEP:]
    return project


def new_state():
    return {'version': 0, 'projects': []}


def _find(state, project_id):
    for project in state['projects']:
        if project['id'] == project_id:
            return project
    raise ProjectError(f'No such project: {project_id}')


def apply(state, op, when=''):
    """Change the projects: {"op": "add", "party", "preset"} or {"op": "add", "project"},
    {"op": "step", "id", "by", "note"?}, {"op": "edit", "id", "project"},
    {"op": "remove", "id"}, {"op": "move", "id", "by"}. Returns the new state."""
    state = copy.deepcopy(state)
    kind = op.get('op')
    if kind == 'add':
        if len(state['projects']) >= MAX_PROJECTS:
            raise ProjectError(f'Up to {MAX_PROJECTS} projects')
        raw = preset(str(op.get('party')), str(op.get('preset'))) if op.get('preset') else op.get('project')
        state['projects'].append(clean_project(raw))
    elif kind == 'step':
        project = _find(state, op.get('id'))
        by = _whole(op.get('by'), -MAX_GOAL, MAX_GOAL, 'by')
        before = project['progress']
        project['progress'] = max(0, min(project['goal'] or MAX_GOAL, before + by))
        if project['progress'] != before:
            note = _text(op.get('note'), 120)
            project['log'] = (project['log'] + [{'when': when, 'by': project['progress'] - before,
                                                 'progress': project['progress'], 'note': note}])[-LOG_KEEP:]
    elif kind == 'edit':
        project = _find(state, op.get('id'))
        raw = op.get('project')
        if not isinstance(raw, dict):
            raise ProjectError('Send the project as an object')
        edited = clean_project({**project, **raw, 'log': project['log']}, project['id'])
        state['projects'][state['projects'].index(project)] = edited
    elif kind == 'remove':
        state['projects'].remove(_find(state, op.get('id')))
    elif kind == 'move':
        project = _find(state, op.get('id'))
        i = state['projects'].index(project)
        j = max(0, min(len(state['projects']) - 1, i + _whole(op.get('by'), -1, 1, 'by')))
        state['projects'].insert(j, state['projects'].pop(i))
    else:
        raise ProjectError(f'Unknown change: {kind}')
    state['version'] += 1
    return state


def player_view(state):
    """The projects as the players see them: no GM notes, secret milestones hidden until reached."""
    out = []
    for project in state['projects']:
        shown = {k: v for k, v in project.items() if k not in ('gm_notes', 'preset')}
        shown['milestones'] = [m if m['at'] <= project['progress'] or not m['secret'] else {'at': m['at'], 'text': '???', 'secret': True}
                               for m in project['milestones']]
        out.append(shown)
    return {'version': state['version'], 'projects': out}
