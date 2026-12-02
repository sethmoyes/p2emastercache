// The player's wishlist: items they want, kept in this browser only. Shared by
// the shop pages and the item search. Keys match the Pathbuilder picks
// ("item:Name" or "scroll:Name"), so a wished item is found in any shop.
window.Wishlist = (function () {
    const KEY = 'otariWishlist';
    let list = [];
    try { list = JSON.parse(localStorage.getItem(KEY) || '[]').filter(w => w && w.key); } catch (e) { list = []; }
    const listeners = [];
    function save() {
        try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
        listeners.forEach(fn => fn(list));
    }
    return {
        all: () => list.slice(),
        has: key => list.some(w => w.key === key),
        toggle(key, name) {
            if (this.has(key)) list = list.filter(w => w.key !== key);
            else list.push({ key, name });
            save();
            return this.has(key);
        },
        remove(key) { list = list.filter(w => w.key !== key); save(); },
        clear() { list = []; save(); },
        onChange: fn => listeners.push(fn),
    };
})();
