// The session chip in the GM nav bar: floor, dice jar and party level, on
// every GM page. gm.js calls updateGmStatus() whenever the session changes;
// other pages load it once, and again when the tab comes back into view.

function updateGmStatus(state) {
    const chip = document.getElementById('gm-status');
    if (!chip || !state) return;
    const jar = state.dice_jar;
    const at = state.roll_at;
    const pips = Array.from({ length: Math.max(at, jar) }, (_, i) =>
        `<span class="pip${i < jar ? (i < at ? ' on' : ' over') : ''}"></span>`).join('');
    const n = v => String(v).replace(/[^0-9]/g, '');
    chip.innerHTML = `<span><span class="lbl">Floor </span><b>${n(state.floor)}</b></span><span class="sep"></span>`
        + `<span class="pips" aria-hidden="true">${pips}</span><span><span class="lbl">Jar </span><b>${n(jar)}/${n(at)}</b></span><span class="sep"></span>`
        + `<span><span class="lbl">Party </span><b>Lv ${n(state.party_level)}</b></span>`;
    chip.setAttribute('aria-label', `Floor ${n(state.floor)}, dice jar ${n(jar)} of ${n(at)}, party level ${n(state.party_level)}`);
    chip.classList.toggle('full', jar >= at);
    chip.hidden = false;
}

(function () {
    if (document.getElementById('session-bar')) return;  // the dungeon turn page: gm.js drives it
    const load = () => fetch('/api/session').then(r => (r.ok ? r.json() : null)).then(updateGmStatus).catch(() => {});
    load();
    document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
})();
