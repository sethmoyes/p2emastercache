"""The web app: pages, the GM login, the session, and the routes that are gone."""
import io
import zipfile

import pytest

from avtools.web.render import render_markdown


@pytest.mark.parametrize('url', ['/', '/players', '/players/shop/wrins_wonders', '/players/rules', '/players/pathbuilder',
                                 '/gm', '/gm/admin', '/atlas', '/healthz', '/api/maps', '/api/session',
                                 '/api/gm-merchants', '/api/gm-doc/quick-reference', '/api/merchant-generator'])
def test_pages_load(client, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize('url', ['/gm', '/gm/threat', '/gm/combat', '/gm/admin', '/players', '/players/dungeon',
                                 '/players/table', '/players/search', '/players/conditions', '/players/people',
                                 '/players/rules', '/players/pathbuilder', '/players/shop/wrins_wonders', '/atlas'])
def test_every_page_links_back_to_the_main_menu(client, url):
    assert 'href="/"' in client.get(url).get_data(as_text=True)


@pytest.mark.parametrize('method,url', [('POST', '/api/view-doc'), ('GET', '/api/download-doc?path=/etc/passwd'),
                                        ('POST', '/api/scrape-spells'), ('POST', '/api/run-data-integrity'),
                                        ('GET', '/api/gm-doc/..%2F..%2Fetc%2Fpasswd'), ('GET', '/players/shop/..')])
def test_unsafe_routes_are_gone(client, method, url):
    assert client.open(url, method=method).status_code in (404, 405)


@pytest.fixture
def password(monkeypatch):
    from avtools.web import core
    monkeypatch.setattr(core, 'GM_PASSWORD', 'sekrit')


@pytest.mark.parametrize('url,body', [('/api/session', {'add': {'dice_jar': 1}}),
                                      ('/api/encounter', {'sum': 50}),
                                      ('/api/pois/otari', {'placements': {}}),
                                      ('/api/merchant-generator/run', {})])
def test_writes_need_the_gm_password(client, password, url, body):
    assert client.post(url, json=body).status_code == 401


def test_login_unlocks_writes(client, password):
    assert client.post('/api/gm-login', json={'password': 'wrong'}).status_code == 401
    assert client.post('/api/gm-login', json={'password': 'sekrit'}).status_code == 200
    assert client.post('/api/session', json={'set': {'dice_jar': 2}}).status_code == 200


def test_writes_refused_on_fly_without_a_password(client, monkeypatch):
    from avtools.web import core
    monkeypatch.setattr(core, 'ON_FLY', True)
    assert client.post('/api/session', json={'add': {'dice_jar': 1}}).status_code == 503


def test_cross_site_form_posts_are_refused(client):
    r = client.post('/api/merchant-generator/run', data='{}', content_type='text/plain')
    assert r.status_code == 415


def test_session_jar_and_rolls(client):
    client.post('/api/session', json={'set': {'dice_jar': 0, 'floor': 3}, 'clear_history': True})
    client.post('/api/session', json={'add': {'dice_jar': 6}})  # a long rest
    assert client.get('/api/session').get_json()['dice_jar'] == 6
    event = client.post('/api/encounter', json={'sum': 50, 'use_jar': True}).get_json()
    state = client.get('/api/session').get_json()
    assert state['dice_jar'] == 1
    assert state['history'][-1]['event']['title'] == event['title']
    assert event['floor'] == 3


@pytest.mark.parametrize('body', [{'sum': 3}, {'sum': 'x'}, {}, {'sum': 50, 'floor': 11},
                                  {'sum': 50, 'party_level': 0}])
def test_bad_encounter_input_is_a_400(client, body):
    assert client.post('/api/encounter', json=body).status_code == 400


def test_export_is_a_zip_laid_out_like_the_repo(client):
    client.post('/api/session', json={'add': {'dice_jar': 1}})
    archive = zipfile.ZipFile(io.BytesIO(client.get('/api/export').data))
    assert 'state/session.json' in archive.namelist()


def test_markdown_drops_placeholder_image_columns_and_unsafe_links():
    html = render_markdown('| Image | Name |\n|---|---|\n| \U0001F5BC️ | Rope |\n\n[x](javascript:alert(1)) [y](https://a.example)')
    assert 'Image' not in html and 'Rope' in html
    assert 'javascript:' not in html
    assert 'target="_blank"' in html
    assert 'table-scroll' in html


def test_talisman_shop_shows_only_while_open(client, app_module):
    import contextlib
    import os
    import avtools.merchants as g
    from avtools.web.core import DATA_DIR
    assert 'The Knotted Charm' not in client.get('/players').get_data(as_text=True)
    assert client.get('/players/shop/the_knotted_charm').status_code == 404

    settings = g.normalize_settings({'merchants': [], 'random_merchants': 0, 'talisman_shop': True,
                                     'fetch_portraits': False})
    with contextlib.redirect_stdout(io.StringIO()):
        g.generate_all(settings, DATA_DIR)
    try:
        assert 'The Knotted Charm' in client.get('/players').get_data(as_text=True)
        page = client.get('/players/shop/the_knotted_charm').get_data(as_text=True)
        assert 'Talismans' in page and 'Affix to' in page
    finally:
        os.remove(os.path.join(DATA_DIR, 'players', 'the_knotted_charm.md'))


def test_restock_form_offers_the_talisman_shop_as_a_setting(client):
    data = client.get('/api/merchant-generator').get_json()
    assert 'the_knotted_charm' not in [m['slug'] for m in data['merchants']]
    assert any(f['key'] == 'talisman_shop' and f['default'] is False for f in data['schema'])


def test_restock_settings_are_remembered_for_the_gm_only(client, monkeypatch):
    import avtools.web.restock as restock
    monkeypatch.setattr(restock.threading, 'Thread', lambda **kwargs: type('T', (), {'start': lambda self: None})())
    restock.merchant_job = None
    assert client.post('/api/merchant-generator/run',
                       json={'merchants': ['otari_market'], 'excluded_items': ['Longsword']}).status_code == 200
    restock.merchant_job = None
    assert client.get('/api/merchant-generator').get_json()['saved']['excluded_items'] == ['Longsword']
    monkeypatch.setattr(restock, 'is_gm', lambda: False)
    assert client.get('/api/merchant-generator').get_json()['saved'] is None


def test_crooks_nook_lockpicks_show_as_unlimited():
    from avtools.web.render import parse_shop
    text = ("# Crook's Nook\n\n# REGULAR ITEMS\n\n## Always in Stock (1)\n\n| Name | Level | Price | Rarity | Stock | Link |\n"
            "|---|---|---|---|---|---|\n| Thieves' Toolkit (Replacement Picks) | 0 | 3 sp | Common | Unlimited | [View](https://2e.aonprd.com/x) |\n")
    item = parse_shop(text)[0]['groups'][0]['entries'][0]
    assert ('Stock', 'Unlimited') in item['facts'] and item['price'] == '3 sp'
