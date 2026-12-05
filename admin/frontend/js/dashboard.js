
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    /* ========================================
       AUTHENTICATED API REQUESTS
    ======================================== */

    function getAdminSession() {
        try {
            const session = JSON.parse(
                sessionStorage.getItem("abc_school_session") || "null"
            );

            if (
                !session ||
                !session.authenticated ||
                !session.user ||
                session.user.role !== "admin"
            ) {
                return null;
            }

            return session;
        } catch (error) {
            console.error("Unable to read Admin session:", error);
            return null;
        }
    }

    async function authenticatedFetch(url, options = {}) {
        if (typeof window.authenticatedFetch === "function") {
            return window.authenticatedFetch(url, options);
        }

        const headers = new Headers(options.headers || {});

        const response = await fetch(url, {
            ...options,
            headers,
            credentials: "include"
        });

        if (response.status === 401) {
            sessionStorage.removeItem("abc_school_session");
            window.location.href = "login.html";
            throw new Error("Admin session expired or invalid.");
        }

        return response;
    }

    function getApiBase() {
        return window.API_BASE_URL || "http://127.0.0.1:8000";
    }

    /* ========================================
       SAFE DISPLAY HELPERS
    ======================================== */

    function escapeHtml(value) {
        if (value === null || value === undefined) return "";

        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Only allow known CSS class suffixes from API data.
    function safeCategory(value) {
        const allowed = [
            "general",
            "academic",
            "event",
            "holiday",
            "meeting",
            "urgent"
        ];

        const normalized = String(value || "general").toLowerCase();

        return allowed.includes(normalized) ? normalized : "general";
    }

    function safeEventType(value) {
        const allowed = [
            "general",
            "academic",
            "event",
            "holiday",
            "meeting",
            "urgent",
            "exam"
        ];

        const normalized = String(value || "event").toLowerCase();

        return allowed.includes(normalized) ? normalized : "event";
    }

    function setMessage(element, message) {
        if (!element) return;

        const paragraph = document.createElement("p");
        paragraph.className = "muted-loading";
        paragraph.textContent = message;

        element.replaceChildren(paragraph);
    }

    const retryButton = document.getElementById("retryDashboardBtn");
    const loadError = document.getElementById("dashboardLoadError");
    let statsLoading = false, examsLoading = false;
    let statsFailed = false, examsFailed = false;

    function updateRetryState() {
        const problems = [];
        if (statsFailed) problems.push("Dashboard statistics could not be loaded.");
        if (examsFailed) problems.push("Upcoming exams could not be loaded.");
        loadError.textContent = problems.join(" ");
        loadError.hidden = problems.length === 0;
        retryButton.hidden = problems.length === 0 || !getAdminSession();
        retryButton.disabled = statsLoading || examsLoading;
        retryButton.textContent = retryButton.disabled ? "Loading…" : "Retry loading";
    }

    /* ========================================
       LOAD DASHBOARD DATA
    ======================================== */

    async function loadDashboardStats() {
        if (statsLoading) return;
        statsLoading = true;
        updateRetryState();
        try {
            const response = await authenticatedFetch(
                `${getApiBase()}/admin/dashboard-stats`, { signal: AbortSignal.timeout(15000) }
            );

            if (!response.ok) {
                throw new Error(
                    `Dashboard request failed: HTTP ${response.status}`
                );
            }

            const data = await response.json();

            // Top statistics
            const elStudents = document.getElementById("statStudents");
            const elTeachers = document.getElementById("statTeachers");
            const elClasses = document.getElementById("statClasses");
            const elFees = document.getElementById("statFees");

            if (elStudents) {
                elStudents.textContent = data.total_students ?? 0;
            }

            if (elTeachers) {
                elTeachers.textContent = data.total_teachers ?? 0;
            }

            if (elClasses) {
                elClasses.textContent = data.total_classes ?? 0;
            }

            if (elFees) {
                const totalFees = Number(data.total_fees_collected ?? 0);

                elFees.textContent = Number.isFinite(totalFees)
                    ? "₹" + totalFees.toLocaleString("en-IN")
                    : "₹0";
            }

            if (data.fee_summary) document.getElementById("dashboardFeeYear").textContent = data.fee_academic_year + " · Outstanding ₹" + Number(data.fee_summary.outstanding).toLocaleString("en-IN") + " · Advance ₹" + Number(data.fee_summary.advance_balance).toLocaleString("en-IN");

            // Today's attendance
            const attendance = data.attendance_today || {
                Present: 0,
                Absent: 0,
                Late: 0
            };

            const elPresent = document.getElementById("attPresent");
            const elAbsent = document.getElementById("attAbsent");
            const elLate = document.getElementById("attLate");

            if (elPresent) {
                elPresent.textContent = attendance.Present ?? 0;
            }

            if (elAbsent) {
                elAbsent.textContent = attendance.Absent ?? 0;
            }

            if (elLate) {
                elLate.textContent = attendance.Late ?? 0;
            }

            // Recent notices (from unified calendar_events)
            const noticesList = document.getElementById("noticesList");

            if (noticesList) {
                const notices = Array.isArray(data.recent_notices)
                    ? data.recent_notices.slice(0, 4)
                    : [];

                if (notices.length === 0) {
                    setMessage(noticesList, "No active notices.");
                } else {
                    noticesList.innerHTML = notices.map(notice => {
                        const category = safeCategory(notice.category || notice.event_type);
                        const content = String(notice.description ?? notice.content ?? "");
                        const shortContent = content.substring(0, 75);
                        const label = notice.category || notice.event_type || "General";

                        return `
                            <div class="widget-item ${category}">
                                <div class="item-left">
                                    <span class="item-title">${escapeHtml(notice.title)}</span>
                                    <span class="item-meta">${escapeHtml(shortContent)}${content.length > 75 ? "..." : ""}</span>
                                </div>
                                <span class="item-badge badge-${category}">${escapeHtml(label)}</span>
                            </div>
                        `;
                    }).join("");
                }
            }

            // Upcoming calendar events
            const eventsList = document.getElementById("eventsList");

            if (eventsList) {
                const events = Array.isArray(data.upcoming_events)
                    ? data.upcoming_events.slice(0, 4)
                    : [];

                if (events.length === 0) {
                    setMessage(eventsList, "No upcoming calendar events.");
                } else {
                    eventsList.innerHTML = events.map(event => {
                        const rawCat = event.category || event.event_type || "event";
                        const eventType = safeEventType(rawCat);
                        const startDate = event.start_date || event.event_date || "";

                        const endDate =
                            event.end_date &&
                            event.end_date !== startDate
                                ? ` to ${escapeHtml(event.end_date)}`
                                : "";

                        return `
                            <div class="widget-item ${eventType}">
                                <div class="item-left">
                                    <span class="item-title">${escapeHtml(event.title)}</span>
                                    <span class="item-meta">📅 ${escapeHtml(startDate)}${endDate}</span>
                                </div>
                                <span class="item-badge badge-${eventType}">${escapeHtml(rawCat)}</span>
                            </div>
                        `;
                    }).join("");
                }
            }

            statsFailed = false;
        } catch (error) {
            console.error("Error loading dashboard stats:", error);
            statsFailed = true;
            for (const id of ["statStudents", "statTeachers", "statClasses", "statFees", "attPresent", "attAbsent", "attLate"]) {
                const element = document.getElementById(id);
                if (element) element.textContent = "—";
            }
            const feeYear = document.getElementById("dashboardFeeYear");
            if (feeYear) feeYear.textContent = "Unavailable";
            setMessage(document.getElementById("noticesList"), "Notices are unavailable.");
            setMessage(document.getElementById("eventsList"), "Calendar events are unavailable.");
        } finally {
            statsLoading = false;
            updateRetryState();
        }
    }

    /* ========================================
       LOAD UPCOMING EXAMS
    ======================================== */

    async function loadUpcomingExams() {
        const examsList = document.getElementById("upcomingExamsList");

        if (!examsList || examsLoading) return;
        examsLoading = true;
        updateRetryState();

        try {
            const response = await authenticatedFetch(
                `${getApiBase()}/exams`, { signal: AbortSignal.timeout(15000) }
            );

            if (!response.ok) {
                throw new Error(
                    `Failed to load exams: HTTP ${response.status}`
                );
            }

            const exams = await response.json();

            if (!Array.isArray(exams) || exams.length === 0) {
                setMessage(examsList, "No scheduled exams found.");
                examsFailed = false;
                return;
            }

            examsList.innerHTML = exams.slice(0, 4).map(exam => `
                <div class="widget-item academic">
                    <div class="item-left">
                        <span class="item-title">${escapeHtml(exam.name || exam.exam_name)}</span>
                        <span class="item-meta">${escapeHtml(exam.term || "Exam")} | Classes: ${escapeHtml(exam.classes_count ?? 0)} | Max Marks: ${escapeHtml(exam.default_max_marks ?? exam.max_marks ?? 100)}</span>
                    </div>
                    <span class="item-badge badge-exam">${escapeHtml(exam.start_date || exam.exam_date || "TBD")}</span>
                </div>
            `).join("");
            examsFailed = false;

        } catch (error) {
            console.error("Error loading upcoming exams:", error);
            examsFailed = true;

            if (getAdminSession()) {
                setMessage(examsList, "Could not load exams list.");
            }
        } finally {
            examsLoading = false;
            updateRetryState();
        }
    }

    /* ========================================
       INITIAL DASHBOARD LOAD
    ======================================== */

    retryButton.addEventListener("click", () => {
        if (statsLoading || examsLoading) return;
        if (statsFailed) loadDashboardStats();
        if (examsFailed) loadUpcomingExams();
    });
    loadDashboardStats();
    loadUpcomingExams();

});
