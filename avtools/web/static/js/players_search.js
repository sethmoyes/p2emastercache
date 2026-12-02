// Find an item across every Otari shop, star it for the wishlist, and send
// picked or wished items to Pathbuilder in one pack.
(function () {
    const stock = JSON.parse(document.getElementById('stock-data').textContent || '[]');
    const $ = id => document.getElementById(id);
    const PAGE = 100;
    let shown = PAGE;
    const picked = new Set();   // "slug|key" for the export

    stock.forEach(s => { s.tokens = s.search.split(/[^a-z0-9]+/); s.lvl = parseInt(s.level, 10) || 0; });
    const byKey = {};
    stock.forEach(s => (byKey[s.key] = byKey[s.key] || []).push(s));
    Object.values(byKey).forEach(list => list.sort((a, b) => (a.gp ?? 1e9) - (b.gp ?? 1e9)));

    const RARITY = { uncommon: 'bg-orange-800', rare: 'bg-blue-800', unique: 'bg-purple-800' };
    const star = (item, on) => `<button type="button" class="star text-xl leading-none px-1 ${on ? 'text-yellow-400' : 'text-gray-500 hover:text-yellow-300'}"
        data-wish="${esc(item.key)}" data-name="${esc(item.name)}" aria-pressed="${on}" aria-label="${on ? 'Remove from' : 'Add to'} wishlist: ${esc(item.name)}">${on ? '&#9733;' : '&#9734;'}</button>`;
    const label = s => s.scroll ? `Scroll of ${s.name}` : s.name;
    const levelText = s => s.level ? `${s.scroll ? 'Rank' : 'Lv'} ${esc(s.level)}` : '';

    // ---- results
    const matches = (s, w) => /^\d+$/.test(w) ? s.tokens.includes(w) : s.search.includes(w);
    function filtered() {
        const words = $('q').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
        const kind = $('kind').value, rarity = $('rarity').value;
        const maxLevel = $('maxlevel').value === '' ? null : Number($('maxlevel').value);
        const maxGp = $('maxgp').value === '' ? null : Number($('maxgp').value);
        const out = stock.filter(s => words.every(w => matches(s, w))
            && (!kind || s.kind === kind) && (!rarity || s.rarity === rarity)
            && (maxLevel === null || s.lvl <= maxLevel) && (maxGp === null || (s.gp ?? 0) <= maxGp));
        const sort = $('sort').value;
        const cmp = {
            name: (a, b) => a.name.localeCompare(b.name) || (a.gp ?? 0) - (b.gp ?? 0),
            price: (a, b) => (a.gp ?? 0) - (b.gp ?? 0) || a.name.localeCompare(b.name),
            level: (a, b) => a.lvl - b.lvl || a.name.localeCompare(b.name),
            shop: (a, b) => a.shop.localeCompare(b.shop) || a.name.localeCompare(b.name),
        }[sort];
        return out.sort(cmp);
    }

    function row(s) {
        const id = `${s.slug}|${s.key}`;
        return `<li class="flex items-start gap-2 py-2">
            ${star(s, Wishlist.has(s.key))}
            <label class="pt-1"><span class="sr-only">Pick for Pathbuilder</span>
                <input type="checkbox" class="pick" value="${esc(id)}" ${picked.has(id) ? 'checked' : ''}></label>
            <div class="flex-grow min-w-0">
                <div class="flex flex-wrap items-baseline gap-x-2">
                    <a href="${esc(s.url)}" target="_blank" rel="noopener" class="font-semibold hover:underline">${esc(label(s))}</a>
                    <span class="text-xs text-gray-400">${levelText(s)}</span>
                    ${s.rarity !== 'common' ? `<span class="text-xs px-1.5 rounded ${RARITY[s.rarity] || 'bg-gray-700'}">${esc(s.rarity.toUpperCase())}</span>` : ''}
                    ${s.qty ? `<span class="text-xs text-gray-400">x${s.qty}</span>` : ''}
                </div>
                ${s.summary ? `<p class="text-sm text-gray-400 truncate">${esc(s.summary)}</p>` : ''}
            </div>
            <div class="text-right shrink-0">
                <div class="font-semibold">${esc(s.price)}</div>
                <a href="/players/shop/${esc(s.slug)}" class="text-xs text-blue-300 hover:underline">${esc(s.shop)}</a>
            </div>
        </li>`;
    }

    function render() {
        const list = filtered();
        $('results').innerHTML = list.slice(0, shown).map(row).join('')
            || '<li class="py-6 text-gray-400">Nothing in town matches that.</li>';
        $('result-count').textContent = `${list.length} of ${stock.length} items` + (picked.size ? ` - ${picked.size} picked` : '');
        $('more').hidden = list.length <= shown;
        renderExportBar();
    }

    function renderExportBar() {
        let bar = $('pick-bar');
        if (!picked.size) { if (bar) bar.remove(); return; }
        if (!bar) {
            bar = document.createElement('div');
            bar.id = 'pick-bar';
            bar.className = 'fixed bottom-0 inset-x-0 z-20 bg-gray-800 border-t border-gray-600 p-3 flex flex-wrap items-center justify-center gap-3';
            document.body.appendChild(bar);
        }
        bar.innerHTML = `<span>${picked.size} picked</span>
            <button type="button" id="pick-export" class="bg-blue-700 hover:bg-blue-600 px-3 py-1.5 rounded">Add to Pathbuilder</button>
            <button type="button" id="pick-clear" class="bg-gray-700 hover:bg-gray-600 px-3 py-1.5 rounded">Clear picks</button>`;
    }

    // ---- wishlist
    function renderWishlist() {
        const wished = Wishlist.all();
        $('wish-count').textContent = wished.length ? `(${wished.length})` : '';
        $('wish-empty').hidden = wished.length > 0;
        $('wish-clear').hidden = !wished.length;
        $('wish-export').hidden = !wished.some(w => byKey[w.key]);
        $('wish-list').innerHTML = wished.map(w => {
            const where = byKey[w.key] || [];
            const first = where[0];
            const places = where.length
                ? where.map(s => `<a href="/players/shop/${esc(s.slug)}" class="text-blue-300 hover:underline">${esc(s.shop)}</a> ${esc(s.price)}`).join(', ')
                : '<span class="text-gray-500">Not in stock anywhere this week</span>';
            return `<li class="flex items-start gap-2 py-2">
                ${star({ key: w.key, name: w.name }, true)}
                <div class="min-w-0">
                    <div class="font-semibold ${where.length ? '' : 'text-gray-400'}">${esc(w.key.startsWith('scroll:') ? 'Scroll of ' + w.name : w.name)}
                        ${first && first.level ? `<span class="text-xs text-gray-400 font-normal">${levelText(first)}</span>` : ''}
                        ${where.length ? '<span class="text-xs bg-green-800 text-green-100 rounded px-1.5 ml-1">IN STOCK</span>' : ''}</div>
                    <div class="text-sm">${places}</div>
                </div>
            </li>`;
        }).join('');
    }

    function exportItems(ids) {
        const form = $('pb-form');
        form.innerHTML = ids.map(id => `<input type="hidden" name="item" value="${esc(id)}">`).join('');
        form.submit();
    }

    // ---- events
    ['q', 'kind', 'rarity', 'maxlevel', 'maxgp', 'sort'].forEach(id =>
        $(id).addEventListener('input', () => { shown = PAGE; render(); }));
    $('q').addEventListener('keydown', e => { if (e.key === 'Enter') $('q').blur(); });
    $('more').addEventListener('click', () => { shown += PAGE; render(); });
    document.addEventListener('click', e => {
        const wish = e.target.closest('[data-wish]');
        if (wish) { Wishlist.toggle(wish.dataset.wish, wish.dataset.name); return; }
        if (e.target.id === 'pick-export') exportItems([...picked]);
        if (e.target.id === 'pick-clear') { picked.clear(); render(); }
    });
    $('results').addEventListener('change', e => {
        if (!e.target.classList.contains('pick')) return;
        if (e.target.checked) picked.add(e.target.value); else picked.delete(e.target.value);
        $('result-count').textContent = $('result-count').textContent.replace(/ - \d+ picked$/, '') + (picked.size ? ` - ${picked.size} picked` : '');
        renderExportBar();
    });
    $('wish-export').addEventListener('click', () =>
        exportItems(Wishlist.all().filter(w => byKey[w.key]).map(w => `${byKey[w.key][0].slug}|${w.key}`)));
    $('wish-clear').addEventListener('click', async () => {
        if (await uiConfirm({ title: 'Clear your wishlist?', body: 'Every starred item on this phone is removed.', ok: 'Clear it', danger: true })) Wishlist.clear();
    });
    Wishlist.onChange(() => { renderWishlist(); render(); });

    // ?q=... from a link
    const params = new URLSearchParams(location.search);
    if (params.get('q')) $('q').value = params.get('q');
    renderWishlist();
    render();
})();
