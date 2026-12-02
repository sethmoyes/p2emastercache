// The players' view of the table: the dice jar and the initiative order,
// refreshed every few seconds from /api/players/table (no monster numbers).
(function () {
    const $ = id => document.getElementById(id);
    let view = JSON.parse($('table-data').textContent);

    const HEALTH = {
        unhurt: ['Unhurt', 'bg-green-900 text-green-100'], hurt: ['Hurt', 'bg-yellow-900 text-yellow-100'],
        bloodied: ['Bloodied', 'bg-red-900 text-red-100'], down: ['Down', 'bg-gray-700 text-gray-300'],
    };
    const SWATCH = { white: '#e5e7eb', blue: '#3b82f6', green: '#22c55e', red: '#ef4444' };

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
            const members = (s.members || []).map(m => {
                const [word, cls] = HEALTH[m.health] || ['', ''];
                return `<li class="flex flex-wrap items-center gap-2 text-sm">
                    <span class="inline-block w-3 h-3 rounded-full" style="background:${SWATCH[m.color] || '#9ca3af'}" aria-hidden="true"></span>
                    <span>${esc(m.label)}</span>
                    <span class="text-xs rounded px-1.5 ${cls}">${word}</span>
                    ${m.conditions.map(c => `<span class="text-xs bg-amber-900 text-amber-100 rounded px-1.5">${esc(c)}</span>`).join(' ')}
                </li>`;
            }).join('');
            return `<li class="rounded-lg p-3 ${s.current ? 'bg-blue-950 border-2 border-blue-500' : 'bg-gray-900 border border-gray-700'} ${s.defeated ? 'opacity-50' : ''}">
                <div class="flex items-center justify-between gap-2">
                    <span class="font-semibold ${s.side === 'hero' ? 'text-blue-200' : 'text-red-200'}">${esc(s.name)}${s.defeated ? ' <span class="text-xs text-gray-400">(defeated)</span>' : ''}</span>
                    ${tag}
                </div>
                ${members && (s.members.length > 1 || s.members[0].conditions.length || s.members[0].health !== 'unhurt') ? `<ul class="mt-1 space-y-1">${members}</ul>` : ''}
            </li>`;
        }).join('');
    }

    function render() {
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
