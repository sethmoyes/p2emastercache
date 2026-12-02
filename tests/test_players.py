"""The players' tools: item search and the multi-shop Pathbuilder export, downtime
(calculator tables and the party projects), the live table view, conditions and
Otari's people."""
import json

import pytest

from avtools import downtime
from avtools.data import conditions, etc_path, read_json


@pytest.mark.parametrize('url', ['/players/search', '/players/downtime', '/players/table', '/players/conditions',
                                 '/players/people', '/api/projects', '/api/players/table'])
def test_player_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_players_page_links_every_tool(client):
    page = client.get('/players').get_data(as_text=True)
    for url in ['/players/search', '/players/downtime', '/players/table', '/players/conditions', '/players/people']:
        assert f'href="{url}"' in page


@pytest.fixture
def password(monkeypatch):
    from avtools.web import core
    monkeypatch.setattr(core, 'GM_PASSWORD', 'sekrit')


# --------------------------------------------------------------- search

def test_search_lists_items_from_several_shops(client):
    from avtools.web.players import all_stock
    stock = all_stock()
    assert len({s['slug'] for s in stock}) >= 5
    assert all(s['key'].startswith(('item:', 'scroll:')) for s in stock)
    page = client.get('/players/search').get_data(as_text=True)
    assert 'id="stock-data"' in page and stock[0]['name'] in page


def test_one_pathbuilder_pack_from_several_shops(client):
    from avtools.web.players import all_stock
    stock = all_stock()
    a = stock[0]
    b = next(s for s in stock if s['slug'] != a['slug'] and s['key'] != a['key'])
    res = client.post('/players/pathbuilder.json', data={'item': [f"{a['slug']}|{a['key']}", f"{b['slug']}|{b['key']}",
                                                                 'nowhere|item:Nothing']})
    assert res.status_code == 200
    assert 'attachment' in res.headers['Content-Disposition']
    names = json.dumps(res.get_json())
    assert a['name'] in names and b['name'] in names


def test_pathbuilder_pack_needs_an_item_in_stock(client):
    assert client.post('/players/pathbuilder.json', data={'item': ['wrins_wonders|item:No Such Thing']}).status_code == 400


# ------------------------------------------------------------- downtime

def test_income_table_follows_player_core():
    assert downtime.income(0, 'trained') == 5
    assert downtime.income(3, 'expert') == 50                 # 5 sp
    assert downtime.income(3, 'expert', 'failure') == 8       # 8 cp
    assert downtime.income(3, 'expert', 'critical') == 80     # task level 4, expert: 8 sp
    assert downtime.income(20, 'legendary', 'critical') == 30000
    assert downtime.income(5, 'master', 'critical failure') == 0
    assert len(downtime.INCOME) == 22 and len(downtime.LEVEL_DC) == 26


def test_rune_upgrades_cost_the_difference():
    assert downtime.rune_upgrade(downtime.WEAPON_RUNES, 'striking', 1, 2) == (1000, 12)
    assert downtime.rune_upgrade(downtime.ARMOR_RUNES, 'potency', 0, 1) == (160, 5)
    assert downtime.rune_upgrade(downtime.ARMOR_RUNES, 'potency', 2, 1) is None


def test_presets_are_sound():
    for party, info in downtime.presets().items():
        for preset in info['projects']:
            project = downtime.clean_project(preset)
            assert project['title'] and project['owner'], preset['id']
            assert project['goal'] is None or project['progress'] <= project['goal']
    raw = open(etc_path('downtime_projects.json'), encoding='utf-8').read()
    assert raw.isascii()


def test_projects_count_up_to_the_goal_and_log_it():
    state = downtime.apply(downtime.new_state(), {'op': 'add', 'party': 'party-2', 'preset': 'borbo-first-steps'})
    borbo = state['projects'][0]
    assert borbo['progress'] == 1 and borbo['goal'] == 5
    state = downtime.apply(state, {'op': 'step', 'id': borbo['id'], 'by': 2, 'note': 'crit on Medicine'}, when='2026-11-16')
    state = downtime.apply(state, {'op': 'step', 'id': borbo['id'], 'by': 9})
    borbo = state['projects'][0]
    assert borbo['progress'] == 5
    assert borbo['log'][0] == {'when': '2026-11-16', 'by': 2, 'progress': 3, 'note': 'crit on Medicine'}
    assert state['version'] == 3
    with pytest.raises(downtime.ProjectError):
        downtime.apply(state, {'op': 'step', 'id': 'p00000000', 'by': 1})


def test_players_never_see_gm_notes_or_unreached_secrets():
    state = downtime.apply(downtime.new_state(), {'op': 'add', 'party': 'party-2', 'preset': 'raise-augrael'})
    shown = downtime.player_view(state)['projects'][0]
    assert 'gm_notes' not in shown
    price = next(m for m in shown['milestones'] if m['at'] == 4)
    assert price['text'] == '???'
    state = downtime.apply(state, {'op': 'step', 'id': state['projects'][0]['id'], 'by': 4})
    shown = downtime.player_view(state)['projects'][0]
    assert next(m for m in shown['milestones'] if m['at'] == 4)['text'] != '???'


def test_projects_need_the_gm_password(client, password):
    assert client.post('/api/projects', json={'op': 'add', 'party': 'party-1', 'preset': 'auri-aklo'}).status_code == 401
    assert 'gm_notes' not in json.dumps(client.get('/api/projects').get_json())
    client.post('/api/gm-login', json={'password': 'sekrit'})
    added = client.post('/api/projects', json={'op': 'add', 'party': 'party-1', 'preset': 'auri-aklo'})
    assert added.status_code == 200
    state = added.get_json()
    stale = client.post('/api/projects', json={'op': 'remove', 'id': state['projects'][-1]['id'], 'version': state['version'] - 1})
    assert stale.status_code == 409
    gone = client.post('/api/projects', json={'op': 'remove', 'id': state['projects'][-1]['id']})
    assert gone.status_code == 200
    assert client.post('/api/projects', json={'op': 'add', 'project': {'title': ''}}).status_code == 400


# ---------------------------------------------------------------- table

def test_table_view_hides_monster_numbers(client, monkeypatch):
    from avtools.web import combat as web_combat, players
    fight = {'version': 3, 'round': 2, 'turn': 's3', 'next_id': 9, 'last_turn': [], 'undo': [],
             'creatures': {'/Monsters.aspx?ID=1': {'name': 'Morlock', 'level': 2, 'hp': 38, 'ac': 17}},
             'slots': [{'id': 's2', 'side': 'hero', 'hero_id': 'h00000001', 'name': 'Krev', 'init': 20, 'd20': 14, 'mod': 6},
                       {'id': 's3', 'side': 'monster', 'key': '/Monsters.aspx?ID=1', 'name': 'Morlock', 'init': 15,
                        'members': [{'id': 'm4', 'color': 'blue', 'num': 1, 'hp': 10, 'max_hp': 38,
                                     'conditions': [{'key': 'frightened', 'value': 1}]},
                                    {'id': 'm5', 'color': 'red', 'num': 1, 'hp': 0, 'max_hp': 38, 'conditions': []}]}]}
    monkeypatch.setattr(players, 'load_combat', lambda: fight)
    view = client.get('/api/players/table').get_json()
    morlocks = view['fight']['order'][1]
    assert morlocks['current'] and not view['fight']['order'][0]['current']
    assert [m['health'] for m in morlocks['members']] == ['bloodied', 'down']
    assert morlocks['members'][0]['conditions'] == ['Frightened 1']
    text = json.dumps(view)
    assert '"hp"' not in text and '"ac"' not in text and 'max_hp' not in text


# ----------------------------------------------------------- references

def test_conditions_page_lists_every_condition(client):
    page = client.get('/players/conditions').get_data(as_text=True)
    for cond in conditions().values():
        assert f'id="{cond["key"]}"' in page


def test_people_link_to_open_shops_only(client):
    page = client.get('/players/people').get_data(as_text=True)
    assert 'Vandy Banderdash' in page and 'Klorte Hengus' in page
    for person in read_json(etc_path('otari_people.json'))['people']:
        if person.get('shop') == 'the_knotted_charm':
            from avtools.web.pages import shop_list
            assert (person['name'] in page) == any(s['slug'] == 'the_knotted_charm' for s in shop_list())
    raw = open(etc_path('otari_people.json'), encoding='utf-8').read()
    assert raw.isascii()
