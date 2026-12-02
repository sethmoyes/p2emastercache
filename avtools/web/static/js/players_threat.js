// The players' dungeon page (templates/players_threat.html): the bowl as a ring
// of beads (and what the dungeon can afford with it), the incoming card as a big
// alert, Prepared tokens (earn one, every way to spend them, how it all works),
// and the opening the party found. Polls /api/players/threat; moves go to the
// same URL and only work while the GM has opened the table.
//
// Several phones play at once: every move carries the token count this phone
// saw, and the server refuses it (409, with the fresh view) if someone else
// changed the count first. Cards a player clears are hidden on this phone only.
(function () {
    const $ = id => document.getElementById(id);
    const ICONS = document.querySelector('.dg').dataset.icons;
    let view = JSON.parse($('threat-data').textContent);
    let busy = false;
    let seenCard = cardKey(view);     // a card that arrives while you watch buzzes and scrolls into view
    const baseTitle = document.title;

    const KIND = {
        fight: { icon: 'crossed-swords', what: 'Fight!' },
        big: { icon: 'axe', what: 'Big fight!' },
        threat: { icon: 'bomb', what: 'Danger!' },
        complication: { icon: 'snare', what: 'Trouble' },
        dilemma: { icon: 'scroll', what: 'A choice' },
    };
    // The GM's abilities as players see them: icon and what it means for you
    const ABILITY = {
        complication: { icon: 'snare', means: 'Something slows you down' },
        dilemma: { icon: 'scroll', means: 'A hard choice' },
        threat: { icon: 'bomb', means: 'A trap or sudden danger' },
        fight: { icon: 'crossed-swords', means: 'A fight' },
        big_fight: { icon: 'axe', means: 'A big fight' },
    };
    // How each token use looks: icon and colour
    const USE = {
        take_bead: { icon: 'held', cls: 'green' },
        sneak: { icon: 'boots', cls: 'blue' },
        downgrade: { icon: 'shield', cls: 'gold' },
        opening: { icon: 'key', cls: 'ember' },
    };
    const MOODS = [   // [beads at least, word, colour]
        [12, "It's coming!", '#ef4444'], [8, 'Danger close', '#f97316'], [4, 'Uneasy', '#eab308'], [0, 'Quiet', '#22c55e'],
    ];

    // Every section is drawn through this: identical markup is left alone, so a
    // poll never replays an animation or resets what someone is tapping
    const drawn = new Map();
    const html = new Proxy({}, {
        set(_, id, markup) {
            const el = $(id);
            if (el && drawn.get(id) !== markup) { el.innerHTML = markup; drawn.set(id, markup); }
            return true;
        },
    });

    // ------------------------------------------------- remembered on this phone
    const store = {
        get(key, fallback) { try { const v = localStorage.getItem(key); return v === null ? fallback : JSON.parse(v); } catch (e) { return fallback; } },
        set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) {} },
    };
    let dismissed = store.get('dungeon-dismissed', []);
    const isDismissed = key => dismissed.includes(key);
    function dismiss(key) {
        dismissed = [...dismissed.filter(k => k !== key), key].slice(-40);
        store.set('dungeon-dismissed', dismissed);
        render();
    }
    $('player-name').value = store.get('player-name', '');
    $('player-name').addEventListener('input', e => store.set('player-name', e.target.value.trim()));

    const icon = name => `<svg class="dg-ico" aria-hidden="true" focusable="false"><use href="${ICONS}#i-${name}"/></svg>`;
    const coins = (n, cls = '') => Array.from({ length: n }, () => `<span class="dg-coin ${cls}"></span>`).join('');
    const kindOf = card => (card.kind === 'fight' && card.tier === 'Moderate' ? KIND.big : KIND[card.kind]) || KIND.threat;
    const use = op => view.token_uses.find(u => u.op === op);
    const closeBtn = (key, what) => `<button type="button" class="dg-close" data-dismiss="${esc(key)}" aria-label="Clear ${esc(what)} from my screen">&times;</button>`;
    // What downgrading the incoming card turns it into: the ability before it, or nothing
    function downgradeTo(card) {
        const i = view.abilities.findIndex(a => a.label === card.label);
        return i > 0 ? view.abilities[i - 1].label : '';
    }
    function cardKey(v) { return v.card ? `${v.card.label}|${v.card.cost}|${v.card.sign}` : ''; }

    function showError(message) {
        $('error').textContent = message;
        $('error').hidden = !message;
        if (message) setTimeout(() => { $('error').hidden = true; }, 6000);
    }

    async function send(op, extra = {}) {
        if (busy) return;
        busy = true;
        try {
            update(await api('/api/players/threat', { method: 'POST',
                body: { op, tokens_seen: view.tokens, who: $('player-name').value.trim(), ...extra } }));
        } catch (error) {
            if (error.data && error.data.view) update(error.data.view);   // someone else got there first
            showError(error.message);
        } finally {
            busy = false;
        }
    }

    // A big button for one token use; `hint` replaces the short line when it's ready
    function useButton(op, hint) {
        const u = use(op);
        const look = USE[op];
        return `<button type="button" class="dg-btn ${look.cls}${u.ready && (op === 'sneak' || op === 'downgrade') ? ' ready' : ''}" data-op="${op}" ${u.ready ? '' : 'disabled'}>
            ${icon(look.icon)}<span class="txt">${esc(u.label)}<small>${esc(u.ready ? (hint || u.short) : u.why)}</small></span>
            <span class="dg-price" aria-label="${u.all ? `all your tokens, at least ${u.cost}` : `${u.cost} token${u.cost > 1 ? 's' : ''}`}">${u.all
                ? `<span class="dg-all">ALL</span>` : coins(u.cost, 'sm')}</span></button>`;
    }

    // ------------------------------------------------------------ the bowl
    function renderBowl() {
        const [, word, colour] = MOODS.find(([at]) => view.bowl >= at);
        const beads = Array.from({ length: view.cap }, (_, i) => {
            const a = (-90 + i * (360 / view.cap)) * Math.PI / 180;
            const on = i < view.bowl;
            return `<circle class="bead${on ? ' on' : ''}" cx="${(100 + 82 * Math.cos(a)).toFixed(1)}" cy="${(100 + 82 * Math.sin(a)).toFixed(1)}" r="12" ${on ? `style="fill:${colour}"` : ''}/>`;
        }).join('');
        const affordable = view.abilities.filter(a => view.bowl >= a.cost);
        const buys = view.abilities.map(a => `<div class="dg-buy${view.bowl >= a.cost ? ' can' : ''}" title="${esc(a.label)}: ${a.cost} beads">
            ${icon(ABILITY[a.key].icon)}<span>${a.cost}</span></div>`).join('');
        const list = view.abilities.map(a => `<li><span class="dg-price" style="min-width:3rem">${icon(ABILITY[a.key].icon)}</span>
            <span><b>${esc(a.label)}</b>, ${a.cost} beads: ${esc(ABILITY[a.key].means)}.</span></li>`).join('');
        $('bowl').classList.toggle('dg-full', view.bowl >= view.cap);
        html.bowl = `
            <div class="dg-label">The bowl &middot; Floor ${esc(view.floor)}</div>
            <svg class="dg-ring" viewBox="0 0 200 200" role="img" aria-label="${view.bowl} of ${view.cap} beads">
                ${beads}
                <text class="num" x="100" y="118" text-anchor="middle">${view.bowl}</text>
                <text class="of" x="100" y="142" text-anchor="middle">OF ${view.cap}</text>
            </svg>
            <div class="dg-mood" style="color:${colour}">${word}</div>
            <div class="dg-hint">${icon('candle')} 1 bead = 10 minutes</div>
            <div class="dg-buys" aria-hidden="true">${buys}</div>
            <div class="dg-buys-cap">${affordable.length
                ? `The dungeon can afford: <b style="color:#fca5a5">${esc(affordable[affordable.length - 1].label)}</b>${affordable.length > 1 ? ' or less' : ''}`
                : 'Not enough beads for anything yet'}</div>
            <details><summary>What do beads buy?</summary>
                <div class="dg-help" style="margin:.5rem 0 0">
                    <p style="margin:0 0 .5rem">The GM spends beads from the bowl to send one of these at you. You always get a warning first.</p>
                    <ul>${list}</ul>
                    <p style="margin:0">Beads drop in as time passes: 1 every 10 minutes, 2 more when you're loud, and the bowl holds ${view.cap}.
                        You can take one out with a Prepared token.</p>
                </div></details>`;
    }

    // ------------------------------------------------------- what's coming
    function renderCard() {
        const c = view.card;
        const key = c ? `card|${cardKey(view)}|${c.status}` : '';
        if (!c || c.status === 'done' || (c.status !== 'incoming' && isDismissed(key))) { html.card = ''; return; }
        const k = kindOf(c);
        if (c.status === 'avoided') {
            html.card = `<div class="dg-alert avoided">${closeBtn(key, 'this')}
                <span class="big-ico" style="color:#4ade80">${icon(c.downgraded ? 'shield' : 'boots')}</span>
                <div class="what">${c.downgraded ? 'It fizzled out!' : 'You got past!'}</div>
                <p class="sign" style="color:#bbf7d0">${esc(c.sign)}</p></div>`;
            return;
        }
        if (c.status === 'revealed') {
            html.card = `<div class="dg-alert revealed">${closeBtn(key, 'this card')}
                <span class="big-ico" style="color:#fbbf24">${icon(k.icon)}</span>
                <div class="what">${esc(k.what)}</div>
                <div class="title">${esc(c.title)}</div>
                <p class="desc">${esc(c.description)}</p>
                ${c.downgraded ? `<p class="desc" style="color:#86efac;font-weight:700">You downgraded it from a ${esc(String(c.was || '').toLowerCase())}.</p>` : ''}</div>`;
            return;
        }
        // Incoming: the warning, and the ways out right under it (it can't be cleared: decide first)
        html.card = `<div class="dg-alert incoming">
            <span class="big-ico" style="color:#f87171">${icon(k.icon)}</span>
            <div class="what">${esc(k.what)}</div>
            <div class="dg-label" style="color:#fca5a5;margin-top:.25rem">is coming</div>
            ${c.downgraded ? `<p class="desc" style="color:#86efac;font-weight:700;margin:.25rem 0 0">Downgraded from a ${esc(String(c.was || '').toLowerCase())}</p>` : ''}
            <p class="sign">"${esc(c.sign)}"</p>
            <div class="dg-actions">
                ${useButton('sneak', `It never happens. Costs all ${view.tokens} tokens`)}
                ${useButton('downgrade', downgradeTo(c) ? `It becomes a ${downgradeTo(c).toLowerCase()}` : 'It fizzles out')}
            </div>
            <p style="color:#fca5a5;margin-top:.75rem">Or do nothing and face it.</p></div>`;
    }

    // -------------------------------------------------------------- tokens
    function renderTokens() {
        html.coins = view.tokens ? coins(Math.min(view.tokens, 12)) : coins(2, 'empty');
        $('token-count').textContent = view.tokens;
        html.uses = view.token_uses.map(u => useButton(u.op)).join('');
        const full = view.tokens >= view.token_max;
        const earn = $('earn-btn');
        earn.disabled = !view.open || full;
        html['earn-btn'] = `${icon('star')}<span class="txt">Earn a token<small>${!view.open ? 'Wait for the GM'
            : full ? `The party holds ${view.token_max}, the most it can` : 'Scouted, covered tracks, prepared...'}</small></span>`;
        html['earn-ways'] = view.earn_ways.map(w => `<button type="button" data-earn="${esc(w.key)}">${esc(w.label)}
            <small>${w.beads ? `Adds ${w.beads} bead (10 minutes)` : '+1 token'}</small></button>`).join('');
        html['token-help'] = `
            <h3>How to earn them</h3>
            <ul>${view.earn_ways.map(w => `<li><span class="dg-price">${coins(1, 'sm')}</span><span>${esc(w.rule)}</span></li>`).join('')}</ul>
            <p style="margin:0 0 .75rem">Tap <b>Earn a token</b> when you do one. Tokens never expire, and the party holds up to ${view.token_max}.</p>
            <h3>What they buy</h3>
            <ul style="margin:0">${view.token_uses.map(u => `<li><span class="dg-price">${u.all ? '<span class="dg-all">ALL</span>' : coins(u.cost, 'sm')}</span>
                <span><b>${esc(u.label)}</b> (${esc(u.when.toLowerCase())}): ${esc(u.does)}</span></li>`).join('')}</ul>`;
    }

    // ------------------------------------------------------- the opening
    function renderOpening() {
        const o = view.opportunity;
        const key = o ? `opening|${o.title}` : '';
        html.opening = o && !isDismissed(key) ? `<div class="dg-found">${closeBtn(key, 'the opening')}
            <div class="kicker">You found an opening</div>
            <div class="head">${icon('key')}${esc(o.title)}</div>
            <p class="mt-2">${esc(o.description)}</p>
            ${o.challenge ? `<p class="mt-2"><strong>To get it:</strong> ${esc(o.challenge)}</p>` : ''}
            ${o.reward ? `<p class="mt-2"><strong>Reward:</strong> ${esc(o.reward)}</p>` : ''}</div>` : '';
    }

    function renderHow() {
        html.how = `
            <div>${icon('candle')}Time passes</div>
            <div><div class="bead-dot"></div>Beads drop in</div>
            <div>${icon('crossed-swords')}Trouble comes</div>
            <div>${icon('shield')}You push back</div>`;
    }

    function renderLog() {
        html.log = view.log.slice().reverse().map(l =>
            `<li><span class="text-xs text-gray-500">${new Date(l.t * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}</span> ${esc(l.text)}</li>`).join('')
            || '<li class="text-gray-400">Nothing yet.</li>';
    }

    function render() {
        $('wait').hidden = view.open;
        renderCard();
        renderOpening();
        renderBowl();
        renderTokens();
        renderLog();
        const coming = view.card && view.card.status === 'incoming';
        document.title = coming ? `(!) ${baseTitle}` : baseTitle;
    }

    function update(next) {
        view = next;
        const key = cardKey(view);
        if (key && key !== seenCard && view.card.status === 'incoming') {
            if (navigator.vibrate) navigator.vibrate([120, 60, 120]);
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        seenCard = key;
        render();
    }

    function toggle(button, panel) {
        const open = $(panel).hidden;
        $(panel).hidden = !open;
        $(button).setAttribute('aria-expanded', String(open));
    }

    document.addEventListener('click', e => {
        const t = e.target;
        const gone = t.closest('[data-dismiss]');
        if (gone) return dismiss(gone.dataset.dismiss);
        if (t.closest('#token-help-btn')) return toggle('token-help-btn', 'token-help');
        if (t.closest('#earn-btn') && !$('earn-btn').disabled) return toggle('earn-btn', 'earn-ways');
        const earn = t.closest('[data-earn]');
        if (earn) {
            toggle('earn-btn', 'earn-ways');
            return send('earn', { reason: earn.dataset.earn });
        }
        const btn = t.closest('[data-op]');
        if (!btn || btn.disabled) return;
        confirmSpend(btn.dataset.op);
    });

    // Every token spend asks first, in the page's own dialog: what it does and what it costs
    async function confirmSpend(op) {
        const u = use(op);
        const n = u.all ? view.tokens : u.cost;
        const price = `${u.all ? 'ALL ' : ''}${n} Prepared token${n === 1 ? '' : 's'}`;
        let body = u.does;
        if (op === 'downgrade' && view.card) {
            const to = downgradeTo(view.card);
            body = to ? `The ${view.card.label.toLowerCase()} becomes a ${to.toLowerCase()}.` : `The ${view.card.label.toLowerCase()} fizzles out.`;
        }
        const yes = await uiConfirm({ title: `${u.label}?`, body: `${body}\n\nCosts ${price}. The party has ${view.tokens}.`,
            ok: `Spend ${n}`, cancel: 'Not yet', icon: icon(USE[op].icon) });
        if (!yes) return;
        send(op).then(() => { if (op === 'opening' && view.opportunity) $('opening').scrollIntoView({ behavior: 'smooth' }); });
    }

    async function refresh() {
        if (document.hidden || busy) return;
        try { update(await api('/api/players/threat')); }
        catch (e) { /* keep showing the last view; the next poll retries */ }
    }
    renderHow();
    render();
    setInterval(refresh, 3000);
    document.addEventListener('visibilitychange', refresh);
})();
