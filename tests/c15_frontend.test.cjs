const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const tick = () => new Promise(resolve => setImmediate(resolve));
async function settle() { await tick(); await tick(); }
const response = (data, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => data });
function deferred() {
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    return { promise, resolve, reject };
}

class Element {
    constructor(tag = 'div', id = '') {
        this.tagName = tag.toUpperCase(); this.id = id; this.nodeType = 1;
        this.children = []; this.listeners = {}; this.className = ''; this.value = '';
        this.textContent = ''; this.innerHTML = ''; this.hidden = false; this.disabled = false;
        this.style = {}; this.dataset = {}; this.options = []; this.open = false;
        const classes = new Set();
        this.classList = { add: name => classes.add(name), remove: name => classes.delete(name),
            contains: name => classes.has(name), toggle: (name, value) => value ? classes.add(name) : classes.delete(name) };
    }
    addEventListener(type, callback) { (this.listeners[type] ||= []).push(callback); }
    async fire(type) { return Promise.all((this.listeners[type] || []).map(callback => callback({ preventDefault() {}, target: this }))); }
    click() { return this.fire('click'); }
    append(...items) { this.children.push(...items); if (this.tagName === 'SELECT') this.options.push(...items.filter(item => item?.tagName === 'OPTION')); }
    appendChild(item) { this.append(item); return item; }
    replaceChildren(...items) { this.children = items; if (this.tagName === 'SELECT') this.options = items.filter(item => item?.tagName === 'OPTION'); }
    querySelector(selector) { if (selector === '[type="submit"]') return this.submitButton ||= new Element('button'); return null; }
    querySelectorAll() { return []; }
    setAttribute(name, value) { this[name] = value; }
    removeAttribute(name) { delete this[name]; }
    reset() {}
    showModal() { this.open = true; }
    close() { this.open = false; }
    contains() { return false; }
    get isConnected() { return true; }
}

function page(script, fetcher, pathname = script.replace('.js', '.html')) {
    const elements = new Map();
    const ids = id => { if (!elements.has(id)) elements.set(id, new Element('div', id)); return elements.get(id); };
    const document = {
        getElementById: ids, createElement: tag => new Element(tag),
        createTextNode: text => ({ nodeType: 3, textContent: text }),
        querySelectorAll: () => [], listeners: {},
        addEventListener(type, callback) { (this.listeners[type] ||= []).push(callback); },
        async ready() { for (const callback of this.listeners.DOMContentLoaded || []) callback(); await settle(); }
    };
    const storage = new Map([['abc_school_session', JSON.stringify({ authenticated: true, user: { role: 'admin', username: 'test' } })]]);
    const sessionStorage = { getItem: key => storage.get(key) || null, setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) };
    const localStorage = { getItem: () => null, setItem: () => {} };
    const alerts = [];
    const windowListeners = {};
    const window = { location: { href: `http://localhost/${pathname}`, search: '' }, API_BASE_URL: 'http://localhost:8000',
        authenticatedFetch: fetcher, getClassSettings: async () => [], getAdminSession: () => JSON.parse(sessionStorage.getItem('abc_school_session')),
        loadAdvances: () => {}, addEventListener(type, callback) { (windowListeners[type] ||= []).push(callback); },
        async fire(type) { for (const callback of windowListeners[type] || []) callback({}); await new Promise(resolve => setTimeout(resolve, 180)); await settle(); } };
    window.schoolSession = {current:{academic_year:"2026-2027",session_revision:"fixture"},check:async () => window.schoolSession.current,label:() => "2026-27"};
    const context = vm.createContext({ window, document, sessionStorage, localStorage, authenticatedFetch: fetcher, URLSearchParams, URL, Headers, AbortSignal,
        console: { error() {}, warn() {}, log() {} }, alert: message => alerts.push(String(message)), confirm: () => true,
        setTimeout, clearTimeout, Date, Number, String, Object, Array, Math, JSON, Promise, encodeURIComponent });
    vm.runInContext(fs.readFileSync(path.join(root, 'admin/frontend/js', script), 'utf8'), context, { filename: script });
    return { ids, document, window, alerts };
}

test('Dashboard resolves partial failure and retries only the failed request', async () => {
    let statsRequests = 0, examRequests = 0;
    const app = page('dashboard.js', async url => {
        if (url.includes('dashboard-stats')) {
            statsRequests++;
            if (statsRequests === 1) throw new Error('offline');
            return response({ total_students: 5, total_teachers: 2, total_classes: 1, total_fees_collected: 0,
                attendance_today: { Present: 1, Absent: 0, Late: 0 }, recent_notices: [], upcoming_events: [] });
        }
        examRequests++;
        return response([]);
    });
    await app.document.ready();
    assert.equal(statsRequests, 1);
    assert.equal(examRequests, 1);
    assert.equal(app.ids('retryDashboardBtn').hidden, false);
    assert.match(app.ids('noticesList').children[0].textContent, /unavailable/i);
    assert.match(app.ids('upcomingExamsList').children[0].textContent, /No scheduled exams/i);
    await app.ids('retryDashboardBtn').click(); await settle();
    assert.equal(statsRequests, 2); assert.equal(examRequests, 1);
    assert.equal(app.ids('statStudents').textContent, 5);
    assert.equal(app.ids('retryDashboardBtn').hidden, true);
});

test('Dashboard exam failure leaves statistics available and retries exams independently', async () => {
    let statsRequests = 0, examRequests = 0;
    const app = page('dashboard.js', async url => {
        if (url.includes('dashboard-stats')) {
            statsRequests++;
            return response({ total_students: 4, total_teachers: 1, total_classes: 1, total_fees_collected: 0,
                attendance_today: {}, recent_notices: [], upcoming_events: [] });
        }
        examRequests++;
        if (examRequests === 1) throw new Error('offline');
        return response([]);
    });
    await app.document.ready();
    assert.equal(app.ids('statStudents').textContent, 4);
    assert.match(app.ids('upcomingExamsList').children[0].textContent, /Could not load exams/i);
    await app.ids('retryDashboardBtn').click(); await settle();
    assert.equal(statsRequests, 1); assert.equal(examRequests, 2);
    assert.equal(app.ids('retryDashboardBtn').hidden, true);
});

test('Fees show real zero on success and unavailable on failed financial reads', async () => {
    let fail = false;
    const app = page('fees.js', async url => {
        if (url.includes('/fees/overview')) {
            if (fail) throw new Error('offline');
            return response({ summary: { collected: 0, outstanding: 0, transactions: 0, billed: 0, advance_balance: 0 }, monthly_collections: [], payment_statuses: {} });
        }
        if (url.includes('/fees/payment-records')) throw new Error('offline');
        return response([]);
    });
    await settle();
    assert.equal(app.ids('totalCollected').textContent, '₹0');
    fail = true;
    await app.ids('tabOverview').click(); await settle();
    assert.equal(app.ids('totalCollected').textContent, '—');
    assert.equal(app.ids('overviewError').hidden, false);
    await app.ids('tabPayments').click(); await settle();
    assert.equal(app.ids('paymentCollected').textContent, '—');
    assert.match(app.ids('paymentRecordsBody').children[0].children[0].textContent, /unavailable/i);
});

test('Salary overview distinguishes real zero from failed data', async () => {
    let fail = false;
    const app = page('salary.js', async url => {
        if (url.includes('/salary/overview')) {
            if (fail) throw new Error('offline');
            return response({ summary: { paid: 0, pending: 0, monthly_payroll: 0, staff_count: 0 }, monthly_paid: [], payment_statuses: {} });
        }
        return response({});
    });
    await settle(); assert.equal(app.ids('ovPaid').textContent, '₹0');
    fail = true;
    await app.ids('tabOverview').click(); await settle();
    assert.equal(app.ids('ovPaid').textContent, '—');
    assert.equal(app.ids('pageError').hidden, false);
});

test('Salary payment blocks repeat clicks and warns after uncertain response', async () => {
    const pending = deferred();
    let writes = 0, failNetwork = false;
    const row = { staff_id: 1, staff_key: 'teacher_1', full_name: 'Synthetic Teacher', post: 'Teacher', section: 'teaching',
        has_salary: true, gross: 500, deductions: 0, net: 500, status: 'Pending' };
    const app = page('salary.js', async (url, options = {}) => {
        if (url.startsWith('/salary/overview')) return response({ summary: {}, monthly_paid: [], payment_statuses: {} });
        if (url.startsWith('/salary/payment-records')) return response({ summary: { payable: 500, paid: 0, pending: 500 }, months: [
            { period: '2026-12', label: 'Dec 2026', status: 'Pending', paid_count: 0, pending_count: 1, paid_amount: 0, pending_amount: 500, total_payable: 500 } ] });
        if (url.startsWith('/salary/payroll') && options.method === 'PUT') { writes++; return failNetwork ? Promise.reject(new Error('timeout')) : pending.promise; }
        if (url.startsWith('/salary/payroll')) return response({ period: '2026-12', label: 'Dec 2026', future: false,
            summary: { pending_count: 1, paid_count: 0, paid: 0, pending: 500, no_salary_count: 0 }, rows: [row] });
        return response({});
    });
    await settle(); await app.ids('tabPayments').click(); await settle();
    const view = app.ids('monthsBody').children[0].children.at(-1).children[0];
    await view.click(); await settle();
    const markPaid = app.ids('monthBody').children[0].children.at(-1).children[0].children[0];
    await markPaid.click();
    const form = app.ids('payForm');
    const first = form.fire('submit');
    const second = form.fire('submit');
    assert.equal(writes, 1);
    assert.equal(app.ids('paySubmit').disabled, true);
    assert.equal(app.ids('paySubmit').textContent, 'Processing…');
    pending.resolve(response({})); await Promise.all([first, second]); await settle();
    assert.equal(app.ids('paySubmit').disabled, false);
    assert.equal(app.ids('payDialog').open, false);
    await markPaid.click(); failNetwork = true;
    await form.fire('submit');
    assert.equal(writes, 2);
    assert.match(app.alerts.at(-1), /outcome is uncertain.*check the payment record/i);
    assert.equal(app.ids('paySubmit').disabled, false);
    assert.equal(app.ids('payDialog').open, true);
});

test('Bulk salary disbursement blocks overlap and restores control after HTTP failure', async () => {
    const pending = deferred();
    let writes = 0;
    const row = { staff_id: 1, staff_key: 'teacher_1', full_name: 'Synthetic Teacher', post: 'Teacher', section: 'teaching',
        has_salary: true, gross: 500, deductions: 0, net: 500, status: 'Pending' };
    const app = page('salary.js', async (url, options = {}) => {
        if (url.startsWith('/salary/overview')) return response({ summary: {}, monthly_paid: [], payment_statuses: {} });
        if (url.startsWith('/salary/payment-records')) return response({ summary: {}, months: [{ period: '2026-12', label: 'Dec 2026' }] });
        if (url.startsWith('/salary/disburse') && options.method === 'POST') { writes++; return pending.promise; }
        if (url.startsWith('/salary/payroll')) return response({ period: '2026-12', label: 'Dec 2026', future: false,
            summary: { pending_count: 1, paid_count: 0, paid: 0, pending: 500, no_salary_count: 0 }, rows: [row] });
        return response({});
    });
    await settle(); await app.ids('tabPayments').click(); await settle();
    await app.ids('monthsBody').children[0].children.at(-1).children[0].click(); await settle();
    await app.ids('payAllBtn').click();
    const form = app.ids('bulkForm');
    const first = form.fire('submit'), second = form.fire('submit');
    assert.equal(writes, 1);
    assert.equal(form.querySelector('[type="submit"]').disabled, true);
    pending.resolve(response({ detail: 'Not permitted' }, 403));
    await Promise.all([first, second]);
    assert.equal(form.querySelector('[type="submit"]').disabled, false);
    assert.equal(app.ids('bulkDialog').open, true);
    assert.equal(app.alerts.at(-1), 'Not permitted');
});

test('Fee Head and Fee Structure submissions each reject overlapping clicks', async () => {
    let headWrites = 0, structureWrites = 0;
    const headPending = deferred(), structurePending = deferred();
    const app = page('fees.js', async (url, options = {}) => {
        if (url.includes('/fees/overview')) return response({ summary: {}, monthly_collections: [], payment_statuses: {} });
        if (url.includes('/fees/heads') && options.method === 'POST') { headWrites++; return headPending.promise; }
        if (url.includes('/fees/structures/bulk') && options.method === 'PUT') { structureWrites++; return structurePending.promise; }
        if (url.includes('/fees/heads')) return response([{ head_id: 1, name: 'Monthly Fee', frequency: 'monthly', system_code: 'MONTHLY_FEE' }]);
        if (url.includes('/fees/structures')) return response([]);
        return response([]);
    });
    await settle();
    app.ids('feeHeadName').value = 'Synthetic Head'; app.ids('feeHeadFrequency').value = 'monthly';
    const form = app.ids('feeHeadForm');
    const headFirst = form.fire('submit'), headSecond = form.fire('submit');
    assert.equal(headWrites, 1);
    assert.equal(form.querySelector('[type="submit"]').disabled, true);
    headPending.resolve(response({ detail: 'Invalid head' }, 400));
    await Promise.all([headFirst, headSecond]);
    assert.equal(form.querySelector('[type="submit"]').disabled, false);
    assert.equal(app.ids('feeHeadName').value, 'Synthetic Head');
    await app.ids('tabStructure').click(); await settle();
    const row = new Element('tr'); row.dataset.className = 'A';
    row.querySelector = () => ({ value: '100' });
    app.document.querySelectorAll = selector => selector.includes('structureTableBody tr') ? [row] : [];
    const save = app.ids('saveStructureBtn');
    const first = save.click(), second = save.click();
    assert.equal(structureWrites, 1); assert.equal(save.disabled, true);
    structurePending.resolve(response({})); await Promise.all([first, second]);
    assert.equal(save.disabled, false);
    assert.match(app.alerts.at(-1), /Fee structure saved/);
});

test('Student fee refresh keeps old data, warns, retries, and clears warning on success', async () => {
    let feeRequests = 0;
    const app = page('student_details.js', async url => {
        if (url.includes('/students/details')) return response({ student_id: 1, full_name: 'Synthetic Student', class: 'A', section: 'A' });
        if (url.includes('/fees/student-payments')) {
            feeRequests++;
            if (feeRequests === 2) throw new Error('offline');
            return response({ academic_year: '2026-2027', summary: { total_fee: 100, paid_amount: 0, advance_balance: 0,
                pending_amount: 100, outstanding: 100 }, schedule: [], other_fees: [], payments: [] });
        }
        return response([]);
    }, 'student_details.html');
    app.window.location.search = '?student_id=1&tab=fees';
    await app.document.ready();
    assert.equal(app.ids('feesContent').hidden, false);
    await app.window.fire('focus');
    assert.equal(feeRequests, 2);
    assert.equal(app.ids('feesContent').hidden, false);
    assert.match(app.ids('feesMessage').children[0].textContent, /out of date/i);
    await app.ids('feesMessage').children[1].click(); await settle();
    assert.equal(feeRequests, 3);
    assert.equal(app.ids('feesMessage').hidden, true);
    assert.equal(app.ids('feesMessage').classList.contains('is-error'), false);
});

test('Student attendance refresh retains data with a warning until retry succeeds', async () => {
    let attendanceRequests = 0;
    const app = page('student_details.js', async url => {
        if (url.includes('/students/details')) return response({ student_id: 1, full_name: 'Synthetic Student', class: 'A', section: 'A' });
        if (url.includes('/attendance')) {
            attendanceRequests++;
            if (attendanceRequests === 2) throw new Error('offline');
            return response([]);
        }
        return response([]);
    }, 'student_details.html');
    app.window.location.search = '?student_id=1&tab=attendance';
    await app.document.ready();
    assert.equal(app.ids('attendanceContent').hidden, false);
    await app.window.fire('focus');
    assert.equal(attendanceRequests, 2);
    assert.equal(app.ids('attendanceContent').hidden, false);
    assert.match(app.ids('attendanceMessage').children[0].textContent, /out of date/i);
    await app.ids('attendanceMessage').children[1].click(); await settle();
    assert.equal(attendanceRequests, 3);
    assert.equal(app.ids('attendanceMessage').hidden, true);
    assert.equal(app.ids('attendanceMessage').classList.contains('is-error'), false);
});

test('Exam create and marks batch save block repeated submissions', async () => {
    const createPending = deferred(), marksPending = deferred();
    let creates = 0, saves = 0, failCreate = false, failMarks = false;
    const app = page('exam.js', async (url, options = {}) => {
        if (url.endsWith('/classes')) return response([]);
        if (url.endsWith('/exams') && options.method === 'POST') { creates++; return failCreate ? response({ detail: 'Invalid exam' }, 400) : createPending.promise; }
        if (url.endsWith('/exams')) return response([{ id: 1, name: 'Synthetic Exam', classes: [{ class_id: 1, name: 'A' }] }]);
        if (url.includes('/class-subjects')) return response([{ class_subject_id: 11, subject_name: 'Math', effective_max_marks: 100 }]);
        if (url.includes('/result-sheet')) return response({ exam_id: 1, class_subject_id: 11, max_marks: 100,
            students: [{ student_id: 1, admission_no: 'S1', full_name: 'Synthetic Student', section: 'A' }] });
        if (url.includes('/results/batch') && options.method === 'POST') { saves++; return failMarks ? response({ detail: 'Invalid marks' }, 400) : marksPending.promise; }
        return response({});
    });
    await app.document.ready();
    app.ids('examName').value = 'Synthetic Exam'; app.ids('examDefaultMaxMarks').value = '100';
    app.ids('examClassList').querySelectorAll = () => [{ value: '1' }];
    const first = app.ids('scheduleExamForm').fire('submit');
    const second = app.ids('scheduleExamForm').fire('submit');
    assert.equal(creates, 1); assert.equal(app.ids('examSubmitBtn').disabled, true);
    createPending.resolve(response({})); await Promise.all([first, second]);
    assert.equal(app.ids('examSubmitBtn').disabled, false);
    failCreate = true;
    await app.ids('scheduleExamForm').fire('submit');
    assert.equal(creates, 2); assert.equal(app.ids('examSubmitBtn').disabled, false);
    assert.equal(app.ids('examName').value, 'Synthetic Exam');
    await app.ids('openResultEntryBtn').click(); await settle();
    app.ids('resExamSelect').value = '1'; await app.ids('resExamSelect').fire('change');
    app.ids('resClassSelect').value = '1'; await app.ids('resClassSelect').fire('change');
    app.ids('resSubjectSelect').value = '11'; await app.ids('resSubjectSelect').fire('change'); await settle();
    const mark = new Element('input'); mark.value = '80'; mark.dataset.studentId = '1';
    app.ids('resultsTableBody').querySelectorAll = () => [mark];
    const marksFirst = app.ids('saveResultBatchBtn').click();
    const marksSecond = app.ids('saveResultBatchBtn').click();
    assert.equal(saves, 1); assert.equal(app.ids('saveResultBatchBtn').disabled, true);
    marksPending.resolve(response({ saved_count: 1, max_marks: 100 })); await Promise.all([marksFirst, marksSecond]);
    assert.equal(app.ids('saveResultBatchBtn').disabled, false);
    assert.match(app.ids('resultEntryFeedback').textContent, /Saved 1 mark/);
    failMarks = true;
    await app.ids('saveResultBatchBtn').click();
    assert.equal(saves, 2); assert.equal(app.ids('saveResultBatchBtn').disabled, false);
    assert.equal(mark.value, '80');
});
