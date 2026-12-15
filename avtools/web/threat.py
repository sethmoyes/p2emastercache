"""
The threat bowl prototype (avtools/threat.py has the rules): the GM's page at
/gm/threat and the players' at /players/dungeon, both on phones.

The bowl and the card in play live in DATA_DIR/state/threat.json. The floor,
the party and the Prepared tokens stay in the GM's session, so the dice jar
page and the bowl share them, and every card revealed (and every search find)
goes into the session's roll history, where the combat tracker picks fights up.

Players may send only the moves in threat.PLAYER_OPS, and only while the GM has
opened the table. The GM's view (the incoming card's full text) needs the GM login.
"""

import json
import os
import threading
import time

from flask import Blueprint, jsonify, render_template

from avtools import data, threat
from avtools.web.core import DATA_DIR, gm_write, json_body, write_json_atomic
from avtools.web.table import creature_stats_for, load_session, update_session

bp = Blueprint('threat', __name__)

THREAT_PATH = os.path.join(DATA_DIR, 'state', 'threat.json')
lock = threading.Lock()


def load_threat():
    try:
        with open(THREAT_PATH, 'r', encoding='utf-8') as f:
            saved = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        saved = {}
    fresh = threat.new_state()
    return {**fresh, **{k: v for k, v in saved.items() if k in fresh}}


def _table(session):
    return {'floor': session['floor'], 'party_level': session['party_level'],
            'party_size': session['party_size'], 'tokens': session['prepared_tokens']}


def _with_stats(event):
    if event and event.get('creature_reference') and not event.get('creature_stats'):
        event['creature_stats'] = creature_stats_for(event)
    return event


def _current(gm):
    with lock:
        return threat.view(load_threat(), _table(load_session()), gm=gm)


def player_view():
    """What a player's phone sees of the bowl (the table page shows it at a glance)."""
    return _current(gm=False)


def _run(op, gm):
    if not isinstance(op, dict):
        return jsonify({'error': 'Send an op'}), 400
    with lock:
        session = load_session()
        table = _table(session)
        state = load_threat()
        if not gm:
            if op.get('op') not in threat.PLAYER_OPS:
                return jsonify({'error': 'Only the GM can do that'}), 403
            if not state['open']:
                return jsonify({'error': "The GM hasn't opened the table to phones yet"}), 403
            # Several phones at once: a move made on an out-of-date token count (someone
            # else just spent or earned one) is refused rather than spending twice
            seen = op.get('tokens_seen')
            if seen is not None and seen != table['tokens']:
                return jsonify({'error': 'Someone else just used a token. Here is the new count; tap again if you still want to.',
                                'view': threat.view(state, table)}), 409
        try:
            state, events = threat.apply(state, op, table)
        except threat.ThreatError as error:
            return jsonify({'error': str(error)}), 400
        if state['card']:
            _with_stats(state['card']['event'])
        write_json_atomic(THREAT_PATH, state)
        spent = session['prepared_tokens'] - table['tokens']
        if spent or events:
            def change(s):
                s['prepared_tokens'] -= spent
                for event in events:
                    s['history'].append({'time': time.time(), 'event': _with_stats(event)})
            update_session(change)
        return jsonify(threat.view(state, table, gm=gm))


@bp.route('/gm/threat')
def gm_page():
    """The threat bowl, the GM's abilities, and the card in play"""
    return render_template('threat_gm.html')


@bp.route('/api/threat', methods=['GET'])
@gm_write
def get_threat():
    return jsonify(_current(gm=True))


@bp.route('/api/threat', methods=['POST'])
@gm_write
def change_threat():
    """Body: {"op": ...}; see avtools.threat.OPS."""
    return _run(json_body(), gm=True)


@bp.route('/gm/events')
def events_page():
    """Every card the bowl can deal: search, filter, sort and read them"""
    return render_template('events_gm.html')


@bp.route('/api/threat/events', methods=['GET'])
@gm_write
def event_catalog():
    """The whole pool (GM notes included, hence the login), plus the session's
    floor and party level so the page opens on where the party is."""
    with lock:
        state = load_threat()
    session = load_session()
    return jsonify({'events': threat.catalog(state), 'floor': session['floor'],
                    'party_level': session['party_level'], 'reach': threat.LEVEL_REACH,
                    'abilities': threat.ABILITIES,
                    'floors': {n: f['name'] for n, f in sorted(data.floor_ecology().items())}})


@bp.route('/players/dungeon')
def players_page():
    """The bowl, what's coming, and the party's moves, on a phone"""
    return render_template('players_threat.html', view=_current(gm=False))


@bp.route('/api/players/threat', methods=['GET'])
def get_players_threat():
    return jsonify(_current(gm=False))


@bp.route('/api/players/threat', methods=['POST'])
def change_players_threat():
    """Body: {"op": ...} with one of threat.PLAYER_OPS, while the table is open."""
    return _run(json_body(), gm=False)
