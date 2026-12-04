// The players' view of the table: the threat bowl at a glance (or the dice jar,
// the player's pick, kept on this phone) and the initiative order, refreshed
// every few seconds from /api/players/table. No monster numbers: each monster
// shows a pixel face that gets bloodier every quarter of its HP.
(function () {
    const $ = id => document.getElementById(id);
    let view = JSON.parse($('table-data').textContent);

    const SWATCH = { white: '#e5e7eb', blue: '#3b82f6', green: '#22c55e', red: '#ef4444' };
    const WORD = { unhurt: 'Unhurt', scratched: 'Scratched', hurt: 'Hurt', bloodied: 'Bloodied', failing: 'Nearly down', down: 'Down' };
    const MOODS = [   // the dungeon page's: [beads at least, word, colour]
        [12, "It's coming!", '#ef4444'], [8, 'Danger close', '#f97316'], [4, 'Uneasy', '#eab308'], [0, 'Quiet', '#22c55e'],
    ];
    const COMING = { fight: 'A fight', big: 'A big fight', threat: 'Danger', complication: 'Trouble', dilemma: 'A hard choice' };

    // ------------------------------------------------ which system, on this phone
    const store = {
        get(key, fallback) { try { return localStorage.getItem(key) || fallback; } catch (e) { return fallback; } },
        set(key, value) { try { localStorage.setItem(key, value); } catch (e) {} },
    };
    function pick(system) {
        document.querySelectorAll('[data-system]').forEach(tab => {
            const on = tab.dataset.system === system;
            tab.setAttribute('aria-selected', String(on));
            tab.tabIndex = on ? 0 : -1;
            $('pane-' + tab.dataset.system).hidden = !on;
        });
        store.set('table-system', system);
    }
    document.querySelectorAll('[data-system]').forEach(tab => {
        tab.addEventListener('click', () => pick(tab.dataset.system));
        tab.addEventListener('keydown', e => {
            if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
            const other = tab.dataset.system === 'bowl' ? 'jar' : 'bowl';
            pick(other);
            $('tab-' + other).focus();
        });
    });
    pick(store.get('table-system', 'bowl') === 'jar' ? 'jar' : 'bowl');

    // ------------------------------------------------------------ monster faces
    // A 16x14 horned brute drawn as the left half and mirrored. Letters are colours.
    const HALF = [
        '..h.....', '..hh.ooo', '...hosss', '...ossss', '..osssss', '..osbbbs', '..osekes',
        '..ossssd', '..ossssd', '..osmmmm', '..osmwmw', '..osmmmm', '...ossss', '....oooo',
    ];
    const BASE = HALF.map(row => row + [...row].reverse().join(''));
    // Wounds by face (0 fresh .. 4 down); each face keeps the ones before it
    const WOUNDS = [
        [],
        [[3, 8, 'r'], [4, 9, 'r'], [11, 7, 'r'], [12, 8, 'R'], [11, 8, 'd']],
        [[9, 3, 'r'], [10, 3, 'r'], [10, 4, 'R'], [10, 5, 'r'], [11, 4, 'r'], [7, 12, 'r']],
        [[5, 3, 'r'], [4, 4, 'r'], [3, 6, 'r'], [3, 7, 'R'], [3, 9, 'r'], [3, 10, 'R'], [12, 6, 'r'], [12, 7, 'R'],
         [12, 8, 'r'], [8, 12, 'R'], [8, 13, 'r'], [6, 2, 'r']],
        [],
    ];
    const SKIN = [['#7c9a5b', '#5b7742'], ['#7c9a5b', '#5b7742'], ['#728c56', '#566f40'], ['#8a9474', '#6b735a'], ['#6b6f66', '#4c4f49']];
    function face(n, big) {
        const [skin, shade] = SKIN[n] || SKIN[0];
        const colours = { o: '#1a1410', h: '#d9cfb4', s: skin, d: shade, b: '#2b2118', e: n >= 3 ? '#fb923c' : '#facc15',
            k: '#1a1410', m: '#3b0d0d', w: '#f2ead6', r: '#c81e1e', R: '#7f1d1d' };
        const grid = BASE.map(row => [...row]);
        for (let i = 1; i <= Math.min(n, 3); i++) WOUNDS[i].forEach(([x, y, c]) => { grid[y][x] = c; });
        if (n >= 4) {    // down: X eyes, slack mouth
            [[4, 5], [6, 5], [5, 6], [4, 7], [6, 7]].forEach(([x, y]) => { grid[y][x] = 'o'; grid[y][15 - x] = 'o'; });
            [[4, 6], [6, 6], [5, 5], [5, 7]].forEach(([x, y]) => { grid[y][x] = 's'; grid[y][15 - x] = 's'; });
            for (let x = 4; x < 12; x++) grid[10][x] = 'm';
        } else if (n >= 2) {   // squinting with pain: the brow comes down over one eye
            grid[6][4] = 'b';
        }
        let rects = '';
        grid.forEach((row, y) => row.forEach((c, x) => { if (colours[c]) rects += `<rect x="${x}" y="${y}" width="1" height="1" fill="${colours[c]}"/>`; }));
        return `<svg class="tb-face${big ? ' lg' : ''}" viewBox="0 0 16 14" shape-rendering="crispEdges" aria-hidden="true">${rects}</svg>`;
    }

    // ---------------------------------------------------------------- the bowl
    function renderBowl() {
        const b = view.bowl;
        const [, word, colour] = MOODS.find(([at]) => b.bowl >= at);
        const beads = Array.from({ length: b.cap }, (_, i) => {
            const a = (-90 + i * (360 / b.cap)) * Math.PI / 180;
            const on = i < b.bowl;
            return `<circle class="bead${on ? ' on' : ''}" cx="${(100 + 82 * Math.cos(a)).toFixed(1)}" cy="${(100 + 82 * Math.sin(a)).toFixed(1)}" r="12" ${on ? `style="fill:${colour}"` : ''}/>`;
        }).join('');
        const affordable = b.abilities.filter(a => b.bowl >= a.cost);
        const c = b.card;
        let alert = '';
        if (c && c.status === 'incoming') {
            alert = `<div class="tb-alert incoming"><strong>${COMING[c.kind === 'fight' && c.tier === 'Moderate' ? 'big' : c.kind] || 'Something'} is coming!</strong>
                ${c.sign ? `<span class="block text-sm mt-1">${esc(c.sign)}</span>` : ''}</div>`;
        } else if (c && c.status === 'revealed') {
            alert = `<div class="tb-alert revealed"><strong>${esc(c.title || c.label)}</strong></div>`;
        } else if (c && c.status === 'avoided') {
            alert = `<div class="tb-alert avoided"><strong>You slipped past it.</strong></div>`;
        }
        $('bowl').innerHTML = `<div class="tb-bowl">
                <svg class="tb-ring" viewBox="0 0 200 200" role="img" aria-label="${b.bowl} of ${b.cap} beads">${beads}
                    <text class="num" x="100" y="118" text-anchor="middle">${b.bowl}</text>
                    <text class="of" x="100" y="142" text-anchor="middle">OF ${b.cap}</text></svg>
                <div>
                    <div class="tb-mood" style="color:${colour}">${word}</div>
                    <p class="text-sm text-gray-300 mt-1">${affordable.length
                        ? `The dungeon can afford: <strong class="text-red-300">${esc(affordable[affordable.length - 1].label)}</strong>`
                        : 'Not enough beads for anything yet'}</p>
                    <p class="text-sm text-gray-300">${b.tokens} Prepared token${b.tokens === 1 ? '' : 's'}</p>
                </div>
            </div>${alert}`;
    }

    // ------------------------------------------------------------------ the jar
    function renderJar() {
        const slots = Math.max(view.roll_at, view.jar);
        const dice = Array.from({ length: slots }, (_, i) =>
            `<span class="inline-block w-7 h-7 rounded ${i < view.jar ? (i < view.roll_at ? 'bg-purple-500' : 'bg-red-500') : 'bg-gray-700'}"></span>`).join('');
        const full = view.jar >= view.roll_at;
        $('jar').innerHTML = `<div class="flex flex-wrap gap-1.5 mb-2" aria-hidden="true">${dice}</div>
            <p class="text-lg"><strong>${view.jar}</strong> of ${view.roll_at} dice
                ${full ? '<span class="ml-1 text-red-300 font-semibold">The GM is about to roll!</span>' : ''}</p>
            <p class="text-sm text-gray-300">${view.jar * 10} minutes since the last roll</p>
            ${view.prepared ? `<p class="text-sm text-green-300 mt-1">${view.prepared} Prepared token${view.prepared === 1 ? '' : 's'}: the next time you'd add dice, add 1 fewer.</p>` : ''}`;
    }

    // --------------------------------------------------------------- the fight
    // Each monster's colour (the token on the table) as a bar down its left edge
    const colour = m => SWATCH[m.color] || '#9ca3af';
    const bar = m => `<span class="tb-bar" style="background:${colour(m)}" aria-hidden="true"></span>`;
    const conds = m => m.conditions.map(c => `<span class="text-xs bg-amber-900 text-amber-100 rounded px-1.5">${esc(c)}</span>`).join(' ');

    function renderFight() {
        const f = view.fight;
        const order = f.order;
        if (!order.length) {
            $('round').textContent = '';
            $('order').innerHTML = '<li class="text-gray-400">No fight right now.</li>';
            return;
        }
        $('round').textContent = f.round ? `Round ${f.round}` : 'Rolling initiative...';
        const acting = order.filter(s => !s.defeated);
        const at = acting.findIndex(s => s.current);
        const next = at >= 0 && acting.length > 1 ? acting[(at + 1) % acting.length] : null;
        $('order').innerHTML = order.map(s => {
            const tag = s.current ? '<span class="text-xs font-bold bg-blue-600 rounded px-2 py-0.5">NOW</span>'
                : next && s.id === next.id ? '<span class="text-xs font-bold bg-gray-600 rounded px-2 py-0.5">NEXT</span>' : '';
            const name = `<span class="font-semibold ${s.side === 'hero' ? 'text-blue-200' : 'text-red-200'}">${esc(s.name)}${s.defeated ? ' <span class="text-xs text-gray-400">(defeated)</span>' : ''}</span>`;
            const ms = s.members || [];
            let body;
            if (ms.length === 1) {   // one monster: its face beside its name
                const m = ms[0];
                body = `<div class="tb-mon">${face(m.face, true)}<div class="min-w-0 flex-1">
                    <div class="flex items-center justify-between gap-2">${name}${tag}</div>
                    <div class="flex flex-wrap items-center gap-2 text-sm"><span class="text-gray-300">${WORD[m.health] || ''}</span>${conds(m)}</div></div></div>`;
            } else {
                body = `<div class="flex items-center justify-between gap-2">${name}${tag}</div>
                    ${ms.length ? `<ul class="mt-2 grid gap-2 sm:grid-cols-2">${ms.map(m => `<li class="tb-mon text-sm">${bar(m)}${face(m.face)}
                        <div class="min-w-0"><div>${esc(m.label)} <span class="sr-only">(${esc(m.color)})</span></div>
                        <div class="flex flex-wrap items-center gap-1.5"><span class="text-gray-300">${WORD[m.health] || ''}</span>${conds(m)}</div></div></li>`).join('')}</ul>` : ''}`;
            }
            const lone = ms.length === 1 ? ` style="box-shadow: inset .5rem 0 0 ${colour(ms[0])}; padding-left: 1.25rem"` : '';
            return `<li${lone} class="rounded-lg p-3 ${s.current ? 'bg-blue-950 border-2 border-blue-500' : 'bg-gray-900 border border-gray-700'} ${s.defeated ? 'opacity-50' : ''}">${body}</li>`;
        }).join('');
    }

    function render() {
        renderBowl();
        renderJar();
        renderFight();
        $('stamp').textContent = `Updated ${new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' })}`;
    }

    async function refresh() {
        if (document.hidden) return;
        try { view = await api('/api/players/table'); render(); }
        catch (e) { $('stamp').textContent = 'Lost touch with the GM screen; retrying...'; }
    }
    render();
    setInterval(refresh, 4000);
    document.addEventListener('visibilitychange', refresh);
})();
