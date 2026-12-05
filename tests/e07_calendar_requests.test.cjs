const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const root = path.resolve(__dirname, '..');

function loadSharedScript(pathname, fetcher) {
    const elements = new Map();
    const element = id => {
        if (!elements.has(id)) {
            elements.set(id, {
                id,
                children: [],
                style: {},
                classList: { add() {}, remove() {} },
                addEventListener() {},
                querySelector() { return null; },
                appendChild() {},
                remove() {},
                setAttribute() {},
                textContent: "",
            });
        }
        return elements.get(id);
    };
    const document = {
        getElementById: element,
        querySelector() { return null; },
        addEventListener() {},
        createElement: () => element("created"),
    };
    const storage = new Map([
        ["abc_school_session", JSON.stringify({ authenticated: true, user: { role: "admin" } })],
    ]);
    const window = {
        API_BASE_URL: "http://localhost:8000",
        location: { pathname, replace() {} },
        authenticatedFetch: fetcher,
        getAdminSession: () => ({ authenticated: true, user: { role: "admin" } }),
    };
    const context = vm.createContext({
        window,
        document,
        sessionStorage: {
            getItem: key => storage.get(key) || null,
            setItem: (key, value) => storage.set(key, value),
            removeItem: key => storage.delete(key),
        },
        console: { error() {}, warn() {}, log() {} },
        alert() {},
        JSON, String, Number, Array, Boolean, Date, Math, Promise, URL,
        setTimeout, clearTimeout,
    });
    vm.runInContext(
        fs.readFileSync(path.join(root, "admin/frontend/js/script.js"), "utf8"),
        context,
        { filename: "script.js" },
    );
    return window;
}

test("calendar page skips the shared duplicate events request", () => {
    let requests = 0;
    loadSharedScript("/html/calendar.html", async url => {
        if (String(url).includes("/calendar/events")) requests += 1;
        return { ok: true, json: async () => [] };
    });
    assert.equal(requests, 0);
});

test("other authenticated pages retain the shared notification request", async () => {
    let requests = 0;
    loadSharedScript("/html/dashboard.html", async url => {
        if (String(url).includes("/calendar/events")) requests += 1;
        return { ok: true, json: async () => [] };
    });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(requests, 1);
});

test("calendar reuses the shared notification updater", () => {
    const source = fs.readFileSync(path.join(root, "admin/frontend/js/calendar.js"), "utf8");
    assert.match(source, /window\.updateUrgentNotifications\(allEvents\)/);
    assert.match(source, /calendar\/events/);
});
