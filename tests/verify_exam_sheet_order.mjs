// Use a disposable Chrome profile with remote debugging on loopback. In an
// authenticated Exam results dialog, select a class with two active subjects
// having distinct maximum marks and at least one student. This check only reads.
// node tests/verify_exam_sheet_order.mjs <debug-port> <exam-tab-target-id>
import assert from "node:assert/strict";
import { once } from "node:events";

const [port, targetId] = process.argv.slice(2);
assert(/^\d+$/.test(port) && targetId, "Supply the local debug port and exam tab target ID.");
const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const target = targets.find(item => item.id === targetId);
assert(target, "Exam tab unavailable.");
const url = new URL(target.url);
assert(["localhost", "127.0.0.1"].includes(url.hostname) && url.pathname.endsWith("/exam.html"));
await fetch(`http://127.0.0.1:${port}/json/activate/${targetId}`);
const socket = new WebSocket(target.webSocketDebuggerUrl);
await once(socket, "open");

async function verifyInBrowser() {
    const subjects = document.getElementById("resSubjectSelect");
    const choices = Array.from(subjects.options).filter(option => option.value);
    const maxima = choices.slice(0, 2).map(option => option.text.match(/Max: (\d+)/)?.[1]);
    if (maxima.length !== 2 || !maxima.every(Boolean) || maxima[0] === maxima[1]) {
        throw new Error("The two fixture subjects must have distinct mark limits.");
    }
    const client = window.authenticatedFetch;
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    let firstArrived = false;
    async function waitFor(condition) {
        const deadline = performance.now() + 8000;
        while (!condition()) {
            if (performance.now() > deadline) throw new Error("Result-sheet fixture timed out.");
            await new Promise(resolve => setTimeout(resolve, 25));
        }
    }
    function choose(option) {
        subjects.value = option.value;
        subjects.dispatchEvent(new Event("change"));
    }
    const visibleLimit = () => document.querySelector("#resultsTableBody input")?.max;
    try {
        window.authenticatedFetch = async (...args) => {
            const response = await client(...args);
            if (!firstArrived && String(args[0]).includes("/result-sheet?")) {
                // Buffer the real response so no body download remains after release.
                const buffered = new Response(await response.text(), {status: response.status});
                firstArrived = true;
                await gate;
                return buffered;
            }
            return response;
        };
        choose(choices[0]);
        await waitFor(() => firstArrived);
        choose(choices[1]);
        await waitFor(() => visibleLimit() === maxima[1]);
        release();
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        return {expected: maxima[1], actual: visibleLimit()};
    } finally {
        release();
        window.authenticatedFetch = client;
    }
}

try {
    const reply = once(socket, "message", {signal: AbortSignal.timeout(25000)});
    socket.send(JSON.stringify({id: 1, method: "Runtime.evaluate", params: {
        expression: `(${verifyInBrowser.toString()})()`, awaitPromise: true, returnByValue: true
    }}));
    const [event] = await reply;
    const message = JSON.parse(event.data);
    assert(!message.result?.exceptionDetails, message.result?.exceptionDetails?.exception?.description);
    const result = message.result.result.value;
    assert.equal(result.actual, result.expected);
    console.log(`PASS — selected subject retained its maximum of ${result.actual}.`);
} finally {
    socket.close();
}
