const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const tick = () => new Promise(resolve => setImmediate(resolve));
const response = (data, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => data });

class Element {
    constructor(id) {
        this.id = id; this.children = []; this.listeners = {}; this.dataset = {};
        this.style = {}; this.className = ''; this.hidden = false; this.disabled = false;
        this.value = ''; this.textContent = ''; this.innerHTML = '';
        this.classList = { add() {}, remove() {}, toggle() {} };
    }
    addEventListener(type, callback) { (this.listeners[type] ||= []).push(callback); }
    async fire(type) {
        const event = { preventDefault() {}, target: this };
        return Promise.all((this.listeners[type] || []).map(callback => callback(event)));
    }
    replaceChildren(...children) { this.children = children; }
    appendChild(child) { this.children.push(child); return child; }
    append(...children) { this.children.push(...children); }
    setAttribute() {}
    removeAttribute() {}
    querySelector() { return null; }
    showModal() {}
    close() {}
}

async function loadModule(script, search, fetcher) {
    const elements = new Map();
    const get = id => { if (!elements.has(id)) elements.set(id, new Element(id)); return elements.get(id); };
    const document = {
        body: new Element('body'), hidden: false,
        getElementById: get, createElement: tag => new Element(tag), createTextNode: text => ({ textContent: text }),
        querySelectorAll: () => [],
        addEventListener(type, callback) { if (type === 'DOMContentLoaded') callback(); },
    };
    const window = {
        schoolSession: {current:{academic_year:"2026-2027"},check:async () => ({academic_year:"2026-2027"})},
        authenticatedFetch: fetcher,
        location: { search, pathname: `/html/${script.replace('.js', '.html')}`, origin: 'http://localhost', href: `http://localhost/html/${script.replace('.js', '.html')}${search}` },
        addEventListener() {}, print() {},
        showDeleteConfirmationModal() {}, getAdminSession: () => ({ user: { role: 'admin' } }),
    };
    const context = vm.createContext({ window, document, console: { error() {}, warn() {} }, alert() {}, confirm: () => true,
        URLSearchParams, URL, Promise, String, Number, Array, Set, Map, Date, Math, JSON, encodeURIComponent,
        setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {} }, setImmediate });
    vm.runInContext(fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8'), context, { filename: script });
    await tick(); await tick();
    return { elements, window };
}

const cases = [
    ['student_details.js', '?student_id=7', '/students/details?student_id=7', { student_id: 7, full_name: 'Student', class: '1', section: 'A' }],
    ['teacher_details.js', '?teacher_id=8', '/teachers/details?teacher_id=8', { teacher_id: 8, full_name: 'Teacher', post: 'Teacher' }],
    ['non_teaching_staff_details.js', '?staff_key=staff_9', '/non-teaching-staff/staff_9', { staff_id: 9, staff_key: 'staff_9', full_name: 'Staff', post: 'Office' }],
];

for (const [script, search, expectedEndpoint, payload] of cases) {
    test(`${script} delegates its initial request to the canonical client`, async () => {
        const calls = [];
        await loadModule(script, search, async (url, options) => { calls.push({ url, options }); return response(payload); });
        assert.equal(calls[0].url, expectedEndpoint);
        assert.equal(calls[0].options?.method || 'GET', 'GET');
        assert.ok(calls.every(call => !String(call.url).includes('127.0.0.1')));
    });

    test(`${script} fails safely when the canonical client is unavailable`, async () => {
        const app = await loadModule(script, search, undefined);
        assert.ok(app.elements.size > 0);
        assert.doesNotMatch(fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8'),
            /127\.0\.0\.1:8000/);
    });
}

test('detail wrappers contain no direct fetch implementation or independent API base helper', () => {
    for (const script of cases.map(item => item[0])) {
        const source = fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8');
        assert.doesNotMatch(source, /function\s+getApiBase/);
        assert.doesNotMatch(source, /\bfetch\s*\(/);
    }
});

test('non-teaching staff detail mutation preserves PUT method, relative path and JSON body', async () => {
    const calls = [];
    const app = await loadModule('non_teaching_staff_details.js', '?staff_key=staff_9', async (url, options) => {
        calls.push({ url, options });
        return calls.length === 1
            ? response({ staff_id: 9, staff_key: 'staff_9', full_name: 'Staff', post: 'Office', address: {} })
            : response({ message: 'updated' });
    });
    await app.elements.get('editStaffBtn').fire('click');
    await app.elements.get('editStaffForm').fire('submit');
    assert.equal(calls[1].url, '/non-teaching-staff/staff_9');
    assert.equal(calls[1].options.method, 'PUT');
    assert.equal(calls[1].options.headers['Content-Type'], 'application/json');
    assert.equal(typeof calls[1].options.body, 'string');
});

test('detail modules retain their existing related-record endpoint contracts', () => {
    const expected = {
        'student_details.js': ['/attendance?student_id=', '/fees/student-payments?', '/students/'],
        'teacher_details.js': ['/teacher-attendance?teacher_id=', '/teachers/', '/teachers/details?'],
        'non_teaching_staff_details.js': ['/staff-attendance?staff_key=', '/salary/staff/', '/non-teaching-staff/'],
    };
    for (const [script, paths] of Object.entries(expected)) {
        const source = fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8');
        for (const endpoint of paths) assert.match(source, new RegExp(endpoint.replace(/[?]/g, '\\$&')));
    }
});
