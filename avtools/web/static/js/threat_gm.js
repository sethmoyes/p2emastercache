// The GM's threat bowl (templates/threat_gm.html): the bowl, the abilities to
// spend it on, the card in play (incoming, then revealed), and what the players
// did from their phones. Polls, so player moves show up within a few seconds.
(function () {
    const $ = id => document.getElementById(id);
    let view = null;
    let busy = false;

    const ABILITY_ICON = { complication: 'snare', dilemma: 'scroll', threat: 'bomb', fight: 'crossed-swords', big_fight: 'axe' };
    const icon = name => `<svg class="ico" aria-hidden="true" focusable="false"><use href="${ICONS}#i-${name}"/></svg>`;

    function showError(message) {
        $('error').innerHTML = message ? errorCard(message) : '';
    }

    async function send(op) {
        if (busy) return;
        busy = true;
        try {
            view = await api('/api/threat', { method: 'POST', body: op });
            showError('');
            render();
        } catch (error) {
            showError(error.message);
        } finally {
            busy = false;
        }
    }

    // Floor, party and tokens live in the GM session (shared with the dungeon turn page)
    async function changeSession(body) {
        try {
            const state = await api('/api/session', { method: 'POST', body });
            if (typeof updateGmStatus === 'function') updateGmStatus(state);
            await refresh(true);
        } catch (error) {
            showError(error.message);
        }
    }
    const setTokens = delta => changeSession({ add: { prepared_tokens: delta } });

    function renderWhere() {
        const select = $('tb-floor');
        const options = Object.entries(view.floors).map(([n, name]) => `<option value="${esc(n)}">Floor ${esc(n)}: ${esc(name)}</option>`).join('');
        if (select.dataset.drawn !== options) { select.innerHTML = options; select.dataset.drawn = options; }
        select.value = String(view.floor);
        if (document.activeElement !== $('tb-level')) $('tb-level').value = view.party_level;
        if (document.activeElement !== $('tb-size')) $('tb-size').value = view.party_size;
        $('open-table').checked = view.open;
        $('pool-floor').textContent = `floor ${view.floor}`;
    }

    function renderTokenUses() {
        $('token-uses').innerHTML = view.token_uses.map(u =>
            `<li><span class="coins">${u.all ? `ALL (${u.cost}+)` : '&#9679;'.repeat(u.cost)}</span><span><b>${esc(u.label)}</b> <span class="muted">(${esc(u.when.toLowerCase())})</span>: ${esc(u.does)}</span></li>`).join('');
    }

    const live = () => view.card && (view.card.status === 'incoming' || view.card.status === 'revealed');

    function renderBowl() {
        $('bowl-count').textContent = view.bowl;
        $('bowl-cap').textContent = `of ${view.cap} beads`;
        $('beads').innerHTML = Array.from({ length: view.cap }, (_, i) => `<span class="tb-bead${i < view.bowl ? ' on' : ''}"></span>`).join('');
        $('full').hidden = view.bowl < view.cap;
        $('floor').textContent = `Floor ${view.floor}`;
        $('tokens').textContent = view.tokens;
    }

    const poolText = p => !p ? '' : !p.total ? 'none on this floor' : `${p.total} on this floor, ${p.left} not seen`;

    function renderAbilities() {
        const busyCard = live();
        $('abilities').innerHTML = view.abilities.map(a => {
            const can = !busyCard && view.bowl >= a.cost;
            const title = busyCard ? 'Finish the card in play first' : can ? '' : `Needs ${a.cost} beads`;
            return `<button type="button" class="tb-ability" data-ability="${esc(a.key)}" ${can ? '' : 'disabled'} title="${esc(title)}">
                ${icon(ABILITY_ICON[a.key] || 'bomb')}<span class="name">${esc(a.label)}</span>
                <span class="cost" aria-label="${a.cost} beads">${'<i></i>'.repeat(a.cost)}</span>
                <span class="text-xs muted">${a.cost} beads</span>
                <span class="pool">${poolText(view.pool[a.kind])}</span></button>`;
        }).join('');
    }

    function renderPlayed() {
        const c = view.card;
        if (!c || c.status === 'done') {
            $('played').innerHTML = '<div class="panel empty-state muted">Nothing in play. Spend beads when the moment is right.</div>';
            return;
        }
        if (c.status === 'avoided') {
            $('played').innerHTML = `<div class="tb-status avoided"><b>${c.downgraded ? `The players downgraded the ${esc(c.label.toLowerCase())}: it fizzles out.` : `The players sneaked past the ${esc(c.label.toLowerCase())}.`}</b>
                It never happens; the ${esc(c.cost)} beads are gone. <span class="muted">(It was: ${esc(c.event.title)})</span>
                <div class="tb-row mt-2"><button type="button" class="btn" id="done-btn">Clear</button></div></div>`;
            return;
        }
        const head = c.status === 'incoming'
            ? `<div class="tb-status incoming"><b>Incoming: the players see a warning.</b>
                <p class="tb-sign mt-1">"${esc(c.sign)}"</p>
                <p class="text-xs muted mt-1">Give them a moment to sneak past or downgrade it, then reveal.${c.downgraded ? ` They downgraded it from a ${esc(String(c.was || '').toLowerCase())}.` : ''}</p>
                <div class="tb-row mt-2"><button type="button" class="btn btn-primary" id="reveal-btn">Reveal it</button></div></div>`
            : '';
        const label = `${c.label}, ${c.cost} beads${c.tier ? `, ${c.tier}` : ''}${c.downgraded ? ' (downgraded)' : ''}`;
        $('played').innerHTML = head + encounterCardHTML(c.event, label)
            + (c.status === 'revealed' ? '<div class="tb-row mt-2"><button type="button" class="btn btn-primary" id="done-btn">Done with this card</button></div>' : '');
    }

    function renderOpportunity() {
        const o = view.opportunity;
        $('opportunity').innerHTML = o ? encounterCardHTML(o, `The players spent tokens and found an opening (${poolText(view.pool.opportunity)})`)
            + '<div class="tb-row mt-2"><button type="button" class="btn" id="clear-opening">Done with the opening</button></div>' : '';
    }

    function renderLog() {
        $('log').innerHTML = view.log.slice().reverse().map(l =>
            `<li class="${l.who === 'players' ? 'players' : ''}"><span class="muted text-xs">${new Date(l.t * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</span> ${esc(l.text)}</li>`).join('')
            || '<li class="muted">Nothing yet.</li>';
    }

    function render() {
        renderWhere();
        renderTokenUses();
        renderBowl();
        renderAbilities();
        renderPlayed();
        renderOpportunity();
        renderLog();
    }

    // encounter_card.js shows the "Fight" button when this function exists
    window.fightEvent = async function () {
        try {
            await api('/api/combat', { method: 'POST', body: { op: 'add_event', event: view.card.event } });
            window.location.href = '/gm/combat';
        } catch (error) {
            uiAlert({ title: 'Could not start the fight', body: error.message });
        }
    };

    document.addEventListener('click', e => {
        const t = e.target;
        const beads = t.closest('[data-beads]');
        if (beads) return send({ op: 'beads', n: parseInt(beads.dataset.beads, 10), reason: beads.dataset.reason });
        const ability = t.closest('[data-ability]');
        if (ability && !ability.disabled) return send({ op: 'play', ability: ability.dataset.ability });
        if (t.closest('#reveal-btn')) return send({ op: 'reveal' });
        if (t.closest('#done-btn')) return send({ op: 'done' });
        if (t.closest('#reset-btn')) {
            return uiConfirm({ title: 'Empty the bowl?', body: 'Back to Otari: every bead goes, and any card in play is dropped.',
                ok: 'Empty bowl', danger: true }).then(yes => { if (yes) send({ op: 'reset' }); });
        }
        if (t.closest('#clear-opening')) return send({ op: 'clear_opening' });
        const step = t.closest('[data-step]');
        if (step) {
            const input = $(step.dataset.step);
            const value = (parseInt(input.value, 10) || 0) + parseInt(step.dataset.by, 10);
            if (value < +input.min || value > +input.max) return;
            return changeSession({ set: { [input.id === 'tb-level' ? 'party_level' : 'party_size']: value } });
        }
        // Inside a card: "ADD 1 DIE TO JAR" adds a bead here, "Prepared token" gives one
        const jar = t.closest('[data-jar-add]');
        if (jar) return send({ op: 'beads', n: parseInt(jar.dataset.jarAdd, 10), reason: 'from the card' });
        const token = t.closest('[data-token-add]');
        if (token) return setTokens(parseInt(token.dataset.tokenAdd, 10));
        if (t.closest('[data-fight-event]')) return window.fightEvent();
    });
    $('token-minus').addEventListener('click', () => setTokens(-1));
    $('token-plus').addEventListener('click', () => setTokens(1));
    $('open-table').addEventListener('change', e => send({ op: 'open', open: e.target.checked }));
    $('tb-floor').addEventListener('change', e => changeSession({ set: { floor: parseInt(e.target.value, 10) } }));
    for (const [id, field] of [['tb-level', 'party_level'], ['tb-size', 'party_size']]) {
        $(id).addEventListener('change', e => {
            const value = parseInt(e.target.value, 10);
            if (value >= +e.target.min && value <= +e.target.max) changeSession({ set: { [field]: value } });
        });
    }

    // Re-render only when something changed, so a poll never resets what the GM is doing
    async function refresh(force) {
        if (document.hidden && !force) return;
        try {
            const next = await api('/api/threat');
            const changed = force || JSON.stringify(next) !== JSON.stringify(view);
            view = next;
            if (changed) render();
        } catch (error) {
            showError(error.message);
        }
    }
    refresh(true);
    setInterval(refresh, 3000);
    document.addEventListener('visibilitychange', () => refresh());
})();
