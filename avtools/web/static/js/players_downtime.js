// The downtime page: party projects (the GM edits, everyone watches) and the
// Earn Income, Craft, Learn a Spell and rune calculators. The tables come from
// avtools/downtime.py, so the numbers live in one place.
(function () {
    const data = JSON.parse(document.getElementById('downtime-data').textContent);
    const T = data.tables;
    const gm = data.gm;
    let state = data.projects;
    const $ = id => document.getElementById(id);

    // ---- money
    function coins(cp) {
        cp = Math.round(cp);
        if (cp <= 0) return '0 gp';
        const gp = Math.floor(cp / 100), sp = Math.floor((cp % 100) / 10), c = cp % 10;
        return [gp && `${gp.toLocaleString()} gp`, sp && `${sp} sp`, c && `${c} cp`].filter(Boolean).join(', ');
    }
    const gpText = gp => coins(gp * 100);
    const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
    const num = (form, name, fallback = 0) => { const v = parseFloat(form.elements[name].value); return Number.isFinite(v) ? v : fallback; };

    // Table 4-2 in copper; rank index 1-4; critical uses the next row (row 21 is "20, critical success")
    function income(level, rank, result) {
        if (result === 'critfail') return 0;
        level = clamp(level, 0, 20);
        if (result === 'fail') return T.income[level][0];
        const row = result === 'crit' ? T.income[Math.min(21, level + 1)] : T.income[level];
        return row[1 + T.ranks.indexOf(rank)];
    }
    const dc = level => T.level_dc[clamp(level, 0, T.level_dc.length - 1)];
    const line = (label, value, extra = '') => `<div class="flex justify-between gap-3 py-1 border-b border-gray-700 last:border-0">
        <span class="text-gray-300">${label}</span><span class="font-semibold text-right">${value}${extra ? ` <span class="text-gray-400 font-normal">${extra}</span>` : ''}</span></div>`;

    // ---- Earn Income
    function earn() {
        const f = $('earn');
        const level = clamp(num(f, 'level'), 0, 20), rank = f.elements.rank.value, days = clamp(num(f, 'days', 1), 1, 365);
        const per = { crit: income(level, rank, 'crit'), success: income(level, rank, 'success'), fail: income(level, rank, 'fail') };
        f.querySelector('[data-out]').innerHTML = line('Usual DC', dc(level))
            + line('Critical success', coins(per.crit) + ' / day', `${coins(per.crit * days)} for ${days}`)
            + line('Success', coins(per.success) + ' / day', `${coins(per.success * days)} for ${days}`)
            + line('Failure', coins(per.fail) + ' / day', `${coins(per.fail * days)} for ${days}`)
            + line('Critical failure', 'nothing, and fired');
    }

    // ---- Craft
    function craft() {
        const f = $('craft');
        const price = Math.max(0, num(f, 'price')), item = clamp(num(f, 'item'), 0, 25), level = clamp(num(f, 'level', 1), 1, 20);
        const rank = f.elements.rank.value, rarity = f.elements.rarity.value, formula = f.elements.formula.checked;
        const out = f.querySelector('[data-out]');
        const problems = [];
        if (item > level) problems.push(`The item is level ${item}; you can craft up to your level (${level}).`);
        if (item >= 9 && T.ranks.indexOf(rank) < 2) problems.push('Level 9+ items need master in Crafting.');
        if (item >= 17 && rank !== 'legendary') problems.push('Level 17+ items need legendary in Crafting.');
        if (!formula) problems.push('Without the formula, setup takes 2 days (you can also buy or learn the formula first).');
        const halfCp = price * 50;
        const rate = { success: income(level, rank, 'success'), crit: income(level, rank, 'crit') };
        const daysFree = r => rate[r] ? Math.ceil(halfCp / rate[r]) : Infinity;
        out.innerHTML = line('DC', dc(item) + (T.rarity_dc[rarity] || 0), rarity !== 'common' ? `(${rarity} +${T.rarity_dc[rarity]})` : '')
            + line('Materials up front', coins(halfCp), 'half the Price')
            + line('Setup before the roll', `${formula ? 1 : 2} day${formula ? '' : 's'}`)
            + line('Finish at once', coins(price * 100), 'pay the other half')
            + line('Each extra day saves', `${coins(rate.success)} <span class="text-gray-400 font-normal">(crit ${coins(rate.crit)})</span>`)
            + line('Days to pay only half', `${daysFree('success')} <span class="text-gray-400 font-normal">(crit ${daysFree('crit')})</span>`)
            + line('Failure', 'get the materials back; start over')
            + line('Critical failure', `lose ${coins(halfCp / 10)} of materials`)
            + (problems.length ? `<ul class="mt-2 text-sm text-amber-300 list-disc pl-5">${problems.map(p => `<li>${esc(p)}</li>`).join('')}</ul>` : '');
    }

    // ---- Learn a Spell
    function learn() {
        const f = $('learn');
        const rank = f.elements.rank.value, rarity = f.elements.rarity.value;
        const [gp, typical] = T.learn_spell[rank];
        f.querySelector('[data-out]').innerHTML = line('Time', `${rank} hour${rank === '1' ? '' : 's'}`)
            + line('Materials', gpText(gp), `half (${gpText(gp / 2)}) on a critical success`)
            + line('Typical DC', typical + (T.rarity_dc[rarity] || 0), rarity !== 'common' ? `(${rarity} +${T.rarity_dc[rarity]})` : '')
            + line('Failure', 'keep the materials; try again next level')
            + line('Critical failure', `lose ${gpText(gp / 2)}; try again next level`);
    }

    // ---- runes
    const RUNE_SETS = { weapon: T.weapon_runes, armor: T.armor_runes };
    document.querySelectorAll('[data-runes]').forEach(box => {
        const set = RUNE_SETS[box.dataset.runes];
        box.innerHTML = Object.entries(set).map(([kind, runes]) => ['have', 'want'].map(which => `
            <label class="text-sm text-gray-300">${which === 'have' ? 'Has' : 'Wants'} ${kind}
                <select name="${box.dataset.runes}-${kind}-${which}" class="block bg-gray-900 border border-gray-600 rounded px-2 py-1.5 text-white">
                    ${runes.map((r, i) => `<option value="${i}">${esc(r[0])}${r[2] ? ` (${gpText(r[2])})` : ''}</option>`).join('')}
                </select></label>`).join('')).join('');
    });
    function runes() {
        const f = $('runes');
        let rows = '', total = 0;
        Object.entries(RUNE_SETS).forEach(([gear, set]) => Object.entries(set).forEach(([kind, list]) => {
            const have = Number(f.elements[`${gear}-${kind}-have`].value), want = Number(f.elements[`${gear}-${kind}-want`].value);
            if (want <= have) return;
            const cost = list[want][2] - list[have][2];
            total += cost;
            rows += line(`${gear}: ${esc(list[have][0])} to ${esc(list[want][0])}`, gpText(cost),
                `item level ${list[want][1]}, DC ${dc(list[want][1])}`);
        }));
        const transfer = num(f, 'transfer');
        if (transfer > 0) rows += line('Move a rune', gpText(transfer / 10), '1 day; DC by the rune\'s level');
        if (total && rows.split('border-b').length > 2) rows += line('<strong>Upgrades in all</strong>', gpText(total));
        f.querySelector('[data-out]').innerHTML = rows || '<p class="text-sm text-gray-400">Pick a rune you have and one you want.</p>';
    }

    [['earn', earn], ['craft', craft], ['learn', learn], ['runes', runes]].forEach(([id, fn]) => {
        const f = $(id);
        f.addEventListener('input', fn);
        f.addEventListener('change', fn);
        f.addEventListener('submit', e => e.preventDefault());
        fn();
    });

    // ---- projects
    function bar(p) {
        if (!p.goal) return `<p class="text-2xl font-bold">${p.progress} <span class="text-sm text-gray-400 font-normal">${esc(p.unit || '')}</span></p>`;
        const pct = Math.round(100 * Math.min(p.progress, p.goal) / p.goal);
        return `<div class="flex items-baseline justify-between text-sm mb-1"><span class="font-bold text-lg">${p.progress} / ${p.goal}
                <span class="text-gray-400 font-normal text-sm">${esc(p.unit || '')}</span></span>
                ${p.progress >= p.goal ? '<span class="text-green-300 font-semibold">Done!</span>' : `<span class="text-gray-400">${pct}%</span>`}</div>
            <div class="h-3 rounded-full bg-gray-700 overflow-hidden" role="progressbar" aria-valuemin="0" aria-valuemax="${p.goal}" aria-valuenow="${p.progress}" aria-label="${esc(p.title)}">
                <div class="h-full ${p.progress >= p.goal ? 'bg-green-500' : 'bg-blue-500'}" style="width:${pct}%"></div></div>`;
    }

    function projectCard(p, i) {
        const rules = [['Takes', p.time], ['Check', p.check], ['Critical success', p.critical], ['Success', p.success], ['Failure', p.failure]]
            .filter(([, v]) => v).map(([k, v]) => `<div><dt class="inline font-semibold text-gray-200">${k}:</dt> <dd class="inline text-gray-300">${esc(v)}</dd></div>`).join('');
        const miles = p.milestones.map(m => {
            const reached = p.progress >= m.at;
            return `<li class="flex gap-2 ${reached ? '' : 'text-gray-400'}"><span aria-hidden="true" class="${reached ? 'text-green-400' : 'text-gray-600'}">${reached ? '&#9679;' : '&#9675;'}</span>
                <span><span class="font-semibold">${m.at}</span> ${esc(m.text)}${reached ? '<span class="sr-only"> (reached)</span>' : ''}</span></li>`;
        }).join('');
        const log = (p.log || []).slice(-4).reverse().map(l => `<li>${esc(l.when)}: ${l.by > 0 ? '+' : ''}${l.by} (now ${l.progress})${l.note ? ' - ' + esc(l.note) : ''}</li>`).join('');
        const controls = gm ? `
            <div class="flex flex-wrap items-center gap-2 mt-3 pt-3 border-t border-gray-700">
                <button type="button" data-step="-1" data-id="${esc(p.id)}" class="bg-gray-700 hover:bg-gray-600 rounded px-3 py-1" aria-label="Lower ${esc(p.title)}">&minus;1</button>
                <button type="button" data-step="1" data-id="${esc(p.id)}" class="bg-blue-700 hover:bg-blue-600 rounded px-3 py-1">+1</button>
                <button type="button" data-step="2" data-id="${esc(p.id)}" class="bg-blue-700 hover:bg-blue-600 rounded px-3 py-1">+2</button>
                <input data-note="${esc(p.id)}" maxlength="120" placeholder="Note (optional)" class="flex-grow min-w-0 bg-gray-900 border border-gray-600 rounded px-2 py-1 text-sm">
                <button type="button" data-edit="${esc(p.id)}" class="text-sm text-blue-300 hover:underline">Edit</button>
                ${i > 0 ? `<button type="button" data-move="-1" data-id="${esc(p.id)}" class="text-sm text-gray-300" aria-label="Move up">&uarr;</button>` : ''}
                <button type="button" data-remove="${esc(p.id)}" class="text-sm text-red-300 hover:underline">Remove</button>
            </div>
            ${p.gm_notes ? `<details class="mt-2 text-sm"><summary class="cursor-pointer text-amber-300">GM notes</summary><p class="mt-1 text-gray-300 whitespace-pre-line">${esc(p.gm_notes)}</p></details>` : ''}
            <form data-project-form data-edit-form="${esc(p.id)}" class="grid gap-2 sm:grid-cols-2 mt-3" hidden></form>` : '';
        return `<article class="bg-gray-800 border border-gray-700 rounded-lg p-4 flex flex-col">
            <div class="flex flex-wrap items-baseline justify-between gap-2 mb-1">
                <h3 class="text-lg font-bold">${esc(p.title)}</h3>
                <span class="text-sm text-gray-400">${esc(p.owner)}</span>
            </div>
            ${p.draft ? '<p class="text-xs text-amber-300 mb-1">Draft: the GM is still settling the rules.</p>' : ''}
            ${p.notes ? `<p class="text-sm text-gray-300 mb-3">${esc(p.notes)}</p>` : ''}
            <div class="mb-3">${bar(p)}</div>
            ${rules ? `<dl class="text-sm space-y-0.5 mb-3">${rules}</dl>` : ''}
            ${miles ? `<ol class="text-sm space-y-1 mb-2" aria-label="Milestones">${miles}</ol>` : ''}
            ${log ? `<details class="text-xs text-gray-400 mt-auto"><summary class="cursor-pointer">Recent progress</summary><ul class="mt-1 space-y-0.5">${log}</ul></details>` : ''}
            ${controls}
        </article>`;
    }

    function renderProjects() {
        $('projects').innerHTML = state.projects.map(projectCard).join('');
        $('projects-empty').hidden = state.projects.length > 0;
    }

    async function send(op) {
        try {
            state = await api('/api/projects', { method: 'POST', body: { ...op, version: state.version } });
        } catch (error) {
            if (error.status === 409 && error.data) state = error.data.projects;
            alert(error.message);
        }
        renderProjects();
    }

    // The GM's project form: new or edit
    const FIELDS = [['title', 'Title', 'text'], ['owner', 'Whose', 'text'], ['time', 'Takes', 'text'], ['check', 'Check', 'text'],
        ['critical', 'Critical success', 'text'], ['success', 'Success', 'text'], ['failure', 'Failure', 'text'],
        ['unit', 'Counts', 'text'], ['progress', 'Progress', 'number'], ['goal', 'Goal (blank: none)', 'number']];
    function fillForm(form, p = {}) {
        const v = k => esc(p[k] == null ? '' : p[k]);
        form.innerHTML = FIELDS.map(([k, label, type]) => `<label class="text-sm text-gray-300">${label}
                <input name="${k}" type="${type}" ${type === 'number' ? 'min="0" max="999"' : 'maxlength="160"'} value="${v(k)}"
                    class="block w-full bg-gray-900 border border-gray-600 rounded px-2 py-1.5 text-white" ${k === 'title' ? 'required' : ''}></label>`).join('')
            + `<label class="text-sm text-gray-300 sm:col-span-2">Notes (players see these)
                <textarea name="notes" rows="2" maxlength="600" class="block w-full bg-gray-900 border border-gray-600 rounded px-2 py-1.5 text-white">${v('notes')}</textarea></label>
            <label class="text-sm text-gray-300 sm:col-span-2">Milestones, one per line: "3 Stands and shuffles"; start with * to keep it secret
                <textarea name="milestones" rows="4" class="block w-full bg-gray-900 border border-gray-600 rounded px-2 py-1.5 text-white">${esc((p.milestones || []).map(m => `${m.secret ? '*' : ''}${m.at} ${m.text}`).join('\n'))}</textarea></label>
            <label class="text-sm text-gray-300 sm:col-span-2">GM notes (never shown to players)
                <textarea name="gm_notes" rows="3" maxlength="1500" class="block w-full bg-gray-900 border border-gray-600 rounded px-2 py-1.5 text-white">${v('gm_notes')}</textarea></label>
            <label class="text-sm text-gray-300 flex items-center gap-2"><input name="draft" type="checkbox" ${p.draft ? 'checked' : ''}> Draft (rules not settled)</label>
            <div class="flex gap-2 justify-end"><button class="bg-blue-700 hover:bg-blue-600 px-3 py-1.5 rounded">${p.id ? 'Save' : 'Add project'}</button></div>`;
    }
    function readForm(form) {
        const out = {};
        FIELDS.forEach(([k, , type]) => { const v = form.elements[k].value.trim(); out[k] = type === 'number' ? (v === '' ? null : Number(v)) : v; });
        out.notes = form.elements.notes.value;
        out.gm_notes = form.elements.gm_notes.value;
        out.draft = form.elements.draft.checked;
        out.milestones = form.elements.milestones.value.split('\n').map(l => l.trim()).filter(Boolean).map(l => {
            const m = l.match(/^(\*?)\s*(\d+)\s+(.+)$/);
            return m ? { secret: !!m[1], at: Number(m[2]), text: m[3] } : null;
        }).filter(Boolean);
        return out;
    }

    if (gm) {
        $('add-preset').addEventListener('submit', e => {
            e.preventDefault();
            const [party, preset] = e.target.elements.preset.value.split('|');
            send({ op: 'add', party, preset });
        });
        const custom = $('add-custom');
        fillForm(custom);
        custom.addEventListener('submit', e => { e.preventDefault(); send({ op: 'add', project: readForm(custom) }).then(() => fillForm(custom)); });
        $('projects').addEventListener('click', e => {
            const d = e.target.dataset;
            if (d.step) {
                const note = document.querySelector(`[data-note="${CSS.escape(d.id)}"]`);
                send({ op: 'step', id: d.id, by: Number(d.step), note: note ? note.value : '' });
            } else if (d.move) send({ op: 'move', id: d.id, by: Number(d.move) });
            else if (d.remove && confirm('Remove this project and its progress?')) send({ op: 'remove', id: d.remove });
            else if (d.edit) {
                const form = document.querySelector(`[data-edit-form="${CSS.escape(d.edit)}"]`);
                if (form.hidden) fillForm(form, state.projects.find(p => p.id === d.edit));
                form.hidden = !form.hidden;
            }
        });
        $('projects').addEventListener('submit', e => {
            const id = e.target.dataset.editForm;
            if (!id) return;
            e.preventDefault();
            send({ op: 'edit', id, project: readForm(e.target) });
        });
    } else {
        // Players: pick up the GM's changes without a reload
        setInterval(async () => {
            if (document.hidden) return;
            try {
                const fresh = await api('/api/projects');
                if (fresh.version !== state.version) { state = fresh; renderProjects(); }
            } catch (e) {}
        }, 15000);
    }
    renderProjects();
})();
