/* ==========================================================================
   COMMON LAYOUT & UTILITY SCRIPTS
   Provides shared configuration, navbar/sidebar interactions, and modals.
   ========================================================================== */

// Global API Base URL (defaults to local FastAPI server).
// Configure this for your deployed backend when hosting the application.
// api.js resolves local development hosts and requires an explicit production
// API_BASE_URL. Do not replace an invalid/missing configuration with a fallback.
if (typeof window.API_BASE_URL === "undefined") {
    window.API_BASE_URL = null;
}


/* ===================================

=====
   COMMON NAVBAR NOTIFICATIONS
======================================== */

const notificationBtn = document.getElementById("notificationBtn");

window.updateUrgentBellBadge = function (urgentItems) {
    if (!notificationBtn) return;
    const count = Array.isArray(urgentItems) ? urgentItems.length : Number(urgentItems || 0);
    let badge = notificationBtn.querySelector(".urgent-bell-badge");
    const dot = notificationBtn.querySelector(".notification-dot");

    if (count > 0) {
        if (dot) dot.style.display = "none";
        if (!badge) {
            badge = document.createElement("span");
            badge.className = "urgent-bell-badge";
            badge.style.cssText =
                "position:absolute;top:-4px;right:-4px;min-width:17px;height:17px;" +
                "padding:0 4px;border-radius:999px;background:#dc2626;color:#fff;" +
                "font-size:10px;font-weight:700;line-height:17px;text-align:center;" +
                "box-shadow:0 0 0 2px #fff;";
            notificationBtn.style.position = "relative";
            notificationBtn.appendChild(badge);
        }
        badge.textContent = count > 99 ? "99+" : String(count);
        notificationBtn.title = `${count} urgent notice${count === 1 ? "" : "s"}`;
    } else {
        if (badge) badge.remove();
        if (dot) dot.style.display = "none";
        notificationBtn.title = "Notifications";
    }
};

if (notificationBtn) {
    let urgentSummaryItems = [];

    // Calendar page owns the canonical events request. It can provide the
    // already-loaded events here so the shared notification UI stays in sync
    // without issuing a second request.
    window.updateUrgentNotifications = function (events) {
        urgentSummaryItems = Array.isArray(events)
            ? events.filter(
                (event) => event.is_urgent || String(event.category || "").toLowerCase() === "urgent"
            )
            : [];
        window.updateUrgentBellBadge(urgentSummaryItems);
    };

    notificationBtn.addEventListener("click", () => {
        if (urgentSummaryItems.length > 0) {
            const lines = urgentSummaryItems
                .slice(0, 5)
                .map((item) => `• ${item.title} (${item.start_date || ""})`);
            alert(`Urgent Notices (${urgentSummaryItems.length}):\n\n${lines.join("\n")}`);
        } else {
            alert("No urgent notifications.");
        }
    });

    // Populate urgent badge on authenticated pages
    const pathname = window.location.pathname.toLowerCase();
    const isLogin =
        pathname.endsWith("login.html") ||
        pathname.endsWith("/login") ||
        pathname === "/" ||
        pathname.endsWith("/html/");

    const isCalendarPage =
        pathname.endsWith("calendar.html") || pathname.endsWith("/calendar");

    if (!isLogin && !isCalendarPage && typeof window.authenticatedFetch === "function") {
        const apiBase = (window.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
        window.authenticatedFetch(`${apiBase}/calendar/events`)
            .then((res) => (res.ok ? res.json() : []))
            .then((events) => {
                if (!Array.isArray(events)) return;
                window.updateUrgentNotifications(events);
            })
            .catch(() => {});
    }
}


/* ========================================
   AUTHENTICATION & SESSION SECURITY GUARD
======================================== */

(async function checkAuthGuard() {
    const pathname = window.location.pathname.toLowerCase();

    const isLoginPage =
        pathname.endsWith("login.html") ||
        pathname.endsWith("/login") ||
        pathname === "/" ||
        pathname.endsWith("/html/");

    // Login page must remain accessible without an existing session.
    if (isLoginPage) return;

    const VERIFY_TTL_MS = 5 * 60 * 1000; // re-verify with the server every 5 minutes

    // Live URLs have no ".html" (e.g. /html/dashboard), so add it before the lookup.
    let file = pathname.split("/").pop();
    if (file && !file.endsWith(".html")) file += ".html";

    const pageRoles = {
        "dashboard.html": ["admin"], "settings.html": ["admin"],
        "add_student.html": ["admin"], "edit_student.html": ["admin"],
        "add_teacher.html": ["admin"], "edit_teacher.html": ["admin"],
        "fees.html": ["admin", "staff"], "fee_class_students.html": ["admin", "staff"], "salary.html": ["admin", "staff"], "transport.html": ["admin", "staff"],
        "attendance.html": ["admin", "teacher"], "student.html": ["admin", "teacher", "staff"],
        "teacher.html": ["admin", "teacher", "staff"], "non_teaching_staff.html": ["admin", "teacher", "staff"], "non_teaching_staff_details.html": ["admin", "teacher", "staff"], "non_teaching_staff_form.html": ["admin", "staff"], "registration.html": ["admin", "staff"], "subject.html": ["admin", "teacher", "staff"],
        "timetable.html": ["admin", "teacher", "staff"], "calendar.html": ["admin", "teacher", "staff"],
        "exam.html": ["admin", "teacher"],
        "help.html": ["admin", "teacher", "staff"], "class.html": ["admin"],
        "class_details.html": ["admin"], "section_details.html": ["admin"],
        "student_details.html": ["admin"], "teacher_details.html": ["admin"],
        "assignment.html": ["admin", "teacher"], "library.html": ["admin"]
    };
    const allowedRoles = pageRoles[file] || ["admin"];

    // Fast path: verified recently, so skip the network call.
    try {
        const cached = JSON.parse(sessionStorage.getItem("abc_school_session") || "null");
        const fresh = cached?.verifiedAt && Date.now() - cached.verifiedAt < VERIFY_TTL_MS;

        if (fresh && cached.user && allowedRoles.includes(cached.user.role)) {
            return; // the server still checks every API call
        }
    } catch {}

    // Slow path: ask the server.
    try {
        if (typeof window.authenticatedFetch !== "function") {
            throw new Error("Authenticated API client is unavailable.");
        }

        const response = await window.authenticatedFetch("/api/auth/verify");
        if (!response.ok) {
            throw new Error("Session verification failed.");
        }

        const payload = await response.json();
        const user = payload?.user;
        const role = user?.role;

        if (
            payload?.valid !== true ||
            !user ||
            !["admin", "teacher", "staff"].includes(role) ||
            !allowedRoles.includes(role)
        ) {
            sessionStorage.removeItem("abc_school_session");
            window.location.replace("login.html");
            return;
        }

        sessionStorage.setItem(
            "abc_school_session",
            JSON.stringify({
                authenticated: true,
                user,
                loginTime: new Date().toISOString(),
                verifiedAt: Date.now()
            })
        );
    } catch (error) {
        if (error?.name === "AbortError") return;
        if (error?.status === 401) return;

        console.error("Authentication verification could not complete:", error);
    }
})();

/* ========================================
   GLOBAL LOGOUT FUNCTION
======================================== */

window.performAppLogout = async function () {
    try {
        if (window.api && typeof window.api.logout === "function") {
            await window.api.logout();
        }
    } catch (error) {
        // Local logout still proceeds if the backend is unreachable.
    }

    // Always clear the browser-side session.
    sessionStorage.removeItem("abc_school_session");

    // Return to the login page.
    window.location.replace("login.html");
};


/* ========================================
   LOGOUT CONFIRMATION MODAL
======================================== */

window.confirmAndLogout = function () {
    // Avoid creating duplicate confirmation dialogs.
    if (document.querySelector(".logout-modal-overlay")) return;

    const overlay = document.createElement("div");
    overlay.className = "logout-modal-overlay";

    // This markup is static; no user-controlled values are interpolated.
    overlay.innerHTML = `
        <div class="logout-modal-card"
             role="dialog"
             aria-modal="true"
             aria-labelledby="logoutModalTitle">

            <div class="logout-modal-icon" aria-hidden="true">↪</div>

            <h3 id="logoutModalTitle">Confirm Sign Out</h3>

            <p>
                Are you sure you want to log out from ABC Public School
                portal? You will need to re-authenticate to access
                administrative features.
            </p>

            <div class="logout-modal-actions">
                <button type="button"
                        class="logout-modal-btn logout-btn-cancel"
                        id="cancelLogoutModalBtn">
                    Stay Logged In
                </button>

                <button type="button"
                        class="logout-modal-btn logout-btn-confirm"
                        id="confirmLogoutModalBtn">
                    Log Out
                </button>
            </div>
        </div>
    `;

    document.body.appendChild(overlay);

    const cancelBtn = overlay.querySelector("#cancelLogoutModalBtn");
    const confirmBtn = overlay.querySelector("#confirmLogoutModalBtn");

    const cleanup = () => {
        overlay.remove();
        document.removeEventListener("keydown", onKey);
    };

    const onKey = (event) => {
        if (event.key === "Escape") {
            cleanup();
        }
    };

    document.addEventListener("keydown", onKey);

    cancelBtn.addEventListener("click", cleanup);

    overlay.addEventListener("click", (event) => {
        if (event.target === overlay) {
            cleanup();
        }
    });

    confirmBtn.addEventListener("click", async () => {
        confirmBtn.disabled = true;
        cancelBtn.disabled = true;
        confirmBtn.textContent = "Logging out...";

        await window.performAppLogout();
    });

    cancelBtn.focus();
};


/* ========================================
   GLOBAL DELEGATED LOGOUT EVENT LISTENER
======================================== */

document.addEventListener("click", (event) => {
    const target = event.target;

    if (!(target instanceof Element)) return;

    const logoutTarget = target.closest(
        "#logoutBtn, .logout-btn, .top-logout-btn"
    );

    if (logoutTarget) {
        event.preventDefault();
        event.stopPropagation();
        window.confirmAndLogout();
    }
});


/* ========================================
   SYNC USER PROFILE IN NAVBAR / TOPBAR
======================================== */

function syncTopbarUserProfile() {
    try {
        const raw = sessionStorage.getItem("abc_school_session");

        if (!raw) return;

        const session = JSON.parse(raw);

        if (!session || !session.user) return;

        const userName =
            session.user.name ||
            session.user.username ||
            "Admin";

        const userRole = session.user.role
            ? session.user.role.charAt(0).toUpperCase() +
              session.user.role.slice(1)
            : "Administrator";

        const initials = userName
            .trim()
            .split(/\s+/)
            .filter(Boolean)
            .map((part) => part[0])
            .join("")
            .substring(0, 2)
            .toUpperCase();

        const userAvatar = session.user.avatar || initials || "AS";

        document.querySelectorAll(".top-profile").forEach((profile) => {
            const avatarEl = profile.querySelector(".profile-avatar");
            const nameEl = profile.querySelector(
                ".top-profile-info strong"
            );
            const roleEl = profile.querySelector(
                ".top-profile-info span"
            );

            // textContent safely displays dynamic profile information.
            if (avatarEl) avatarEl.textContent = userAvatar;
            if (nameEl) nameEl.textContent = userName;
            if (roleEl) roleEl.textContent = userRole;

            const parent = profile.parentElement;

            if (
                parent &&
                !parent.querySelector(".top-logout-btn")
            ) {
                const topLogout = document.createElement("button");

                topLogout.type = "button";
                topLogout.className = "top-logout-btn";
                topLogout.title = "Logout from portal";

                const icon = document.createElement("span");
                icon.className = "top-logout-icon";
                icon.textContent = "↪";

                const label = document.createElement("span");
                label.textContent = "Logout";

                topLogout.append(icon, label);
                parent.appendChild(topLogout);
            }
        });
    } catch (error) {
        // Do not break page initialization if profile data is unavailable.
    }
}

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        syncTopbarUserProfile
    );
} else {
    syncTopbarUserProfile();
}


/* ========================================
   REUSABLE DELETE COUNTDOWN MODAL
======================================== */

/**
 * Displays a standardized delete confirmation modal.
 *
 * Supported options:
 * - title
 * - initialMessage
 * - confirmMessage
 * - countdownSeconds
 * - onConfirm
 */
window.showDeleteConfirmationModal = function ({
    title = "Confirm Deletion",
    initialMessage = "Please wait before confirmation.",
    confirmMessage =
        "Are you sure you want to permanently delete this record?",
    countdownSeconds = 5,
    onConfirm
} = {}) {
    // Validate the callback before creating a modal.
    if (typeof onConfirm !== "function") {
        console.error(
            "Delete confirmation requires a valid onConfirm function."
        );
        return;
    }

    // Prevent duplicate delete dialogs.
    if (document.querySelector(".delete-modal-overlay")) return;

    // Restrict countdown to a safe, reasonable integer.
    const secondsToWait = Number.isFinite(Number(countdownSeconds))
        ? Math.min(Math.max(Math.floor(Number(countdownSeconds)), 0), 60)
        : 5;

    const modal = document.createElement("div");
    modal.className = "delete-modal-overlay";

    // Static markup only. Dynamic text is added using textContent below.
    modal.innerHTML = `
        <div class="delete-modal"
             role="dialog"
             aria-modal="true"
             aria-labelledby="deleteModalTitle">

            <h3 id="deleteModalTitle"></h3>

            <p id="deleteMessage"></p>

            <div class="delete-countdown" id="deleteCountdown"></div>

            <div class="delete-actions">
                <button type="button"
                        class="delete-cancel-btn"
                        id="deleteCancelBtn">
                    Cancel
                </button>

                <button type="button"
                        class="delete-confirm-btn"
                        id="deleteConfirmBtn"
                        disabled>
                    Confirm Delete
                </button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    const titleEl = modal.querySelector("#deleteModalTitle");
    const messageEl = modal.querySelector("#deleteMessage");
    const countdownEl = modal.querySelector("#deleteCountdown");
    const cancelBtn = modal.querySelector("#deleteCancelBtn");
    const confirmBtn = modal.querySelector("#deleteConfirmBtn");

    // Safely display supplied text; HTML is not interpreted.
    titleEl.textContent = String(title);
    messageEl.textContent = String(initialMessage);
    countdownEl.textContent = String(secondsToWait);

    let seconds = secondsToWait;
    let timer = null;
    let isFinished = false;

    const cleanup = () => {
        if (timer !== null) {
            clearInterval(timer);
            timer = null;
        }

        modal.remove();
    };

    const enableConfirmation = () => {
        if (countdownEl) countdownEl.textContent = "✓";

        if (messageEl) {
            messageEl.textContent = String(confirmMessage);
        }

        confirmBtn.disabled = false;
        confirmBtn.classList.add("active");
    };

    if (seconds <= 0) {
        enableConfirmation();
    } else {
        timer = setInterval(() => {
            seconds -= 1;

            if (countdownEl) {
                countdownEl.textContent = String(seconds);
            }

            if (seconds <= 0) {
                clearInterval(timer);
                timer = null;
                enableConfirmation();
            }
        }, 1000);
    }

    cancelBtn.addEventListener("click", cleanup);

    confirmBtn.addEventListener("click", async () => {
        if (confirmBtn.disabled || isFinished) return;

        isFinished = true;
        confirmBtn.disabled = true;
        cancelBtn.disabled = true;
        confirmBtn.textContent = "Deleting...";

        try {
            await onConfirm();
        } catch (error) {
            console.error("Delete operation failed:", error);
            alert(
                "The record could not be deleted. Please try again."
            );
        } finally {
            cleanup();
        }
    });

    // Allow Escape to cancel the pending confirmation.
    const onKey = (event) => {
        if (event.key === "Escape" && document.body.contains(modal)) {
            cleanup();
            document.removeEventListener("keydown", onKey);
        }
    };

    document.addEventListener("keydown", onKey);

    // Remove the keyboard listener when the modal is removed.
    const observer = new MutationObserver(() => {
        if (!document.body.contains(modal)) {
            document.removeEventListener("keydown", onKey);
            observer.disconnect();
        }
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
};


/* ==========================================================================
   CLASS & SECTION LISTS
   Managed from Settings > Classes & Sections. APPEND THIS BLOCK TO THE END of
   script.js so every page can fill its class and section dropdowns.
   ========================================================================== */

(function () {
    const CACHE_KEY = "abc_class_settings";
    const CACHE_TTL_MS = 60 * 1000; // one small request per minute at most

    function apiBase() {
        return (window.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
    }

    // Returns [{ name: "1", sections: ["A", "B"] }, ...] in display order.
    window.getClassSettings = async function (forceRefresh = false) {
        if (!forceRefresh) {
            try {
                const cached = JSON.parse(sessionStorage.getItem(CACHE_KEY) || "null");
                if (
                    cached &&
                    Array.isArray(cached.classes) &&
                    Date.now() - cached.savedAt < CACHE_TTL_MS
                ) {
                    return cached.classes;
                }
            } catch (_) {}
        }

        const response = await window.authenticatedFetch(`${apiBase()}/settings/classes`);
        if (!response.ok) {
            throw new Error(`Could not load classes (HTTP ${response.status}).`);
        }

        const classes = await response.json();
        try {
            sessionStorage.setItem(CACHE_KEY, JSON.stringify({ savedAt: Date.now(), classes }));
        } catch (_) {}
        return classes;
    };

    window.clearClassSettingsCache = function () {
        sessionStorage.removeItem(CACHE_KEY);
    };

    // items: [{ value, label }]
    function fill(select, placeholder, items, selected) {
        select.replaceChildren(new Option(placeholder, ""));
        items.forEach((item) => select.add(new Option(item.label, item.value)));

        // Keep a saved value that is missing from Settings instead of silently dropping it.
        if (selected && !items.some((item) => item.value === selected)) {
            select.add(new Option(selected, selected));
        }
        select.value = selected || "";
    }

    /**
     * Fills a class dropdown, and optionally a section dropdown that follows it.
     *   await populateClassSelect(classSelect, sectionSelect, {
     *       selectedClass: "5", selectedSection: "B",      // optional (edit pages)
     *       placeholder: "All Classes"                      // optional (filters)
     *   });
     */
    window.populateClassSelect = async function (classSelect, sectionSelect = null, options = {}) {
        if (!classSelect) return;

        const {
            placeholder = "Select Class",
            sectionPlaceholder = "Select Section",
            selectedClass = "",
            selectedSection = ""
        } = options;

        let classes = [];
        try {
            classes = await window.getClassSettings();
        } catch (error) {
            console.error("Class list unavailable:", error);
        }

        const sectionsFor = (list, className) =>
            list.find((c) => c.name === className)?.sections || [];

        fill(
            classSelect,
            placeholder,
            classes.map((c) => ({ value: c.name, label: c.display_name || c.name })),
            selectedClass ? String(selectedClass) : ""
        );

        if (!sectionSelect) return;

        fill(
            sectionSelect,
            sectionPlaceholder,
            sectionsFor(classes, classSelect.value).map((v) => ({ value: v, label: `Section ${v}` })),
            selectedSection ? String(selectedSection) : ""
        );

        if (!classSelect.dataset.sectionsLinked) {
            classSelect.dataset.sectionsLinked = "1";
            classSelect.addEventListener("change", () => {
                fill(
                    sectionSelect,
                    sectionPlaceholder,
                    sectionsFor(classes, classSelect.value).map((v) => ({ value: v, label: `Section ${v}` })),
                    ""
                );
            });
        }
    };
})();


/* Subtitle shown under a class name (Primary, Middle School ...). */
window.classCategoryLabel = function (cls) {
    const fixed = {
        KIDSCARE: "Kids Care",
        NUR: "Nursery Class",
        LKG: "Lower Kindergarten",
        UKG: "Upper Kindergarten"
    };
    if (fixed[cls.name]) return fixed[cls.name];

    const match = String(cls.name).match(/^\d+/);
    if (match) {
        const grade = Number(match[0]);
        if (grade <= 5) return "Primary";
        if (grade <= 8) return "Middle School";
        return "Secondary";
    }
    return cls.display_name || cls.name;
};


/* Display name for a class key (for example "5" -> "Class 5"), from the cached class list. */
window.getClassLabel = function (key) {
    const value = String(key || "").trim();
    try {
        const cached = JSON.parse(sessionStorage.getItem("abc_class_settings") || "null");
        const match = cached?.classes?.find((c) => String(c.name).toUpperCase() === value.toUpperCase());
        if (match) return match.display_name || match.name;
    } catch (_) {}
    return /^\d+$/.test(value) ? `Class ${value}` : value === "KIDSCARE" ? "Kids Care" : value || "Class";
};
