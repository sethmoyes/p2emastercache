// Shared by every page: safe HTML, JSON requests with real errors, and the
// GM login prompt.

const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g,
    c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function gmLogin() {
    const password = await uiPrompt({ title: 'GM password', type: 'password', ok: 'Log in' });
    if (password === null) return false;
    const res = await fetch('/api/gm-login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password })
    });
    if (!res.ok) await uiAlert({ title: 'Incorrect password', body: 'That is not the GM password.' });
    return res.ok;
}

/**
 * fetch() a JSON API. `body` is sent as JSON. Throws an Error carrying the
 * server's message on any non-2xx reply. When the server wants the GM
 * password, asks for it once and retries.
 */
async function api(url, { method = 'GET', body, raw = false } = {}) {
    const options = { method };
    if (body !== undefined) {
        options.headers = { 'Content-Type': 'application/json' };
        options.body = JSON.stringify(body);
    }
    let res = await fetch(url, options);
    if (res.status === 401 && await gmLogin()) {
        res = await fetch(url, options);
    }
    if (!res.ok) {
        let message = `${res.status} ${res.statusText}`;
        let data = null;
        try { data = await res.json(); message = data.error || message; } catch (e) {}
        const error = new Error(message);
        error.status = res.status;
        error.data = data;
        throw error;
    }
    return raw ? res : res.json();
}

function errorCard(message) {
    return `<div class="bg-red-950 border border-red-600 text-red-200 rounded-lg p-4">
        <p class="font-bold">Something went wrong</p>
        <p class="text-sm mt-1">${esc(message)}</p>
    </div>`;
}
