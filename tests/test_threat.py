"""The threat bowl prototype: the rules (avtools/threat.py) and who may do what on the web."""
import os
import random

import pytest

from avtools import threat
from avtools.data import events, floor_ecology


def table(**kw):
    return {'floor': 5, 'party_level': 5, 'party_size': 4, 'tokens': 0, **kw}


def fresh(**state):
    random.seed(7)
    s, _ = threat.apply(threat.new_state(), {'op': 'open', 'open': True}, table())
    s.update(state)
    return s


def play(s, ability, t=None):
    s, _ = threat.apply(s, {'op': 'play', 'ability': ability}, t or table())
    return s


def test_abilities_and_costs():
    assert [(a['key'], a['cost']) for a in threat.ABILITIES] == [
        ('complication', 3), ('dilemma', 3), ('threat', 5), ('fight', 8), ('big_fight', 12)]


@pytest.mark.parametrize('ability,category', [('complication', 'COMPLICATION'), ('dilemma', 'DILEMMA'),
                                              ('threat', 'ACTIVE_THREAT'), ('fight', 'COMBAT'), ('big_fight', 'COMBAT')])
def test_every_ability_rolls_an_event_of_its_type_from_the_floor(ability, category):
    for floor in range(1, 11):
        s = play(fresh(bowl=12), ability, table(floor=floor))
        card = s['card']
        assert card['status'] == 'incoming' and card['event']['category'] == category
        assert card['event']['floor'] == floor and card['sign']
        assert card['sign'] not in threat.GENERIC_SIGNS.values(), f"{card['event']['title']} has no sign of its own"
        assert s['bowl'] == 12 - threat.ABILITY[ability]['cost']


def test_fights_use_the_floor_ecology_and_its_written_signs():
    s = play(fresh(bowl=8), 'fight')
    entry = next(e for e in floor_ecology()[5]['entries'] if e['id'] == s['card']['event']['ecology_id'])
    assert s['card']['sign'] == entry['sign']
    assert s['card']['event']['roster']


def test_template_cards_show_their_own_sign():
    s = play(fresh(bowl=3), 'dilemma')
    template = next(t for t in events()['DILEMMA'] if t['title'] == s['card']['event']['title'])
    assert s['card']['sign'] == template['sign']


def _signed():
    """Everything the bowl can deal as a warning: floor entries and live non-opportunity templates."""
    entries = [e for floor in floor_ecology().values() for e in floor['entries']]
    templates = [t for cat in ('COMPLICATION', 'DILEMMA', 'ACTIVE_THREAT') for t in events()[cat] if not t.get('retired')]
    return entries + templates


def test_every_event_has_its_own_ascii_sign_that_isnt_its_title():
    signed = _signed()
    missing = [e['title'] for e in signed if not e.get('sign')]
    assert not missing, missing
    for e in signed:
        assert e['sign'].isascii() and e['title'] not in e['sign']
    signs = [e['sign'] for e in signed]
    assert len(set(signs)) == len(signs), 'two events share a sign'


def test_not_enough_beads_or_a_card_already_in_play():
    with pytest.raises(threat.ThreatError):
        play(fresh(bowl=7), 'fight')
    s = play(fresh(bowl=12), 'complication')
    with pytest.raises(threat.ThreatError):
        play(s, 'complication')
    s, events = threat.apply(s, {'op': 'reveal'}, table())
    assert events and events[0]['category'] == 'COMPLICATION'
    with pytest.raises(threat.ThreatError):
        play(s, 'complication')
    s, _ = threat.apply(s, {'op': 'done'}, table())
    assert play(s, 'complication')['card']['status'] == 'incoming'


def test_sleeping_overnight_takes_four_beads_and_never_goes_below_empty():
    s, _ = threat.apply(fresh(bowl=6), {'op': 'beads', 'n': -4, 'reason': 'slept overnight'}, table())
    assert s['bowl'] == 2 and 'slept overnight' in s['log'][-1]['text']
    s, _ = threat.apply(s, {'op': 'beads', 'n': -4, 'reason': 'slept overnight'}, table())
    assert s['bowl'] == 0


def test_the_gm_can_empty_the_bowl_but_players_cannot():
    s = play(fresh(bowl=12), 'fight')
    s, _ = threat.apply(s, {'op': 'reset'}, table())
    assert s['bowl'] == 0 and s['card']['status'] == 'done' and s['opportunity'] is None
    assert 'reset' not in threat.PLAYER_OPS


def test_the_bowl_caps_and_spills():
    s, _ = threat.apply(fresh(bowl=11), {'op': 'beads', 'n': 6}, table())
    assert s['bowl'] == threat.CAP and 'spilled' in s['log'][-1]['text']


def test_players_see_the_sign_not_the_title_until_revealed():
    s = play(fresh(bowl=12), 'fight')
    shown = threat.view(s, table())['card']
    assert shown['sign'] and 'title' not in shown and 'event' not in shown
    s, _ = threat.apply(s, {'op': 'reveal'}, table())
    shown = threat.view(s, table())['card']
    assert shown['title'] == s['card']['event']['title']
    assert 'gm_notes' not in shown and 'pool' not in threat.view(s, table())
    assert threat.view(s, table())['abilities'] == threat.ABILITIES   # players see what beads buy


def test_removing_a_bead_costs_a_token():
    t = table(tokens=1)
    s, _ = threat.apply(fresh(bowl=4), {'op': 'take_bead'}, t)
    assert s['bowl'] == 3 and t['tokens'] == 0
    with pytest.raises(threat.ThreatError):
        threat.apply(s, {'op': 'take_bead'}, t)


def test_sneaking_past_is_the_counterspell_all_tokens_at_least_four():
    t = table(tokens=3)
    with pytest.raises(threat.ThreatError):
        threat.apply(fresh(), {'op': 'sneak'}, table(tokens=6))          # nothing incoming
    s = play(fresh(bowl=5), 'threat', t)
    with pytest.raises(threat.ThreatError, match='at least 4'):
        threat.apply(s, {'op': 'sneak'}, t)                              # 3 is not enough
    assert {u['op']: u for u in threat.view(s, t)['token_uses']}['sneak']['why'] == 'You need at least 4 tokens'
    t['tokens'] = 7
    s, events = threat.apply(s, {'op': 'sneak'}, t)
    assert s['card']['status'] == 'avoided' and t['tokens'] == 0 and not events   # all 7 gone
    assert 'all 7' in s['log'][-1]['text']
    with pytest.raises(threat.ThreatError):
        threat.apply(s, {'op': 'reveal'}, table())
    assert play(fresh(bowl=3), 'dilemma')   # a new card can be played straight after


def test_downgrading_a_big_fight_keeps_the_creatures_at_a_low_budget():
    t = table(tokens=4)
    s = play(fresh(bowl=12), 'big_fight', t)
    entry = s['card']['event']['ecology_id']
    s, _ = threat.apply(s, {'op': 'downgrade'}, t)
    card = s['card']
    assert (card['ability'], card['tier'], card['downgraded'], card['was']) == ('fight', 'Low', True, 'Big fight')
    assert card['event']['ecology_id'] == entry and t['tokens'] == 2
    with pytest.raises(threat.ThreatError, match='Already'):
        threat.apply(s, {'op': 'downgrade'}, t)                       # once per card


@pytest.mark.parametrize('ability,lower,category', [('fight', 'threat', 'ACTIVE_THREAT'),
                                                    ('threat', 'dilemma', 'DILEMMA'),
                                                    ('dilemma', 'complication', 'COMPLICATION')])
def test_downgrading_deals_the_ability_below(ability, lower, category):
    t = table(tokens=2)
    s = play(fresh(bowl=12), ability, t)
    s, _ = threat.apply(s, {'op': 'downgrade'}, t)
    card = s['card']
    assert card['ability'] == lower and card['event']['category'] == category and card['sign']
    assert card['status'] == 'incoming' and t['tokens'] == 0
    assert threat.view(s, t)['card']['was'] == threat.ABILITY[ability]['label']


def test_a_downgraded_complication_fizzles_out():
    t = table(tokens=2)
    s, events = threat.apply(play(fresh(bowl=3), 'complication', t), {'op': 'downgrade'}, t)
    assert s['card']['status'] == 'avoided' and t['tokens'] == 0 and not events
    with pytest.raises(threat.ThreatError):
        threat.apply(fresh(), {'op': 'downgrade'}, table(tokens=2))   # nothing incoming


def test_the_shuffle_bag_deals_every_event_once_before_any_repeat():
    t = table(floor=5)
    s = fresh(bowl=0)
    pile = {i for i, _ in threat.candidates('complication', t)}
    seen = []
    for _ in range(len(pile)):
        s, _ = threat.apply(s, {'op': 'beads', 'n': 3}, t)
        s = play(s, 'complication', t)
        seen.append(s['card']['event']['title'])
        s, _ = threat.apply(s, {'op': 'done'}, t)
    assert len(set(seen)) == len(pile)
    assert threat.pool_sizes(s, t)['complication'] == {'total': len(pile), 'left': len(pile)}   # refilled


def test_fights_do_not_repeat_until_the_floor_runs_out():
    t = table(floor=5)
    s, seen = fresh(), []
    for _ in range(4):
        s, _ = threat.apply(s, {'op': 'beads', 'n': 8}, t)
        s = play(s, 'fight', t)
        seen.append(s['card']['event']['ecology_id'])
        s, _ = threat.apply(s, {'op': 'done'}, t)
    assert len(set(seen)) == 4


def test_party_level_leaves_out_events_far_above_the_party():
    low = threat.candidates('threat', table(floor=10, party_level=1))
    high = threat.candidates('threat', table(floor=10, party_level=20))
    assert len(low) < len(high)
    for _, (source, item) in low:
        level = item.get('level') if source == 'ecology' else threat._template_level(item)
        assert level is None or level <= 1 + threat.LEVEL_REACH


def test_every_floor_has_something_for_every_ability_and_openings():
    for floor in range(1, 11):
        sizes = threat.pool_sizes(threat.new_state(), table(floor=floor))
        assert all(sizes[k]['total'] for k in ('complication', 'dilemma', 'threat', 'fight', 'opportunity')), floor


def test_finding_an_opening_costs_one_token_and_draws_an_opportunity():
    t = table(tokens=1)
    s, events = threat.apply(fresh(), {'op': 'opening'}, t)
    assert t['tokens'] == 0 and events[0]['category'] == 'OPPORTUNITY' and events[0]['floor'] == 5
    assert set(threat.view(s, t)['opportunity']) == {'title', 'description', 'challenge', 'reward'}
    s, _ = threat.apply(s, {'op': 'clear_opening'}, t)
    assert s['opportunity'] is None


def test_both_screens_show_the_same_four_token_uses_with_reasons():
    t = table(tokens=1)
    s = fresh(bowl=3)
    uses = {u['op']: u for u in threat.view(s, t)['token_uses']}
    assert list(uses) == ['take_bead', 'sneak', 'downgrade', 'opening']
    assert uses['take_bead']['ready'] and not uses['sneak']['ready'] and uses['opening']['ready'] and not uses['downgrade']['ready']
    assert uses['sneak']['why'] == 'You need at least 4 tokens'   # short on tokens says so first
    assert threat.view(s, t, gm=True)['token_uses'] == threat.view(s, t)['token_uses']
    t['tokens'] = 4
    s = play(fresh(bowl=8), 'fight', t)
    uses = {u['op']: u for u in threat.view(s, t)['token_uses']}
    assert uses['sneak']['ready'] and uses['downgrade']['ready']


def test_players_earn_tokens_with_a_reason_from_the_guide():
    t = table(tokens=0)
    s, _ = threat.apply(fresh(), {'op': 'earn', 'reason': 'scout', 'who': 'Krev'}, t)
    assert t['tokens'] == 1 and s['bowl'] == 0 and s['log'][-1]['text'].startswith('Krev: Earned')
    s, _ = threat.apply(s, {'op': 'earn', 'reason': 'prepare'}, t)
    assert t['tokens'] == 2 and s['bowl'] == 1                   # preparing takes 10 minutes
    with pytest.raises(threat.ThreatError):
        threat.apply(s, {'op': 'earn', 'reason': 'begged'}, t)
    with pytest.raises(threat.ThreatError):
        threat.apply(s, {'op': 'earn', 'reason': 'scout'}, table(tokens=threat.TOKEN_MAX))


def test_the_gm_can_clear_a_card_the_players_sneaked_past():
    t = table(tokens=4)
    s, _ = threat.apply(play(fresh(bowl=5), 'threat', t), {'op': 'sneak'}, t)
    s, _ = threat.apply(s, {'op': 'done'}, t)
    assert s['card']['status'] == 'done'


# ----------------------------------------------------------------------- web

@pytest.fixture
def clean(app_module):
    from avtools.web import threat as web
    if os.path.exists(web.THREAT_PATH):
        os.remove(web.THREAT_PATH)
    yield web


def test_pages_load(client, clean):
    assert client.get('/gm/threat').status_code == 200
    assert client.get('/players/dungeon').status_code == 200
    assert client.get('/api/players/threat').get_json()['bowl'] == 0


def test_players_wait_for_the_gm_to_open_the_table(client, clean):
    client.post('/api/session', json={'set': {'prepared_tokens': 2}})
    assert client.post('/api/players/threat', json={'op': 'opening'}).status_code == 403
    assert client.post('/api/threat', json={'op': 'open', 'open': True}).status_code == 200
    assert client.post('/api/players/threat', json={'op': 'opening'}).status_code == 200
    assert client.post('/api/players/threat', json={'op': 'play', 'ability': 'fight'}).status_code == 403
    assert client.post('/api/players/threat', json={'op': 'beads', 'n': 5}).status_code == 403


def test_the_gm_view_and_moves_need_the_password(client, clean, monkeypatch):
    from avtools.web import core
    monkeypatch.setattr(core, 'GM_PASSWORD', 'sekrit')
    assert client.get('/api/threat').status_code == 401
    assert client.post('/api/threat', json={'op': 'beads', 'n': 1}).status_code == 401


def test_tokens_and_revealed_cards_reach_the_session(client, clean):
    client.post('/api/session', json={'set': {'prepared_tokens': 2, 'floor': 5}})
    client.post('/api/threat', json={'op': 'open', 'open': True})
    client.post('/api/threat', json={'op': 'beads', 'n': 6})
    assert client.post('/api/players/threat', json={'op': 'take_bead'}).status_code == 200
    assert client.get('/api/session').get_json()['prepared_tokens'] == 1
    before = len(client.get('/api/session').get_json()['history'])
    client.post('/api/threat', json={'op': 'play', 'ability': 'complication'})
    assert len(client.get('/api/session').get_json()['history']) == before   # not until it's revealed
    client.post('/api/threat', json={'op': 'reveal'})
    session = client.get('/api/session').get_json()
    assert len(session['history']) == before + 1 and session['history'][-1]['event']['sum'] == '3 beads'


def test_an_old_state_file_still_loads(client, clean):
    import json
    os.makedirs(os.path.dirname(clean.THREAT_PATH), exist_ok=True)
    with open(clean.THREAT_PATH, 'w') as f:
        json.dump({'bowl': 4, 'hand': [{'id': 'c1'}], 'played': None, 'version': 3}, f)
    shown = client.get('/api/players/threat').get_json()
    assert shown['bowl'] == 4 and 'hand' not in shown


def test_a_stale_token_count_is_refused_so_two_phones_never_double_spend(client, clean):
    client.post('/api/session', json={'set': {'prepared_tokens': 2, 'floor': 5}})
    client.post('/api/threat', json={'op': 'open', 'open': True})
    client.post('/api/threat', json={'op': 'beads', 'n': 6})
    first = client.post('/api/players/threat', json={'op': 'take_bead', 'tokens_seen': 2})
    second = client.post('/api/players/threat', json={'op': 'take_bead', 'tokens_seen': 2})   # tapped at the same moment
    assert first.status_code == 200 and second.status_code == 409
    assert second.get_json()['view']['tokens'] == 1 and client.get('/api/players/threat').get_json()['bowl'] == 5


def test_players_earning_tokens_reaches_the_session(client, clean):
    client.post('/api/session', json={'set': {'prepared_tokens': 0}})
    client.post('/api/threat', json={'op': 'open', 'open': True})
    assert client.post('/api/players/threat', json={'op': 'earn', 'reason': 'track', 'tokens_seen': 0}).status_code == 200
    assert client.get('/api/session').get_json()['prepared_tokens'] == 1


def test_the_rules_page_shows_the_bowl_jar_and_tokens_from_the_code(client):
    page = client.get('/players/rules').get_data(as_text=True)
    for a in threat.ABILITIES:
        assert a['label'] in page and f"{a['cost']} beads" in page
    for use in threat.TOKEN_USES + threat.EARN_WAYS:
        assert (use.get('label') if 'does' in use else use['rule']) in page
    assert 'id="bowl"' in page and 'id="jar"' in page and 'id="explore"' in page


def test_the_old_guide_address_goes_to_the_rules(client):
    response = client.get('/players/guide')
    assert response.status_code == 301 and response.headers['Location'].endswith('/players/rules')
    hub = client.get('/players').get_data(as_text=True)
    assert '/players/rules' in hub and '/players/guide' not in hub


def test_the_event_viewer_lists_exactly_what_the_bowl_can_deal():
    listed = {(e['kind'], e['id']) for e in threat.catalog()}
    for floor in floor_ecology():
        t = table(floor=floor, party_level=20)
        for kind in ('complication', 'dilemma', 'threat', 'fight', 'opportunity'):
            assert {(kind, i) for i, _ in threat.candidates(kind, t)} <= listed
    assert len(listed) == len(threat.catalog())


def test_the_event_viewer_shows_what_has_been_dealt():
    t = table(floor=5)
    s = play(fresh(bowl=3), 'complication', t)
    dealt = [e for e in threat.catalog(s) if e['dealt']]
    assert [(e['title'], e['dealt']) for e in dealt] == [(s['card']['event']['title'], [5])]


def test_the_event_viewer_needs_the_gm(client, clean, monkeypatch):
    from avtools.web import core
    assert client.get('/gm/events').status_code == 200
    body = client.get('/api/threat/events').get_json()
    assert body['events'] and body['floors'] and 'gm_notes' in body['events'][-1]['fields']
    monkeypatch.setattr(core, 'GM_PASSWORD', 'sekrit')
    assert client.get('/api/threat/events').status_code == 401
