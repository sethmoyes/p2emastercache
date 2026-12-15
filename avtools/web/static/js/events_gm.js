// The GM's event viewer (templates/events_gm.html): every card the threat bowl
// can deal (avtools.threat.catalog), searched, filtered and sorted in the browser.
// The filters live in the URL, so a view can be bookmarked or reloaded.
(function () {
    const $ = id => document.getElementById(id);
    const icon = name => `<svg class="ico" aria-hidden="true" focusable="false"><use href="${ICONS}#i-${name}"/></svg>`;

    const KINDS = [
        { key: 'complication', label: 'Complication', icon: 'snare' },
        { key: 'dilemma', label: 'Dilemma', icon: 'scroll' },
        { key: 'threat', label: 'Threat', icon: 'bomb' },
        { key: 'fight', label: 'Fight', icon: 'crossed-swords' },
        { key: 'opportunity', label: 'Opportunity', icon: 'key' },
    ];
    const KIND = Object.fromEntries(KINDS.map((k, i) => [k.key, { ...k, order: i }]));
    const PAGE = 60;

    // The order and labels a card's text is read in; anything else follows at the end
    const FIELDS = [
        ['sign', 'Sign (what players see while it is incoming)'],
        ['description', 'Description'],
        ['why_here', "Why it's here"],
        ['immediate_action', 'Immediate action'],
        ['challenge', 'Challenge'],
        ['choices', 'Choices'],
        ['outcomes', 'Outcome'],
        ['consequence', 'Consequence'],
        ['reward', 'Reward'],
        ['tactics', 'Tactics'],
        ['creatures', 'Creatures (as written)'],
        ['threat_level', 'Threat type'],
        ['skills', 'Skills'],
        ['time_cost', 'Time'],
        ['lore_hook', 'Lore hook'],
        ['book_source', 'Book source'],
        ['gm_notes', 'GM notes'],
    ];
    const GROUPED = new Set(['choice_a', 'choice_b', 'choice_c', 'success', 'failure']);
    const LABELLED = new Set(FIELDS.map(f => f[0]));

    let all = [];
    let meta = {};
    let shown = PAGE;
    const filters = { q: '', kinds: new Set(), floor: '', source: '', skill: '', sort: 'floor', level: 1, reach: false, fresh: false };

    // ------------------------------------------------------------ helpers
    const text = v => Array.isArray(v) ? v.join(', ') : v == null ? '' : String(v);
    const skillsOf = e => (Array.isArray(e.fields.skills) ? e.fields.skills : []).map(String);
    const inReach = e => !e.reach_applies || e.level == null || e.level <= filters.level + meta.reach;
    const dealtHere = e => filters.floor && filters.floor !== 'any' ? e.dealt.includes(Number(filters.floor))
        : e.floor ? e.dealt.includes(e.floor) : e.dealt.length > 0;

    function terms() {
        return filters.q.toLowerCase().split(/\s+/).filter(Boolean);
    }

    // Escape, then wrap search terms in <mark>
    function hl(value) {
        let out = esc(text(value));
        const t = terms().map(w => esc(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
        if (t.length) out = out.replace(new RegExp(`(${t.join('|')})`, 'gi'), '<mark>$1</mark>');
        return out;
    }

    function costText(kind) {
        if (kind === 'opportunity') return '1 Prepared token';
        const costs = (meta.abilities || []).filter(a => a.kind === kind).map(a => `${a.cost}${a.tier ? ` (${a.tier})` : ''}`);
        return costs.length ? `${costs.join(' or ')} beads` : '';
    }

    // ------------------------------------------------------------ filtering
    function matches(e) {
        if (filters.kinds.size && !filters.kinds.has(e.kind)) return false;
        if (filters.floor === 'any' ? e.floor !== 0 : filters.floor && e.floor !== 0 && e.floor !== Number(filters.floor)) return false;
        if (filters.source && e.source !== filters.source) return false;
        if (filters.skill && !skillsOf(e).includes(filters.skill)) return false;
        if (filters.reach && !inReach(e)) return false;
        if (filters.fresh && dealtHere(e)) return false;
        const t = terms();
        return !t.length || t.every(w => e._hay.includes(w));
    }

    const byTitle = (a, b) => a.title.localeCompare(b.title);
    const byFloor = (a, b) => (a.floor || 99) - (b.floor || 99);
    const byKind = (a, b) => KIND[a.kind].order - KIND[b.kind].order;
    const lvl = (e, missing) => e.level == null ? missing : e.level;
    const SORTS = {
        floor: (a, b) => byFloor(a, b) || byKind(a, b) || byTitle(a, b),
        kind: (a, b) => byKind(a, b) || byFloor(a, b) || byTitle(a, b),
        title: byTitle,
        'level-desc': (a, b) => lvl(b, -99) - lvl(a, -99) || byTitle(a, b),
        'level-asc': (a, b) => lvl(a, 99) - lvl(b, 99) || byTitle(a, b),
        weight: (a, b) => (b.weight || 1) - (a.weight || 1) || byFloor(a, b) || byTitle(a, b),
    };

    // ------------------------------------------------------------ rendering
    function fieldBlock(key, label, body, cls = '') {
        return `<div class="${cls}"><dt>${esc(label)}</dt><dd>${body}</dd></div>`;
    }

    function details(e) {
        const f = e.fields;
        const parts = [];
        for (const [key, label] of FIELDS) {
            if (key === 'choices') {
                const choices = ['choice_a', 'choice_b', 'choice_c'].filter(k => f[k]);
                if (choices.length) parts.push(fieldBlock(key, label, `<div class="ev-choices">${choices.map((k, i) =>
                    `<div><b>${'ABC'[i]}.</b> ${hl(f[k])}</div>`).join('')}</div>`));
            } else if (key === 'outcomes') {
                if (f.success || f.failure) parts.push(fieldBlock(key, label, `<div class="ev-crit">
                    ${f.success ? `<div class="ok"><b>Success:</b> ${hl(f.success)}</div>` : ''}
                    ${f.failure ? `<div class="bad"><b>Failure:</b> ${hl(f.failure)}</div>` : ''}</div>`));
            } else if (f[key] != null && text(f[key]) !== '') {
                parts.push(fieldBlock(key, label, hl(f[key]), key === 'gm_notes' ? 'gm' : key === 'sign' ? 'sign' : ''));
            }
        }
        for (const [key, value] of Object.entries(f)) {
            if (!LABELLED.has(key) && !GROUPED.has(key) && text(value)) {
                parts.push(fieldBlock(key, key.replace(/_/g, ' '), hl(value)));
            }
        }
        if (e.creatures.length) {
            parts.push(fieldBlock('stats', 'Creature stats (creatures.json)', `<div class="ev-scroll"><table class="ev-creatures">
                <thead><tr><th>Creature</th><th>Count</th><th>Level</th><th>HP</th><th>AC</th></tr></thead><tbody>
                ${e.creatures.map(c => `<tr><td>${c.url ? `<a href="${esc(c.url)}" target="_blank" rel="noopener">${hl(c.name)}</a>` : hl(c.name)}</td>
                    <td class="num">${esc(c.count ?? '-')}</td><td class="num">${esc(c.level ?? '-')}</td>
                    <td class="num">${esc(c.hp ?? '-')}</td><td class="num">${esc(c.ac ?? '-')}</td></tr>`).join('')}
                </tbody></table></div>`));
        }
        const dealt = e.dealt.length ? `Dealt on floor ${e.dealt.join(', ')} since the bag last refilled.` : 'Not dealt since the bag last refilled.';
        return `<dl class="ev-fields">${parts.join('')}</dl>
            <p class="ev-id">${e.source === 'ecology' ? 'floor_ecology.json' : 'dungeon_turn_events.json'}: <code>${esc(e.id)}</code>.
            ${esc(dealt)}${e.kind === 'fight' ? ' Fights are sized to the party by the XP budget when dealt.' : ''}</p>`;
    }

    function card(e) {
        const k = KIND[e.kind];
        const lead = e.fields.sign ? { cls: 'sign', v: e.fields.sign } : { cls: '', v: e.fields.description };
        const tags = [
            `<span class="ev-tag kind">${esc(k.label)}</span>`,
            `<span class="ev-tag">${e.floor ? `Floor ${e.floor}` : 'Any floor'}</span>`,
            e.level != null ? `<span class="ev-tag">Level ${esc(e.level)}</span>` : '',
            `<span class="ev-tag">${e.source === 'ecology' ? 'Floor ecology' : 'Event card'}</span>`,
            costText(e.kind) ? `<span class="ev-tag">${esc(costText(e.kind))}</span>` : '',
            !inReach(e) ? `<span class="ev-tag warn" title="More than ${meta.reach} levels above the party: the bowl leaves it out">Out of reach</span>` : '',
            dealtHere(e) ? '<span class="ev-tag dealt">Dealt</span>' : '',
        ].join('');
        return `<details class="ev k-${e.kind}" data-id="${esc(e.id)}">
            <summary>${icon(k.icon)}<span class="ev-title">${hl(e.title)}</span><span class="ev-chev" aria-hidden="true">&rsaquo;</span>
                <span class="ev-meta">${tags}</span>
                ${lead.v ? `<p class="ev-lead ${lead.cls}">${hl(lead.v)}</p>` : ''}</summary>
            <div class="ev-body"></div></details>`;
    }

    let visible = [];
    function render() {
        visible = all.filter(matches).sort(SORTS[filters.sort] || SORTS.floor);
        $('ev-count').textContent = `${visible.length} of ${all.length} events`;
        $('ev-list').innerHTML = visible.length ? visible.slice(0, shown).map(card).join('')
            : '<p class="ev-empty panel">Nothing matches. Try fewer words or clear the filters.</p>';
        $('ev-more').hidden = visible.length <= shown;
        $('ev-more-btn').textContent = `Show ${Math.min(PAGE, visible.length - shown)} more (${visible.length - shown} left)`;
        renderKinds();
        saveUrl();
    }

    // The body is drawn when a card first opens, so a long list stays quick
    $('ev-list').addEventListener('toggle', ev => {
        const el = ev.target;
        if (!el.open || !el.matches('details.ev')) return;
        const body = el.querySelector('.ev-body');
        if (!body.dataset.drawn) {
            body.innerHTML = details(all.find(e => e.id === el.dataset.id));
            body.dataset.drawn = '1';
        }
    }, true);

    function renderKinds() {
        // Counts follow every filter except the kind chips themselves
        const kinds = filters.kinds;
        filters.kinds = new Set();
        const base = all.filter(matches);
        filters.kinds = kinds;
        $('ev-kinds').innerHTML = KINDS.map(k => `<button type="button" class="ev-kind k-${k.key}" data-kind="${k.key}"
            aria-pressed="${kinds.has(k.key)}">${icon(k.icon)}${esc(k.label)} <span class="n">${base.filter(e => e.kind === k.key).length}</span></button>`).join('');
    }

    // ------------------------------------------------------------ the URL
    function saveUrl() {
        const p = new URLSearchParams();
        if (filters.q) p.set('q', filters.q);
        if (filters.kinds.size) p.set('kind', [...filters.kinds].join(','));
        for (const key of ['floor', 'source', 'skill']) if (filters[key]) p.set(key, filters[key]);
        if (filters.sort !== 'floor') p.set('sort', filters.sort);
        if (filters.reach) p.set('reach', '1');
        if (filters.fresh) p.set('fresh', '1');
        const qs = p.toString();
        history.replaceState(null, '', qs ? `?${qs}` : location.pathname);
    }

    function loadUrl() {
        const p = new URLSearchParams(location.search);
        filters.q = p.get('q') || '';
        filters.kinds = new Set((p.get('kind') || '').split(',').filter(k => KIND[k]));
        filters.floor = p.get('floor') || '';
        filters.source = p.get('source') || '';
        filters.skill = p.get('skill') || '';
        filters.sort = SORTS[p.get('sort')] ? p.get('sort') : 'floor';
        filters.reach = p.get('reach') === '1';
        filters.fresh = p.get('fresh') === '1';
    }

    function syncInputs() {
        $('ev-q').value = filters.q;
        $('ev-floor').value = filters.floor;
        $('ev-source').value = filters.source;
        $('ev-skill').value = filters.skill;
        $('ev-sort').value = filters.sort;
        $('ev-level').value = filters.level;
        $('ev-reach').checked = filters.reach;
        $('ev-fresh').checked = filters.fresh;
    }

    // ------------------------------------------------------------ wiring
    function update(change) {
        change();
        shown = PAGE;
        render();
    }

    let typing;
    $('ev-q').addEventListener('input', () => {
        clearTimeout(typing);
        typing = setTimeout(() => update(() => { filters.q = $('ev-q').value.trim(); }), 120);
    });
    for (const key of ['floor', 'source', 'skill', 'sort']) {
        $(`ev-${key}`).addEventListener('change', ev => update(() => { filters[key] = ev.target.value; }));
    }
    $('ev-reach').addEventListener('change', ev => update(() => { filters.reach = ev.target.checked; }));
    $('ev-fresh').addEventListener('change', ev => update(() => { filters.fresh = ev.target.checked; }));
    const setLevel = n => update(() => { filters.level = Math.max(1, Math.min(20, Number(n) || 1)); $('ev-level').value = filters.level; });
    $('ev-level').addEventListener('change', ev => setLevel(ev.target.value));
    document.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => setLevel(filters.level + Number(b.dataset.step))));
    $('ev-kinds').addEventListener('click', ev => {
        const b = ev.target.closest('[data-kind]');
        if (!b) return;
        update(() => { filters.kinds.has(b.dataset.kind) ? filters.kinds.delete(b.dataset.kind) : filters.kinds.add(b.dataset.kind); });
    });
    $('ev-reset').addEventListener('click', () => update(() => {
        Object.assign(filters, { q: '', kinds: new Set(), floor: '', source: '', skill: '', sort: 'floor', reach: false, fresh: false });
        syncInputs();
    }));
    $('ev-more-btn').addEventListener('click', () => { shown += PAGE; render(); });
    $('ev-open-all').addEventListener('click', () => document.querySelectorAll('details.ev').forEach(d => { d.open = true; }));
    $('ev-close-all').addEventListener('click', () => document.querySelectorAll('details.ev').forEach(d => { d.open = false; }));

    // Phones start with the filters folded away (unless a filter is already set)
    if (window.matchMedia('(max-width: 959px)').matches && !location.search) $('filters-fold').open = false;

    async function load() {
        try {
            meta = await api('/api/threat/events');
        } catch (error) {
            $('ev-list').innerHTML = errorCard(error.message);
            return;
        }
        all = meta.events.map(e => ({
            ...e,
            _hay: [e.title, e.id, e.floor_name, KIND[e.kind].label, ...Object.values(e.fields).map(text),
                   ...e.creatures.map(c => c.name)].join(' \n ').toLowerCase(),
        }));
        $('ev-floor').innerHTML = '<option value="">All floors</option>'
            + Object.entries(meta.floors).map(([n, name]) => `<option value="${esc(n)}">Floor ${esc(n)}: ${esc(name)}${Number(n) === meta.floor ? ' (party here)' : ''}</option>`).join('')
            + '<option value="any">Any-floor cards only</option>';
        const skills = [...new Set(all.flatMap(skillsOf))].sort();
        $('ev-skill').innerHTML = '<option value="">Any skill</option>' + skills.map(s => `<option>${esc(s)}</option>`).join('');
        filters.level = meta.party_level || 1;
        loadUrl();
        syncInputs();
        render();
    }
    load();
})();
