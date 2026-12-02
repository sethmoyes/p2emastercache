"""
The players' tools beyond the shops: one search across every shop (with a
wishlist and one Pathbuilder export from several shops), the table (the threat
bowl at a glance or the dice jar, and initiative, live), a conditions reference, and Otari's people.

Everything here is read-only for players, and the table view shows the fight
without monster HP or stats: a face per monster that gets bloodier every 25%.
"""

import json
import os

from flask import Blueprint, Response, jsonify, render_template, request

from avtools import combat, threat
from avtools.data import AON_BASE, conditions, etc_path, read_json
from avtools.pathbuilder import build_pack, price_gp
from avtools.web.combat import load_combat
from avtools.web.core import merchant_path
from avtools.web.pages import _entries, _shop, pick_key, shop_list
from avtools.web.table import JAR_ROLL_AT, load_session
from avtools.web.threat import player_view

bp = Blueprint('players', __name__)


# ----------------------------------------------------------- every shop's stock

_stock_cache = {}


def _shop_items(slug):
    """A shop's items, parsed once per version of its file."""
    path = merchant_path('players', f'{slug}.md')
    if not path:
        return []
    mtime = (path, os.path.getmtime(path))
    cached = _stock_cache.get(slug)
    if cached and cached[0] == mtime:
        return cached[1]
    found = _entries(_shop(slug)[2])
    _stock_cache[slug] = (mtime, found)
    return found


def all_stock():
    """[{shop, slug, key, ...item}] across every open shop, cheapest first within a name."""
    stock = []
    for shop in shop_list():
        for item in _shop_items(shop['slug']):
            gp = price_gp(item['price'])
            stock.append({
                'key': pick_key(item), 'shop': shop['name'], 'slug': shop['slug'],
                'name': item['name'], 'scroll': item['scroll'], 'kind': item['kind'],
                'level': item['level'], 'price': item['price'], 'gp': gp, 'qty': item['qty'],
                'rarity': item['rarity'], 'url': item['url'], 'summary': item['summary'],
                'search': f"{item['search']} {shop['name'].lower()}",
            })
    return stock


@bp.route('/players/search')
def search_page():
    """Find an item in any shop; keep a wishlist; export picks from several shops"""
    stock = all_stock()
    kinds = sorted({s['kind'] for s in stock})
    return render_template('players_search.html', stock=stock, kinds=kinds, shops=shop_list())


@bp.route('/players/pathbuilder.json', methods=['POST'])
def multi_shop_pathbuilder():
    """Items picked from several shops as one Pathbuilder pack. Form field "item"
    is "<shop slug>|<pick key>". Read-only, so a plain form post is fine."""
    picked = {}
    for value in request.form.getlist('item'):
        slug, _, key = value.partition('|')
        picked.setdefault(slug, set()).add(key)
    entries, seen = [], set()
    open_shops = {s['slug'] for s in shop_list()}
    for slug, keys in picked.items():
        if slug not in open_shops:
            continue
        for item in _shop_items(slug):
            key = pick_key(item)
            if key in keys and key not in seen:  # the same item from two shops is one Pathbuilder entry
                seen.add(key)
                entries.append(item)
    if not entries:
        return jsonify({'error': 'Pick at least one item that is in stock.'}), 400
    return Response(json.dumps(build_pack(entries), indent=1), mimetype='application/json', headers={
        'Content-Disposition': 'attachment; filename="otari-pathbuilder.json"'})


# --------------------------------------------------------------- the table

# How hurt a monster looks, a quarter of its HP at a time (face 0-4 picks the
# picture on the table page; 0 is fresh, 4 is down). Never the numbers.
HEALTH = ['scratched', 'hurt', 'bloodied', 'failing', 'down']


def health(member, stats):
    """(word, face) for how hurt a monster looks, never its numbers."""
    if member['hp'] <= 0:
        return 'down', 4
    top = combat.effective(member, stats)['max_hp']
    if member['hp'] >= top:
        return 'unhurt', 0
    left = member['hp'] / top
    face = 0 if left > .75 else 1 if left > .5 else 2 if left > .25 else 3
    return HEALTH[face], face


def bowl_view():
    """The threat bowl at a glance: how full, what's coming, tokens. Players' view."""
    v = player_view()
    card = v['card']
    if card and card.get('status') == 'done':
        card = None
    return {'bowl': v['bowl'], 'cap': v['cap'], 'open': v['open'], 'tokens': v['tokens'],
            'card': card and {k: card.get(k) for k in ('kind', 'label', 'tier', 'sign', 'status', 'title')},
            'abilities': [{'label': a['label'], 'cost': a['cost']} for a in v['abilities']]}


def table_view():
    """The dice jar and the fight as the players may see them."""
    session = load_session()
    fight = load_combat()
    names = {c['key']: c['name'] for c in conditions().values()}
    order = []
    for slot in fight['slots']:
        shown = {'id': slot['id'], 'side': slot['side'], 'name': slot['name'],
                 'current': slot['id'] == fight['turn'], 'rolled': slot.get('init') is not None}
        if slot['side'] == 'monster':
            stats = fight['creatures'][slot['key']]
            shown['defeated'] = combat.defeated(slot)
            shown['members'] = [{
                'label': combat.label(slot, m) if len(slot['members']) > 1 or m['num'] > 1 else slot['name'],
                'color': m['color'], **dict(zip(('health', 'face'), health(m, stats))),
                'conditions': [f"{names.get(c['key'], c['key'])}{' ' + str(c['value']) if c.get('value') else ''}"
                               for c in m['conditions']],
            } for m in slot['members']]
        order.append(shown)
    return {
        'jar': session['dice_jar'], 'roll_at': JAR_ROLL_AT, 'prepared': session['prepared_tokens'],
        'floor': session['floor'], 'bowl': bowl_view(),
        'fight': {'round': fight['round'], 'version': fight['version'], 'order': order},
    }


@bp.route('/players/table')
def table_page():
    """The threat bowl (or the dice jar) and whose turn it is, live, for phones"""
    return render_template('players_table.html', view=table_view())


@bp.route('/api/players/table')
def get_table():
    return jsonify(table_view())


# ------------------------------------------------------------------ rules

@bp.route('/players/rules')
def rules_page():
    """How the dungeon works: the threat bowl and the dice jar, in pictures.
    Every number comes from the code (avtools.threat, the jar size), so the page
    can't drift from how the app plays."""
    return render_template('players_rules.html', cap=threat.CAP, abilities=threat.ABILITIES,
                           uses=threat.TOKEN_USES, earn=threat.EARN_WAYS, token_max=threat.TOKEN_MAX,
                           roll_at=JAR_ROLL_AT)


# -------------------------------------------------------------- references

CONDITION_GROUPS = [('combat', 'In combat'), ('senses', 'Senses and detection'), ('dying', 'Dying and injury'),
                    ('attitude', 'Attitudes'), ('object', 'Objects')]


@bp.route('/players/conditions')
def conditions_page():
    """Every PF2e condition: what it does, in a line, with the AoN page"""
    table = [{**c, 'url': AON_BASE + c['url']} for c in conditions().values()]
    groups = [(label, sorted((c for c in table if c.get('group', 'combat') == key), key=lambda c: c['name']))
              for key, label in CONDITION_GROUPS]
    return render_template('players_conditions.html', groups=groups,
                           names={c['key']: c['name'] for c in table})


@bp.route('/players/people')
def people_page():
    """Who's who in Otari, from the Player's Guide, with the players' own notes"""
    shops = {s['slug']: s for s in shop_list()}
    people = []
    for person in read_json(etc_path('otari_people.json'))['people']:
        slug = person.get('shop')
        if slug and slug not in shops:
            continue   # the shop isn't open
        shop = shops.get(slug, {})
        portrait = shop.get('portrait') if shop.get('proprietor_name') == person['name'] else None
        people.append({**person, 'portrait': portrait, 'icon': shop.get('icon'), 'tint': shop.get('tint')})
    return render_template('players_people.html', people=people)
