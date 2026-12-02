"""The players' tools: item search and the multi-shop Pathbuilder export, the live
table view, conditions and Otari's people."""
import json

import pytest

from avtools.data import conditions, etc_path, read_json


@pytest.mark.parametrize('url', ['/players/search', '/players/table', '/players/conditions',
                                 '/players/people', '/api/players/table'])
def test_player_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_players_page_links_every_tool(client):
    page = client.get('/players').get_data(as_text=True)
    for url in ['/players/search', '/players/table', '/players/conditions', '/players/people']:
        assert f'href="{url}"' in page
    assert '/players/downtime' not in page


def test_downtime_is_gone(client):
    assert client.get('/players/downtime').status_code == 404
    assert client.get('/api/projects').status_code == 404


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
    assert [m['face'] for m in morlocks['members']] == [2, 4]
    assert view['bowl']['cap'] == 12 and 'log' not in view['bowl']
    assert morlocks['members'][0]['conditions'] == ['Frightened 1']
    text = json.dumps(view)
    assert '"hp"' not in text and '"ac"' not in text and 'max_hp' not in text


@pytest.mark.parametrize('hp, word, face', [(38, 'unhurt', 0), (30, 'scratched', 0), (20, 'hurt', 1),
                                             (19, 'bloodied', 2), (9, 'failing', 3), (0, 'down', 4)])
def test_monster_health_in_quarters(hp, word, face):
    from avtools.web.players import health
    member = {'hp': hp, 'max_hp': 38, 'conditions': []}
    assert health(member, {'hp': 38}) == (word, face)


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
