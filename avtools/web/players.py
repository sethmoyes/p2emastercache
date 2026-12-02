"""
The players' tools beyond the shops: one search across every shop (with a
wishlist and one Pathbuilder export from several shops), downtime calculators
and the party's projects, the table (dice jar and initiative, live), a
conditions reference, and Otari's people.

Everything here is read-only for players. The projects change only through the
GM (the same password as every other write), and the table view shows the
fight without monster HP or stats.
"""

import json
import os
import threading
import time

from flask import Blueprint, Response, jsonify, render_template, request

from avtools import combat, downtime
from avtools.data import AON_BASE, DATA_DIR, conditions, etc_path, read_json
from avtools.pathbuilder import build_pack, price_gp
from avtools.web.combat import load_combat
from avtools.web.core import gm_write, is_gm, json_body, merchant_path, write_json_atomic
from avtools.web.pages import _entries, _shop, pick_key, shop_list
from avtools.web.table import JAR_ROLL_AT, load_session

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


# ------------------------------------------------------------------ downtime

PROJECTS_PATH = os.path.join(DATA_DIR, 'state', 'projects.json')
projects_lock = threading.Lock()


def load_projects():
    try:
        with open(PROJECTS_PATH, 'r', encoding='utf-8') as f:
            return {**downtime.new_state(), **json.load(f)}
    except (FileNotFoundError, json.JSONDecodeError):
        return downtime.new_state()


def projects_view(state):
    return state if is_gm() else downtime.player_view(state)


@bp.route('/players/downtime')
def downtime_page():
    """Earn Income, Craft, Learn a Spell and rune calculators, and the party's projects"""
    session = load_session()
    gm = bool(is_gm())
    presets = downtime.presets() if gm else {}
    return render_template('players_downtime.html', tables=downtime.tables(), party_level=session['party_level'],
                           projects=projects_view(load_projects()), gm=gm, presets=presets)


@bp.route('/api/projects', methods=['GET'])
def get_projects():
    return jsonify(projects_view(load_projects()))


@bp.route('/api/projects', methods=['POST'])
@gm_write
def change_projects():
    """Body: {"op": ..., "version"?}; see avtools.downtime.apply."""
    op = json_body()
    with projects_lock:
        state = load_projects()
        if 'version' in op and op['version'] != state['version']:
            return jsonify({'error': 'The projects changed on another screen; showing the latest.',
                            'projects': state}), 409
        try:
            state = downtime.apply(state, op, when=time.strftime('%Y-%m-%d'))
        except downtime.ProjectError as error:
            return jsonify({'error': str(error)}), 400
        write_json_atomic(PROJECTS_PATH, state)
    return jsonify(state)


# --------------------------------------------------------------- the table

def health(member, stats):
    """How hurt a monster looks, never its numbers."""
    if member['hp'] <= 0:
        return 'down'
    top = combat.effective(member, stats)['max_hp']
    if member['hp'] >= top:
        return 'unhurt'
    return 'bloodied' if member['hp'] * 2 <= top else 'hurt'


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
                'color': m['color'], 'health': health(m, stats),
                'conditions': [f"{names.get(c['key'], c['key'])}{' ' + str(c['value']) if c.get('value') else ''}"
                               for c in m['conditions']],
            } for m in slot['members']]
        order.append(shown)
    return {
        'jar': session['dice_jar'], 'roll_at': JAR_ROLL_AT, 'prepared': session['prepared_tokens'],
        'floor': session['floor'],
        'fight': {'round': fight['round'], 'version': fight['version'], 'order': order},
    }


@bp.route('/players/table')
def table_page():
    """The dice jar and whose turn it is, live, for phones at the table"""
    return render_template('players_table.html', view=table_view())


@bp.route('/api/players/table')
def get_table():
    return jsonify(table_view())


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
