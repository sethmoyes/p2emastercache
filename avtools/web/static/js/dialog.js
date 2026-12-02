// The app's own confirm / alert / prompt, in place of the browser's grey boxes.
// Loaded by base.html (every page) and atlas.html. Each page's design tokens
// (--surface, --ink, --accent, --display ...) style it, so it looks like the page
// it opens on: the GM screen, the town, a shop in light or dark mode.
//
//   if (await uiConfirm({ title: 'End combat?', body: '...', ok: 'End combat', danger: true })) ...
//   await uiAlert('Could not save: ...');
//   const pw = await uiPrompt({ title: 'GM password', type: 'password', ok: 'Log in' });   // null if cancelled
//
// A plain string works for any of them. `icon` is optional SVG markup shown above the title.
(function () {
    const CSS = `
.ui-dlg { border: 1px solid var(--line2, var(--line, rgba(255,255,255,.18))); border-radius: var(--radius, 12px);
  background: var(--surface, #1d1825); color: var(--ink, #f2ede6); padding: 0; width: min(26rem, calc(100vw - 2rem));
  box-shadow: 0 24px 60px -12px rgba(0,0,0,.75), 0 0 0 1px rgba(0,0,0,.3); font-size: 1rem; line-height: 1.5; }
.ui-dlg::backdrop { background: rgba(5, 3, 10, .62); }
.ui-dlg form { margin: 0; padding: 1.25rem 1.25rem 1rem; display: grid; gap: .75rem; }
.ui-dlg-icon { justify-self: center; color: var(--accent, #e6b45a); }
.ui-dlg-icon svg { display: block; width: 2.75rem; height: 2.75rem; fill: currentColor; }
.ui-dlg h2 { margin: 0; font-family: var(--display, Georgia, serif); font-size: 1.25rem; font-weight: 700;
  letter-spacing: .03em; color: var(--accent, #e6b45a); text-align: center; overflow-wrap: anywhere; }
.ui-dlg p { margin: 0; color: var(--ink2, var(--ink, #f2ede6)); text-align: center; white-space: pre-line; overflow-wrap: anywhere; }
.ui-dlg input { width: 100%; box-sizing: border-box; min-height: 2.75rem; padding: .5rem .75rem; font: inherit;
  color: var(--ink, #f2ede6); background: var(--bg2, var(--bg, #110e15)); border: 1px solid var(--line2, var(--line, #4d4160));
  border-radius: calc(var(--radius, 12px) - 4px); }
.ui-dlg input:focus-visible, .ui-dlg button:focus-visible { outline: 3px solid var(--accent, #e6b45a); outline-offset: 2px; }
.ui-dlg-btns { display: flex; gap: .6rem; justify-content: center; flex-wrap: wrap; margin-top: .25rem; }
.ui-dlg-btns button { flex: 1 1 8rem; min-height: 2.75rem; padding: .5rem 1rem; font: inherit; font-weight: 700;
  border-radius: calc(var(--radius, 12px) - 4px); cursor: pointer; border: 1px solid transparent; }
.ui-dlg .ui-ok { background: var(--accent, #e6b45a); color: var(--on-accent, #1b1206); }
.ui-dlg .ui-ok.danger { background: var(--ember, #b8401d); color: #fff; }
.ui-dlg .ui-cancel { background: transparent; color: var(--ink, #f2ede6); border-color: var(--line2, var(--line, #4d4160)); }
.ui-dlg .ui-cancel:hover { background: var(--raised, rgba(255,255,255,.06)); }
@media (prefers-reduced-motion: no-preference) {
  .ui-dlg[open] { animation: ui-dlg-in .16s ease-out; }
  .ui-dlg[open]::backdrop { animation: ui-dlg-fade .16s ease-out; }
}
@keyframes ui-dlg-in { from { opacity: 0; transform: translateY(8px) scale(.98); } }
@keyframes ui-dlg-fade { from { opacity: 0; } }`;

    const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g,
        c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    function ensureStyle() {
        if (document.getElementById('ui-dlg-style')) return;
        const style = document.createElement('style');
        style.id = 'ui-dlg-style';
        style.textContent = CSS;
        document.head.appendChild(style);
    }

    // kind: 'confirm' | 'alert' | 'prompt'. Resolves true/false, undefined, or the text/null.
    function open(kind, opts) {
        if (typeof opts === 'string') opts = { body: opts };
        opts = opts || {};
        ensureStyle();
        const title = opts.title || (kind === 'alert' ? 'Heads up' : kind === 'prompt' ? '' : 'Are you sure?');
        const ok = opts.ok || (kind === 'confirm' ? 'Yes' : 'OK');
        const dlg = document.createElement('dialog');
        dlg.className = 'ui-dlg';
        dlg.setAttribute('aria-labelledby', 'ui-dlg-title');
        dlg.innerHTML = `<form method="dialog">
            ${opts.icon ? `<div class="ui-dlg-icon" aria-hidden="true">${opts.icon}</div>` : ''}
            ${title ? `<h2 id="ui-dlg-title">${esc(title)}</h2>` : ''}
            ${opts.body ? `<p>${esc(opts.body)}</p>` : ''}
            ${kind === 'prompt' ? `<input type="${opts.type === 'password' ? 'password' : 'text'}" aria-label="${esc(opts.label || title || 'Answer')}"
                autocomplete="${opts.type === 'password' ? 'current-password' : 'off'}" value="${esc(opts.value || '')}">` : ''}
            <div class="ui-dlg-btns">
                ${kind !== 'alert' ? `<button type="button" class="ui-cancel">${esc(opts.cancel || 'Cancel')}</button>` : ''}
                <button type="submit" class="ui-ok${opts.danger ? ' danger' : ''}" value="ok">${esc(ok)}</button>
            </div></form>`;
        document.body.appendChild(dlg);
        const input = dlg.querySelector('input');
        return new Promise(resolve => {
            let answered = false;
            const finish = yes => {
                if (answered) return;
                answered = true;
                const value = input ? input.value : '';
                if (dlg.open) dlg.close();
                dlg.remove();
                resolve(kind === 'confirm' ? yes : kind === 'prompt' ? (yes ? value : null) : undefined);
            };
            dlg.querySelector('form').addEventListener('submit', e => { e.preventDefault(); finish(true); });
            const cancel = dlg.querySelector('.ui-cancel');
            if (cancel) cancel.addEventListener('click', () => finish(false));
            dlg.addEventListener('cancel', e => { e.preventDefault(); finish(kind === 'alert'); });   // Esc
            dlg.addEventListener('click', e => { if (e.target === dlg) finish(kind === 'alert'); });    // the backdrop
            dlg.showModal();
            (input || dlg.querySelector(kind === 'confirm' && opts.danger ? '.ui-cancel' : '.ui-ok')).focus();
        });
    }

    window.uiConfirm = opts => open('confirm', opts);
    window.uiAlert = opts => open('alert', opts);
    window.uiPrompt = opts => open('prompt', opts);
})();
