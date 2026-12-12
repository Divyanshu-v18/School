/* Each document keeps the revision under which its records and forms were opened. */
(() => {
    "use strict";
    const api = window.authenticatedFetch;
    const endpoint = "/settings/academic-session";
    const revisionHeader = "X-Academic-Session-Revision";
    const changed = "The academic session changed. Reload and review the records before submitting again.";
    let pinned, pending, invalid = false;
    const page = location.pathname.split("/").pop().replace(/\.html$/, "");
    const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("academic-session-changed") : null;

    function notice(message) {
        let box = document.getElementById("academicSessionNotice");
        if (!box) {
            box = document.createElement("section");
            box.id = "academicSessionNotice";
            box.setAttribute("role", "alert");
            (document.querySelector("main") || document.body).prepend(box);
        }
        const retry = document.createElement("button");
        retry.type = "button";
        retry.textContent = "Reload and review";
        retry.onclick = () => location.reload();
        box.replaceChildren(document.createTextNode(message + " "), retry);
        if (window.getAdminSession()?.user?.role === "admin" && page !== "settings") {
            const link = document.createElement("a");
            link.href = "settings.html";
            link.textContent = " Open Settings";
            box.append(link);
        }
    }

    async function fetchSession() {
        const response = await api(endpoint, {cache:"no-store"});
        const data = await response.json();
        if (response.status === 409 && data.detail?.code === "academic_session_unconfigured") {
            const error = new Error("An administrator must configure the academic session in Settings.");
            error.name = "AcademicSessionUnconfigured";
            throw error;
        }
        if (!response.ok || !/^\d{4}-\d{4}$/.test(data.academic_year) ||
            Number(data.academic_year.slice(5)) !== Number(data.academic_year.slice(0,4)) + 1 ||
            typeof data.session_revision !== "string" || !data.session_revision)
            throw new Error("Could not verify the academic session. Check the connection and reload.");
        return Object.freeze(data);
    }

    function invalidate() {
        invalid = true;
        notice(changed);
        document.querySelectorAll("dialog[open]").forEach(dialog => dialog.close());
        if (page === "exam") document.querySelectorAll(".modal-overlay").forEach(modal => modal.style.display = "none");
        if (page === "dashboard") location.reload();
    }
    async function check() {
        if (invalid) throw new Error(changed);
        if (!pending) pending = fetchSession().finally(() => { pending = null; });
        try {
            const fresh = await pending;
            if (pinned && (fresh.academic_year !== pinned.academic_year || fresh.session_revision !== pinned.session_revision)) invalidate();
            if (invalid) throw new Error(changed);
            pinned = fresh;
            return pinned;
        } catch (error) {
            notice(error.message);
            throw error;
        }
    }
    const label = year => year.slice(0,5) + year.slice(-2);
    window.schoolSession = {check, fetchSession, label, notice, get current() { return pinned; },
        announce() { channel?.postMessage("changed"); }};
    function activate() {
        if (pinned && !invalid && !document.hidden) check().catch(() => {});
    }
    window.addEventListener("focus", activate);
    window.addEventListener("pageshow", activate);
    document.addEventListener("visibilitychange", activate);
    if (channel) channel.onmessage = activate;

    window.authenticatedFetch = async (url, options = {}) => {
        const path = new URL(url, location.href).pathname;
        const scoped = /^\/(?:fees\/|salary\/(?:overview|payment-records|payroll|disburse|staff\/[^/]+$)|teachers\/[^/]+\/salary$|exams(?:\/|$)|exam-class-subjects\/|students\/[^/]+\/marks$|admin\/dashboard-stats$)/.test(path);
        if (!scoped || window.getAdminSession()?.user?.role === "teacher" ||
            /\/reverse$|\/audit-logs$|\/reconcile$/.test(path)) return api(url, options);
        const session = await check();
        const headers = new Headers(options.headers);
        if ((options.method || "GET").toUpperCase() !== "GET") headers.set(revisionHeader, session.session_revision);
        const response = await api(url, {...options, headers});
        if (response.status === 409 && (await response.clone().json()).detail?.code === "academic_session_conflict") {
            invalidate();
            throw new Error(changed);
        }
        if (response.ok && (!options.method || options.method.toUpperCase() === "GET")) await check();
        return response;
    };
})();
