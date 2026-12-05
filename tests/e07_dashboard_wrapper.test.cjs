const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const tick = () => new Promise(resolve => setImmediate(resolve));
async function settle() { await tick(); await tick(); }
const response = (data, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => data });

class Element {
    constructor(id) { this.id = id; this.children = []; this.listeners = {}; this.hidden = false; this.disabled = false; this.textContent = ''; this.innerHTML = ''; this.style = {}; }
    addEventListener(type, callback) { (this.listeners[type] ||= []).push(callback); }
    async fire(type) { return Promise.all((this.listeners[type] || []).map(callback => callback({ preventDefault() {}, target: this }))); }
    replaceChildren(...children) { this.children = children; }
    appendChild(child) { this.children.push(child); return child; }
    setAttribute() {}
}

async function loadDashboard(fetcher) {
    const elements = new Map();
    const get = id => { if (!elements.has(id)) elements.set(id, new Element(id)); return elements.get(id); };
    const document = { getElementById: get, createElement: tag => new Element(tag),
        addEventListener(type, callback) { if (type === 'DOMContentLoaded') this.ready = callback; } };
    const window = { authenticatedFetch: fetcher, getAdminSession: () => ({ user: { role: 'admin' } }),
        location: { pathname: '/html/dashboard.html', replace() {} } };
    const context = vm.createContext({ window, document, console: { error() {}, warn() {} },
        AbortSignal: { timeout: ms => ({ timeout: ms }) }, Promise, setImmediate,
        String, Number, Array, Math, JSON, Date });
    vm.runInContext(fs.readFileSync(path.join(root, 'admin/frontend/js/dashboard.js'), 'utf8'), context,
        { filename: 'dashboard.js' });
    await document.ready(); await settle();
    return { elements, window };
}

const dashboardPayload = (overrides = {}) => ({
    total_students: 0, total_teachers: 0, total_classes: 0, total_fees_collected: 0,
    attendance_today: { Present: 0, Absent: 0, Late: 0 }, recent_notices: [], upcoming_events: [],
    ...overrides,
});

test('Dashboard delegates relative endpoints to the canonical client once each', async () => {
    const calls = [];
    await loadDashboard(async (url, options) => {
        calls.push({ url, options });
        return url === '/exams' ? response([]) : response(dashboardPayload());
    });
    assert.deepEqual(calls.map(call => call.url).sort(), ['/admin/dashboard-stats', '/exams']);
    assert.ok(calls.every(call => call.options?.signal));
});

test('Dashboard preserves genuine zero values', async () => {
    const app = await loadDashboard(async url => url === '/exams'
        ? response([]) : response(dashboardPayload()));
    assert.equal(app.elements.get('statStudents').textContent, 0);
    assert.equal(app.elements.get('statFees').textContent, '₹0');
    assert.equal(app.elements.get('attPresent').textContent, 0);
});

test('Dashboard keeps successful data when one endpoint fails and retries it', async () => {
    let examCalls = 0;
    const app = await loadDashboard(async url => {
        if (url === '/exams' && ++examCalls === 1) throw Object.assign(new Error('expired'), { status: 401 });
        return url === '/exams' ? response([]) : response(dashboardPayload({ total_students: 7 }));
    });
    assert.equal(app.elements.get('statStudents').textContent, 7);
    assert.match(app.elements.get('upcomingExamsList').children[0].textContent, /Could not load exams/i);
    await app.elements.get('retryDashboardBtn').fire('click'); await settle();
    assert.equal(examCalls, 2);
    assert.equal(app.elements.get('retryDashboardBtn').hidden, true);
});

test('Missing shared client fails safely and resolves loading state', async () => {
    const app = await loadDashboard(undefined);
    assert.equal(app.elements.get('statStudents').textContent, '—');
    assert.equal(app.elements.get('statFees').textContent, '—');
    assert.equal(app.elements.get('retryDashboardBtn').disabled, false);
});

test('Dashboard contains no fallback API client or hardcoded origin', () => {
    const source = fs.readFileSync(path.join(root, 'admin/frontend/js/dashboard.js'), 'utf8');
    assert.doesNotMatch(source, /127\.0\.0\.1:8000/);
    assert.doesNotMatch(source, /async function authenticatedFetch/);
    assert.doesNotMatch(source, /\bfetch\s*\(/);
});
