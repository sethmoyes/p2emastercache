"""Restocking follows the shop rules at every party level."""
import contextlib
import io
import os
import random
import re

import pytest

from conftest import ROOT  # noqa: F401
import avtools.merchants as g


def restock(root, level, **settings):
    random.seed(level)
    settings = g.normalize_settings({'player_level': level, 'fetch_portraits': False,
                                     **settings})
    with contextlib.redirect_stdout(io.StringIO()):
        g.generate_all(settings, str(root))


def potion_count(text):
    section = re.search(r'# HEALING POTIONS.*?\n\n---', text, re.S)
    return sum(int(n) for n in re.findall(r'\| [^|]*Potion[^|]*\| (\d+) \|', section.group(0))) if section else 0


@pytest.mark.parametrize('level', [1, 4, 10, 11, 16, 17, 20])
def test_every_shop_follows_the_rules(tmp_path, level):
    restock(tmp_path, level, random_merchants=1)
    for folder in ('players', 'gm'):
        for name in os.listdir(tmp_path / folder):
            text = (tmp_path / folder / name).read_text()
            assert 9 <= potion_count(text) <= 18, name
            assert 'Spell Slot Restoration' in text, name
            assert '| 0 gp |' not in text, name


def test_blades_for_glades_sells_weapons(tmp_path):
    restock(tmp_path, 4, merchants=['blades_for_glades'], random_merchants=0)
    text = (tmp_path / 'players' / 'blades_for_glades.md').read_text()
    weapons = {e['name'] for e in g.prepare_equipment(g.load_equipment_json(os.path.join(g.PROJECT_ROOT, 'etc', 'equipment.json')))
               if e['kind'] == 'weapon'}
    assert any(f'| {w} |' in text for w in weapons)


def test_restock_replaces_the_traveling_merchants(tmp_path):
    (tmp_path / 'gm').mkdir()
    (tmp_path / 'gm' / 'random_merchant_1:_old.md').write_text('# old')
    restock(tmp_path, 4, merchants=[], random_merchants=3)
    restock(tmp_path, 4, merchants=[], random_merchants=1)
    assert sorted(os.listdir(tmp_path / 'gm')) == ['traveling_merchant_1.md']


def test_named_matches_whole_words_only():
    assert g.named({'name': 'Wizard Hat'}, 'hat')
    assert not g.named({'name': 'Hatchet'}, 'hat')
    assert g.named({'name': 'Fishing Nets'}, 'net')


def test_items_get_a_kind_from_their_category():
    items = g.prepare_equipment([
        {'name': 'Longsword', 'type': 'adventuring', 'item_category': 'Weapons', 'price': '1 gp', 'level': 0, 'rarity': 'common'},
        {'name': 'Free Thing', 'type': 'adventuring', 'item_category': 'Consumables', 'price': '0 gp', 'level': 0, 'rarity': 'common'},
        {'name': 'A House', 'type': 'adventuring', 'item_category': 'Structures', 'price': '100 gp', 'level': 0, 'rarity': 'common'},
    ])
    assert [(i['name'], i['kind']) for i in items] == [('Longsword', 'weapon')]


def test_talisman_shop_is_closed_unless_opened(tmp_path):
    restock(tmp_path, 4, random_merchants=0)
    assert not (tmp_path / 'players' / 'the_knotted_charm.md').exists()


@pytest.mark.parametrize('level', [1, 4, 12, 20])
def test_talisman_shop_opens_with_talismans_in_reach_and_closes_again(tmp_path, level):
    restock(tmp_path, level, merchants=[], random_merchants=0, talisman_shop=True)
    path = tmp_path / 'players' / 'the_knotted_charm.md'
    text = path.read_text()
    assert os.listdir(tmp_path / 'players') == ['the_knotted_charm.md']
    rows = re.findall(r'^\| ([^|]+) \| (\d+) \| [^|]+ \| (Common|Uncommon|Rare) \| [^|]+ \| [^|]+ \| \[View\]', text, re.M)
    assert rows and all(int(row_level) <= level for _, row_level, _ in rows)
    assert 9 <= potion_count(text) <= 18
    text.encode('ascii')

    restock(tmp_path, level, merchants=['otari_fishery'], random_merchants=0)
    assert not path.exists()


def test_optional_shops_stay_out_of_the_shop_checklist():
    assert 'the_knotted_charm' not in g.normalize_settings({'merchants': ['the_knotted_charm']})['merchants']
    assert 'the_knotted_charm' not in g.REGULAR_SLUGS


def stocked_names(root):
    names = set()
    for folder in ('players', 'gm'):
        for name in os.listdir(root / folder):
            text = (root / folder / name).read_text()
            names |= {m.strip().lower() for m in re.findall(r'^\| (?:SCROLL OF )?([^|]+?) \|', text, re.M)}
    return names


def test_spoilers_and_the_gms_list_are_never_stocked(tmp_path):
    spoilers = g.load_equipment_json(os.path.join(g.PROJECT_ROOT, 'etc', 'spoilers.json'))
    banned = {n.lower() for n in spoilers['items'] + spoilers['spells']} | {'healing potion (minor)', 'longsword'}
    for level in (4, 12, 20):
        restock(tmp_path, level, random_merchants=2, talisman_shop=True,
                excluded_items=['Healing Potion (Minor)', 'longsword', 'Scroll of Fireball'])
        assert not stocked_names(tmp_path) & (banned | {'fireball'})


def test_spoilers_can_be_let_back_in():
    on = g.left_out(g.normalize_settings({}))
    off = g.left_out(g.normalize_settings({'hide_spoilers': False}))
    assert 'lantern of empty light' in on and not off


def test_the_never_stock_list_is_cleaned_up():
    settings = g.normalize_settings({'excluded_items': '  Longsword \n\nlongsword\nLongsword\n  Rope  '})
    assert settings['excluded_items'] == ['Longsword', 'longsword', 'Rope']
    assert g.normalize_settings({'excluded_items': 7})['excluded_items'] == []


def test_crooks_nook_always_has_lockpicks_at_the_aon_price(tmp_path):
    restock(tmp_path, 4, merchants=['crooks_nook'], random_merchants=0)
    text = (tmp_path / 'players' / 'crooks_nook.md').read_text()
    assert "| Thieves' Toolkit (Replacement Picks) | 0 | 3 sp | Common | Unlimited |" in text
    assert text.count("| Thieves' Toolkit (Replacement Picks) |") == 1
