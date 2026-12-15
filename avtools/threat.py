"""
The threat bowl: a prototype replacement for the dice jar, run on phones.

Time and noise drop beads into a bowl (1 per 10 minutes, 2 for noise, up to
CAP). The GM spends beads on a fixed set of abilities (ABILITIES). Each deals
an event of its type from the party's floor out of the full event pool: the
floor's ecology (fights, hazards, events) and the event templates. A shuffle
bag per floor and type deals every event once before any repeats, and
templates or hazards more than LEVEL_REACH above the party are left out.

A played card arrives in two steps. While it's INCOMING the players see only
its kind and its Sign (a sound, a track, a smell) and can push back with
Prepared tokens; then the GM reveals it, runs it, and marks it done. What
tokens buy is TOKEN_USES, shown the same way on both screens.

The state is a plain dict (saved by the web app as DATA_DIR/state/threat.json)
and every change goes through apply(state, op, table). `table` carries what
the GM's session owns: floor, party level and size, and Prepared tokens (which
apply() may spend). Ops in PLAYER_OPS are the only ones players may send.
"""

import copy
import random
import time

from avtools import data
from avtools.dungeon_turn import no_residents_event
from avtools.ecology import build_ecology_combat_event, build_ecology_threat_event

CAP = 12            # the bowl holds this many; past it, beads spill and are lost
LOG_KEEP = 25
LEVEL_REACH = 3     # leave out templates and hazards more than this many levels above the party
ECOLOGY_THREAT_SHARE = 0.7   # a threat comes from the floor's own hazards and events this often

# The GM's abilities, always available, in the order the GM page shows them
ABILITIES = [
    {'key': 'complication', 'label': 'Complication', 'cost': 3, 'kind': 'complication'},
    {'key': 'dilemma', 'label': 'Dilemma', 'cost': 3, 'kind': 'dilemma'},
    {'key': 'threat', 'label': 'Threat', 'cost': 5, 'kind': 'threat'},
    {'key': 'fight', 'label': 'Fight', 'cost': 8, 'kind': 'fight', 'tier': 'Low'},
    {'key': 'big_fight', 'label': 'Big fight', 'cost': 12, 'kind': 'fight', 'tier': 'Moderate'},
]
ABILITY = {a['key']: a for a in ABILITIES}

SNEAK_MIN = 4       # sneaking past needs at least this many tokens, and spends them all

# What Prepared tokens buy: one list, shown on both screens
TOKEN_USES = [
    {'op': 'take_bead', 'label': 'Remove a bead', 'cost': 1, 'when': 'Any time',
     'short': '10 minutes back', 'does': 'Take one bead out of the bowl: 10 minutes back.'},
    # The counterspell: it erases a card outright, so it takes every token the party holds
    {'op': 'sneak', 'label': 'Sneak past', 'cost': SNEAK_MIN, 'all': True, 'when': 'When a warning appears',
     'short': 'It never happens. Costs ALL your tokens',
     'does': f'The incoming card never happens. Costs every token the party holds (at least {SNEAK_MIN}).'},
    # Steps the incoming card down one ability (ABILITIES order); the lowest fizzles out
    {'op': 'downgrade', 'label': 'Downgrade', 'cost': 2, 'when': 'When a warning appears',
     'short': 'It becomes the step below',
     'does': ('The incoming card becomes the ability below it: a big fight becomes a fight, a fight a threat, '
              'a threat a dilemma, a dilemma a complication. A complication fizzles out.')},
    # Priced like a bead: an Opportunity pays about a coin flip at ~20 gp or an edge (measured over the pool)
    {'op': 'opening', 'label': 'Find an opening', 'cost': 1, 'when': 'Any time',
     'short': 'A shortcut, a cache, an ally', 'does': 'Draw an Opportunity from this floor: a shortcut, a cache, an ally.'},
]
TOKEN_COST = {u['op']: u['cost'] for u in TOKEN_USES}

# How the party earns Prepared tokens (docs/DUNGEON_EXPLORATION_GUIDE.md), for the
# players' "Earn a token" button and its help. `beads` is the time it costs.
EARN_WAYS = [
    {'key': 'scout', 'label': 'Scouted ahead', 'beads': 0, 'rule': 'Scout (exploration activity): +1 token.'},
    {'key': 'cover_tracks', 'label': 'Covered our tracks', 'beads': 0, 'rule': 'Cover Tracks (exploration activity): +1 token.'},
    {'key': 'track', 'label': 'Tracked something', 'beads': 0, 'rule': 'Track (exploration activity): +1 token.'},
    {'key': 'prepare', 'label': 'Prepared a fallback', 'beads': 1,
     'rule': 'Tactical Preparation: a safe spot and no fight coming. Spend 10 minutes (+1 bead) preparing fallback plans: +1 token.'},
    {'key': 'thorough', 'label': 'Took the thorough option', 'beads': 0,
     'rule': 'Thorough Analysis: when an event offers a quick or a thorough option, the thorough one also gives +1 token.'},
    {'key': 'information', 'label': 'Gathered good information', 'beads': 0,
     'rule': 'Efficient Information Gathering: succeed at gathering information or help: +1 token.'},
]
EARN = {w['key']: w for w in EARN_WAYS}
TOKEN_MAX = 9       # the session keeps 0-9
PLAYER_OPS = set(TOKEN_COST) | {'earn'}

CATEGORY = {'fight': 'COMBAT', 'threat': 'ACTIVE_THREAT', 'complication': 'COMPLICATION', 'dilemma': 'DILEMMA',
            'opportunity': 'OPPORTUNITY'}

# Every floor entry and live template has its own `sign`; these only cover the
# no-residents fallback fight and anything added later without one
GENERIC_SIGNS = {
    'fight': 'Something that lives down here is moving your way.',
    'threat': 'Something about the way ahead feels wrong.',
    'complication': 'The way ahead looks like it will cost you time.',
    'dilemma': 'Someone, or something, ahead is going to make you choose.',
}


class ThreatError(ValueError):
    """A change that doesn't fit the table (not enough beads or tokens, nothing incoming)."""


def new_state():
    return {'version': 0, 'bowl': 0, 'open': False, 'card': None, 'opportunity': None, 'used': {}, 'log': []}


# -------------------------------------------------------------- the pool

def _floor_name(floor):
    return data.floor_ecology()[floor]['name']


def _template_level(template):
    levels = [r.get('level') for r in (template.get('creature_reference') or {}).values() if isinstance(r, dict)]
    levels = [l for l in levels if isinstance(l, int)]
    return max(levels) if levels else None


def _in_reach(level, party_level):
    return level is None or level <= party_level + LEVEL_REACH


def candidates(kind, table):
    """Everything this floor can deal for a kind, as [(id, source)], party level applied.
    source is ('ecology', entry) or ('template', template)."""
    floor, level = table['floor'], table['party_level']
    entries = data.floor_ecology()[floor]['entries']
    if kind == 'fight':
        return [(e['id'], ('ecology', e)) for e in entries if e['kind'] == 'creature']
    found = []
    if kind == 'threat':
        found = [(e['id'], ('ecology', e)) for e in entries
                 if e['kind'] in ('hazard', 'event') and _in_reach(e.get('level'), level)]
    for template in data.events()[CATEGORY[kind]]:
        if template.get('retired') or template.get('floor', 0) not in (0, floor):
            continue
        if _in_reach(_template_level(template), level):
            found.append((f"t:{template['title']}", ('template', template)))
    return found


ECOLOGY_KIND = {'creature': 'fight', 'hazard': 'threat', 'event': 'threat'}
_META = {'id', 'kind', 'title', 'floor', 'level', 'weight', 'retired', 'creature', 'max_count', 'group',
         'creature_reference'}


def _creature_line(name, count=None):
    stats = data.find_creature(data.creatures(), name) or {}
    url = stats.get('url')
    return {'name': name, 'count': count, 'level': stats.get('level'), 'hp': stats.get('hp'),
            'ac': stats.get('ac'), 'url': data.AON_BASE + url if url and url.startswith('/') else url}


def catalog(state=None):
    """Every card the bowl can deal, for the GM's event viewer: floor ecology entries
    and live templates, each with the id its shuffle bag uses (`dealt` lists the floors
    where it has been dealt since that bag last refilled)."""
    used = (state or {}).get('used', {})
    out = []

    def add(item_id, source, kind, floor, record, level, creatures):
        dealt = sorted(int(key.split(':')[0]) for key, ids in used.items()
                       if key.endswith(f':{kind}') and item_id in ids)
        out.append({'id': item_id, 'source': source, 'kind': kind, 'floor': floor,
                    'floor_name': _floor_name(floor) if floor else 'Any floor',
                    'title': record['title'], 'level': level, 'weight': record.get('weight'),
                    # Ecology fights are sized to the party, so only the rest can be out of reach
                    'reach_applies': not (source == 'ecology' and kind == 'fight'),
                    'creatures': creatures, 'dealt': dealt,
                    'fields': {k: v for k, v in record.items() if k not in _META}})

    for floor, info in sorted(data.floor_ecology().items()):
        for entry in info['entries']:
            kind = ECOLOGY_KIND.get(entry['kind'])
            if not kind:
                continue
            if entry.get('group'):
                creatures = [_creature_line(g['creature'], g.get('count')) for g in entry['group']]
            elif entry.get('creature'):
                creatures = [_creature_line(entry['creature'], f"1-{entry['max_count']}" if entry.get('max_count') else None)]
            else:
                creatures = []
            levels = [c['level'] for c in creatures if isinstance(c['level'], int)]
            level = entry.get('level', max(levels) if levels else None)
            add(entry['id'], 'ecology', kind, floor, entry, level, creatures)

    by_category = {category: kind for kind, category in CATEGORY.items()}
    for category, templates in data.events().items():
        kind = by_category.get(category)
        if not kind or kind == 'fight':
            continue
        for template in templates:
            if template.get('retired'):
                continue
            creatures = [{'name': name, 'count': None, 'level': ref.get('level'), 'hp': ref.get('hp'),
                          'ac': ref.get('ac'), 'url': ref.get('aon_url')}
                         for name, ref in (template.get('creature_reference') or {}).items() if isinstance(ref, dict)]
            add(f"t:{template['title']}", 'template', kind, template.get('floor', 0), template,
                _template_level(template), creatures)
    return out


def _bag_key(kind, table):
    return f"{table['floor']}:{kind}"


def pool_sizes(state, table):
    """{kind: (on this floor, not dealt yet)} for the GM's tiles."""
    sizes = {}
    for kind in ('complication', 'dilemma', 'threat', 'fight', 'opportunity'):
        ids = {i for i, _ in candidates(kind, table)}
        used = set(state['used'].get(_bag_key(kind, table), []))
        sizes[kind] = {'total': len(ids), 'left': len(ids - used) or len(ids)}
    return sizes


def _pick(state, kind, table):
    """A source not dealt yet on this floor (the bag refills when it runs out)."""
    found = candidates(kind, table)
    if not found:
        return None
    key = _bag_key(kind, table)
    used = set(state['used'].get(key, []))
    fresh = [c for c in found if c[0] not in used]
    if not fresh:
        used, fresh = set(), found
    if kind == 'threat':
        eco = [c for c in fresh if c[1][0] == 'ecology']
        tpl = [c for c in fresh if c[1][0] == 'template']
        fresh = eco if eco and (not tpl or random.random() < ECOLOGY_THREAT_SHARE) else tpl or eco
    on_floor = [c for c in fresh if c[1][0] == 'ecology' or c[1][1].get('floor', 0) == table['floor']]
    weights = [c[1][1].get('weight', 1) if c[1][0] == 'ecology' else 1 for c in (on_floor or fresh)]
    choice = random.choices(on_floor or fresh, weights=weights)[0]
    state['used'][key] = sorted(used | {choice[0]})
    return choice


def _from_template(template, kind, table):
    event = copy.deepcopy(template)
    event['floor_name'] = _floor_name(table['floor'])
    if kind == 'threat':
        event['urgency'] = 'IMMEDIATE ACTION REQUIRED! No time to discuss!'
    if kind == 'dilemma':
        floor = table['floor']
        event['context'] = ("You're still in the upper levels. Escape is possible if things go wrong." if floor <= 3 else
                            "You're deep enough that retreat is costly. Choose wisely." if floor <= 6 else
                            "You're in the deep dungeon. Every choice matters. No easy escape.")
    return event


def _fight(state, table, tier, entry_id=None):
    """A fight from the floor's ecology, sized to the party, skipping entries already dealt."""
    floor = table['floor']
    key = _bag_key('fight', table)
    used = state['used'].get(key, [])
    args = (floor, {'name': _floor_name(floor)}, table['party_level'], data.creatures())
    kw = {'dice_sum': 50, 'threat': tier, 'party_size': table['party_size'], 'entry_id': entry_id}
    event = build_ecology_combat_event(*args, **kw, exclude=used if not entry_id else ())
    # Everything that fits has been dealt (what's left would only fit loosely): refill the bag
    badly_matched = event is not None and 'Rated' in event.get('difficulty_note', '')
    if not entry_id and used and (event is None or badly_matched):
        used = []
        event = build_ecology_combat_event(*args, **kw)
    if event and not entry_id:
        state['used'][key] = sorted(set(used) | {event['ecology_id']})
    return event


def deal(state, kind, table, tier=None):
    """An event of this kind from the floor's pool (fights sized to the party)."""
    if kind == 'fight':
        event = _fight(state, table, tier) or no_residents_event(table['floor'], 50)
        rating = event.get('difficulty_note', '').replace('Standard dungeon-turn encounter.', '').strip()
        event['difficulty_note'] = f"Played from the threat bowl at a {tier} budget. {rating}".strip()
    else:
        choice = _pick(state, kind, table)
        if choice is None:
            raise ThreatError(f'Floor {table["floor"]} has nothing of that kind in the event pool')
        source, item = choice[1]
        if source == 'ecology':
            event = build_ecology_threat_event(table['floor'], {'name': _floor_name(table['floor'])}, entry_id=item['id'])
        else:
            event = _from_template(item, kind, table)
    event = copy.deepcopy(event)
    event['floor'] = table['floor']
    event['category'] = CATEGORY[kind]
    return event


def sign_for(event, kind):
    """The event's own written Sign (its floor entry's, or its template's), else a generic one."""
    entry_id = event.get('ecology_id')
    if entry_id:
        for floor in data.floor_ecology().values():
            for entry in floor['entries']:
                if entry['id'] == entry_id and entry.get('sign'):
                    return entry['sign']
    return event.get('sign') or GENERIC_SIGNS[kind]


# ------------------------------------------------------------------- state

def _int(value, low, high, name):
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise ThreatError(f'{name} must be a whole number')
    if not low <= value <= high:
        raise ThreatError(f'{name} must be between {low} and {high}')
    return value


def _log(state, who, text, name=''):
    if name:
        text = f'{name}: {text}'
    state['log'].append({'t': time.time(), 'who': who, 'text': text})
    state['log'] = state['log'][-LOG_KEEP:]


def _spend(table, op):
    """Take a use's cost off the party's tokens; returns how many were spent.
    Sneaking past needs at least its cost and takes every token."""
    n = TOKEN_COST[op]
    if table['tokens'] < n:
        if op == 'sneak':
            raise ThreatError(f"Sneaking past takes all your tokens, at least {n}; the party has {table['tokens']}")
        raise ThreatError(f"That costs {n} Prepared token{'s' if n > 1 else ''}; the party has {table['tokens']}")
    spent = table['tokens'] if op == 'sneak' else n
    table['tokens'] -= spent
    return spent


def _name(op):
    """The player's name from their phone, if they gave one (shown in the log)."""
    return ' '.join(str(op.get('who') or '').split())[:24]


def live_card(state):
    card = state['card']
    return card if card and card['status'] in ('incoming', 'revealed') else None


def _incoming(state):
    card = state['card']
    if not card or card['status'] != 'incoming':
        raise ThreatError('Nothing is coming right now')
    return card


def _add_beads(state, n, who, reason=''):
    before = state['bowl']
    total = max(0, before + n)
    state['bowl'] = min(CAP, total)
    change = state['bowl'] - before
    spilled = total - state['bowl']
    why = f': {reason}' if reason else ''
    if change:
        _log(state, who, f"{'+' if change > 0 else ''}{change} bead{'s' if abs(change) != 1 else ''}{why} (bowl {state['bowl']}).")
    if spilled:
        _log(state, who, f"The bowl is full: {spilled} bead{'s' if spilled != 1 else ''} spilled.")


# --------------------------------------------------------------------- ops

def _beads(state, op, table):
    _add_beads(state, _int(op.get('n'), -CAP, CAP, 'n'), 'gm', str(op.get('reason') or '').strip()[:60])


def _play(state, op, table):
    ability = ABILITY.get(op.get('ability'))
    if not ability:
        raise ThreatError('Unknown ability')
    if live_card(state):
        raise ThreatError('Finish the card in play first')
    if state['bowl'] < ability['cost']:
        raise ThreatError(f"{ability['label']} costs {ability['cost']} beads; the bowl has {state['bowl']}")
    event = deal(state, ability['kind'], table, ability.get('tier'))
    event['sum'] = f"{ability['cost']} beads"
    state['bowl'] -= ability['cost']
    state['card'] = {'ability': ability['key'], 'kind': ability['kind'], 'label': ability['label'],
                     'cost': ability['cost'], 'tier': ability.get('tier'), 'event': event,
                     'sign': sign_for(event, ability['kind']), 'status': 'incoming', 'downgraded': False, 'at': time.time()}
    _log(state, 'gm', f"The GM spent {ability['cost']} beads: {ability['label']} incoming.")


def _reset(state, op, table):
    """GM only: the party is back in Otari. The bowl empties and anything in play is dropped."""
    state['bowl'] = 0
    if state['card'] and state['card']['status'] in ('incoming', 'revealed'):
        state['card']['status'] = 'done'
    state['opportunity'] = None
    _log(state, 'gm', 'Back to town: the bowl is empty.')


def _reveal(state, op, table):
    card = _incoming(state)
    card['status'] = 'revealed'
    _log(state, 'gm', f"Revealed: {card['event']['title']}.")
    return card['event']


def _done(state, op, table):
    card = state['card']
    if card and card['status'] in ('incoming', 'revealed', 'avoided'):
        card['status'] = 'done'


def _clear_opening(state, op, table):
    state['opportunity'] = None


def _open(state, op, table):
    state['open'] = bool(op.get('open'))
    _log(state, 'gm', 'The table is open: players can act from their phones.' if state['open']
         else 'The table is closed to players.')


def _take_bead(state, op, table):
    if state['bowl'] < 1:
        raise ThreatError('The bowl is empty')
    _spend(table, 'take_bead')
    state['bowl'] -= 1
    _log(state, 'players', f"Spent a Prepared token and took a bead out (bowl {state['bowl']}).", _name(op))


def _sneak(state, op, table):
    card = _incoming(state)
    spent = _spend(table, 'sneak')
    card['status'] = 'avoided'
    _log(state, 'players', f"Spent all {spent} Prepared tokens and sneaked past the {card['label'].lower()}. It never happens.", _name(op))


def _downgrade(state, op, table):
    """The incoming card becomes the ability before it in ABILITIES; the first one fizzles out."""
    card = _incoming(state)
    if card.get('downgraded'):
        raise ThreatError('Already downgraded')
    order = [a['key'] for a in ABILITIES]
    i = order.index(card['ability'])
    old = card['label'].lower()
    if i == 0:
        _spend(table, 'downgrade')
        card.update(status='avoided', downgraded=True)
        _log(state, 'players', f'Spent 2 Prepared tokens to downgrade the {old}. It fizzles out.', _name(op))
        return
    lower = ABILITIES[i - 1]
    event = None
    if card['kind'] == 'fight' and lower['kind'] == 'fight':
        # The same creatures, fewer of them
        event = _fight(state, table, lower['tier'], card['event'].get('ecology_id'))
        if event:
            event.update(floor=table['floor'], category='COMBAT',
                         difficulty_note=f"Downgraded: the party thinned their numbers to a {lower['tier']} budget.")
    if event is None:
        event = deal(state, lower['kind'], table, lower.get('tier'))   # deal before paying, in case it fails
    _spend(table, 'downgrade')
    event['sum'] = card['event'].get('sum', f"{card['cost']} beads")
    card.update(ability=lower['key'], kind=lower['kind'], label=lower['label'], tier=lower.get('tier'),
                event=event, sign=sign_for(event, lower['kind']), downgraded=True, was=card['label'])
    _log(state, 'players', f"Spent 2 Prepared tokens to downgrade the {old} to a {lower['label'].lower()}.", _name(op))


def _earn(state, op, table):
    way = EARN.get(op.get('reason'))
    if not way:
        raise ThreatError('Say how you earned it')
    if table['tokens'] >= TOKEN_MAX:
        raise ThreatError(f'The party already holds {TOKEN_MAX} tokens, the most it can')
    table['tokens'] += 1
    _log(state, 'players', f"Earned a Prepared token: {way['label'].lower()}.", _name(op))
    if way['beads']:
        _add_beads(state, way['beads'], 'players', 'preparing')


def _opening(state, op, table):
    if not candidates('opportunity', table):
        raise ThreatError('This floor has no opportunities in the pool')
    _spend(table, 'opening')
    event = deal(state, 'opportunity', table)
    event['sum'] = 'tokens'
    state['opportunity'] = event
    _log(state, 'players', f"Spent a Prepared token and found an opening: {event['title']}.", _name(op))
    return event


OPS = {
    'beads': _beads, 'play': _play, 'reset': _reset, 'reveal': _reveal, 'done': _done, 'open': _open, 'clear_opening': _clear_opening,
    'take_bead': _take_bead, 'sneak': _sneak, 'downgrade': _downgrade, 'opening': _opening, 'earn': _earn,
}


def apply(state, op, table):
    """Apply one change. `table` is {'floor', 'party_level', 'party_size', 'tokens'};
    tokens spent come off table['tokens']. Returns (state, events): events that
    just happened (revealed cards, openings found), for the GM's roll history."""
    name = op.get('op')
    if name not in OPS:
        raise ThreatError(f'Unknown op: {name}')
    state = copy.deepcopy(state)
    event = OPS[name](state, op, table)
    state['version'] += 1
    return state, [event] if event else []


# -------------------------------------------------------------------- views

def token_uses(state, table):
    """TOKEN_USES with whether each can be used right now, and why not."""
    card = state['card']
    incoming = bool(card and card['status'] == 'incoming')
    out = []
    for use in TOKEN_USES:
        why = ''
        if not state['open']:
            why = 'Wait for the GM'
        elif table['tokens'] < use['cost']:
            why = f"You need {'at least ' if use.get('all') else ''}{use['cost']} token{'s' if use['cost'] > 1 else ''}"
        elif use['op'] == 'take_bead' and state['bowl'] < 1:
            why = 'The bowl is empty'
        elif use['op'] == 'sneak' and not incoming:
            why = 'Only when a warning appears'
        elif use['op'] == 'downgrade' and not (incoming and not card.get('downgraded')):
            why = 'Already downgraded' if incoming else 'Only when a warning appears'
        out.append({**use, 'ready': not why, 'why': why})
    return out


def view(state, table, gm=False):
    """What a phone shows. Players see an incoming card's kind and Sign only;
    its title and description once revealed; never GM notes or stats."""
    card = state['card']
    if card and not gm:
        shown = {k: card.get(k) for k in ('kind', 'label', 'cost', 'tier', 'sign', 'status', 'downgraded', 'was')}
        if card['status'] in ('revealed', 'done'):
            shown['title'] = card['event']['title']
            shown['description'] = card['event'].get('description', '')
        card = shown

    opportunity = state['opportunity']
    if opportunity and not gm:
        opportunity = {k: opportunity.get(k) for k in ('title', 'description', 'challenge', 'reward')}

    out = {
        'version': state['version'], 'bowl': state['bowl'], 'cap': CAP, 'open': state['open'],
        'floor': table['floor'], 'floor_name': _floor_name(table['floor']), 'tokens': table['tokens'],
        'card': card, 'opportunity': opportunity, 'log': state['log'][-10:],
        'token_uses': token_uses(state, table), 'earn_ways': EARN_WAYS, 'token_max': TOKEN_MAX,
        'abilities': ABILITIES,
    }
    if gm:
        out.update(pool=pool_sizes(state, table), party_level=table['party_level'],
                   party_size=table['party_size'],
                   floors={n: f['name'] for n, f in sorted(data.floor_ecology().items())})
    return out
