const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const tick = () => new Promise(resolve => setImmediate(resolve));

class Element {
    constructor(id) {
        this.id = id; this.value = ''; this.children = []; this.listeners = {};
        this.textContent = ''; this.innerHTML = '';
        this.classList = { add() {}, remove() {} };
    }
    addEventListener(type, callback) { (this.listeners[type] ||= []).push(callback); }
    replaceChildren(...children) { this.children = children; }
    appendChild(child) { this.children.push(child); return child; }
    append(...children) { this.children.push(...children); }
    setAttribute() {}
    querySelector() { return null; }
    fire(type) { return Promise.all((this.listeners[type] || []).map(callback => callback({ target: this }))); }
}

async function load(scriptName, fetcher, withClient = true) {
    const elements = new Map();
    const get = id => { if (!elements.has(id)) elements.set(id, new Element(id)); return elements.get(id); };
    const location = { pathname: `/html/${scriptName.replace('.js', '.html')}`, href: '' };
    const window = { location, authenticatedFetch: withClient ? fetcher : undefined,
        showDeleteConfirmationModal() {} };
    const document = { getElementById: get, createElement: tag => new Element(tag),
        querySelectorAll: () => [] };
    const context = vm.createContext({ window, document, console: { error() {} }, alert() {},
        String, Number, Array, Set, URLSearchParams, encodeURIComponent, Promise });
    vm.runInContext(fs.readFileSync(path.join(root, 'admin/frontend/js', scriptName), 'utf8'), context,
        { filename: scriptName });
    await tick(); await tick();
    return { elements, window };
}

const response = (payload, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => payload });

for (const [script, endpoint, bodyId, countId] of [
    ['student.js', '/students', 'studentTableBody', 'studentResultCount'],
    ['teacher.js', '/teachers', 'teacherTableBody', 'teacherResultCount'],
]) {
    test(`${script} uses the canonical relative GET endpoint`, async () => {
        const calls = [];
        const app = await load(script, async (url, options) => { calls.push({ url, options });
            return response(script === 'student.js' ? [{ student_id: 1, full_name: 'A', class: '1', section: 'A' }]
                : [{ teacher_id: 1, full_name: 'T', phone: '1', post: 'Teacher' }]);
        });
        assert.equal(calls.length, 1);
        assert.equal(calls[0].url, endpoint);
        assert.equal(calls[0].options, undefined);
        assert.ok(app.elements.get(bodyId).children.length > 0);
        assert.match(app.elements.get(countId).textContent, /Showing 1/);
    });

    test(`${script} preserves empty, malformed, HTTP-error and network states`, async () => {
        for (const result of [response([]), response({ unexpected: true }),
            response({ detail: 'expired' }, 401), response({ detail: 'forbidden' }, 403)]) {
            const app = await load(script, async () => result);
            assert.match(app.elements.get(bodyId).children[0].children[0].textContent,
                /No (students|teachers)|Unable to load/i);
        }
        const app = await load(script, async () => { throw new Error('offline'); });
        assert.match(app.elements.get(bodyId).children[0].children[0].textContent, /Unable to load/i);
    });

    test(`${script} has no unsafe API-origin fallback when shared client is missing`, async () => {
        const app = await load(script, null, false);
        assert.match(app.elements.get(bodyId).children[0].children[0].textContent, /Unable to load/i);
        assert.doesNotMatch(fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8'),
            /127\.0\.0\.1:8000/);
    });
}
