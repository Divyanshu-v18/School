
/* ==========================================================================
   SHARED SIDEBAR COMPONENT
   ========================================================================== */

(function () {
    "use strict";

    const ICON_SVGS = {
        dashboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
        registration: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>',
        students: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg>',
        teachers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
        staff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
        classes: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
        subjects: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
        attendance: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
        fees: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>',
        salary: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>',
        exams: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
        assignments: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>',
        timetable: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
        library: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>',
        transport: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="1" y="3" width="15" height="13" rx="2"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/></svg>',
        calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
        settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
        help: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
    };

    const NAV_LINKS = [
        { href: "dashboard.html", icon: "dashboard", label: "Dashboard" },
        { href: "registration.html", icon: "registration", label: "Registration" },
        { href: "student.html", icon: "students", label: "Students" },
        { href: "teacher.html", icon: "teachers", label: "Teachers" },
        { href: "non_teaching_staff.html", icon: "staff", label: "Non-Teaching Staff" },
        { href: "class.html", icon: "classes", label: "Classes" },
        { href: "subject.html", icon: "subjects", label: "Subjects" },
        { href: "attendance.html", icon: "attendance", label: "Attendance" },
        { href: "fees.html", icon: "fees", label: "Fees" },
        { href: "salary.html", icon: "salary", label: "Salary" },
        { href: "exam.html", icon: "exams", label: "Exams" },
        { href: "assignment.html", icon: "assignments", label: "Assignments" },
        { href: "timetable.html", icon: "timetable", label: "Timetable" },
        { href: "library.html", icon: "library", label: "Library" },
        { href: "transport.html", icon: "transport", label: "Transport" },
        { href: "calendar.html", icon: "calendar", label: "Calendar & Notices" },
        { href: "settings.html", icon: "settings", label: "Settings" },
        { href: "help.html", icon: "help", label: "Help" }
    ];

    const PAGE_ROLES = {
        "dashboard.html": ["admin"],
        "registration.html": ["admin", "staff"],
        "student.html": ["admin", "teacher", "staff"],
        "teacher.html": ["admin", "teacher", "staff"],
        "non_teaching_staff.html": ["admin", "teacher", "staff"],
        "subject.html": ["admin", "teacher", "staff"],
        "attendance.html": ["admin", "teacher"],
        "fees.html": ["admin", "staff"],
        "salary.html": ["admin", "staff"],
        "exam.html": ["admin", "teacher"],
        "assignment.html": ["admin", "teacher"],
        "timetable.html": ["admin", "teacher", "staff"],
        "transport.html": ["admin", "staff"],
        "calendar.html": ["admin", "teacher", "staff"],
        "settings.html": ["admin"]
    };

    const SUB_PAGE_MAP = {
        "add_student.html": "student.html",
        "edit_student.html": "student.html",
        "student_details.html": "student.html",
        "add_teacher.html": "teacher.html",
        "edit_teacher.html": "teacher.html",
        "teacher_details.html": "teacher.html",
        "non_teaching_staff_details.html": "non_teaching_staff.html",
        "class_details.html": "class.html",
        "section_details.html": "class.html",
        "fee_class_students.html": "fees.html"
    };

    function getActivePage() {
        const filename = window.location.pathname
            .split("/")
            .pop()
            .toLowerCase();

        return SUB_PAGE_MAP[filename] || filename;
    }

    function getSessionDisplay() {
        const fallback = {
            name: "Admin",
            role: "Administrator",
            avatar: "AS"
        };

        try {
            const rawSession = sessionStorage.getItem(
                "abc_school_session"
            );

            if (!rawSession) return fallback;

            const sessionData = JSON.parse(rawSession);
            const user = sessionData?.user;

            if (!user || typeof user !== "object") {
                return fallback;
            }

            const name =
                typeof user.name === "string" && user.name.trim()
                    ? user.name.trim()
                    : typeof user.username === "string" &&
                      user.username.trim()
                        ? user.username.trim()
                        : "Admin";

            const role =
                typeof user.role === "string" && user.role.trim()
                    ? user.role.trim().charAt(0).toUpperCase() +
                      user.role.trim().slice(1)
                    : "Administrator";

            const initials = name
                .split(/\s+/)
                .filter(Boolean)
                .map(part => part.charAt(0))
                .join("")
                .slice(0, 2)
                .toUpperCase();

            const avatar =
                typeof user.avatar === "string" &&
                user.avatar.trim() &&
                user.avatar.length <= 10
                    ? user.avatar.trim()
                    : initials || "AS";

            return { name, role, avatar };

        } catch {
            return fallback;
        }
    }

    function createElement(tag, className, text) {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined) {
            element.textContent = String(text);
        }

        return element;
    }

    function buildSidebar() {
        const activePage = getActivePage();
        const session = getSessionDisplay();

        const aside = createElement("aside", "sidebar");

        // Brand
        const brand = createElement("div", "admin-brand");

        brand.appendChild(
            createElement("div", "brand-icon", "A")
        );

        const brandInfo = createElement("div", "brand-info");

        brandInfo.appendChild(
            createElement("h2", "", "Admin")
        );

        brand.appendChild(brandInfo);
        aside.appendChild(brand);

        // Navigation
        const navigation = createElement("nav", "navigation");

        const currentRole = session.role.toLowerCase();

        NAV_LINKS.forEach(link => {
            if (!(PAGE_ROLES[link.href] || ["admin"]).includes(currentRole)) return;

            // Preserve role-based navigation permissions.
            if (
                !(PAGE_ROLES[link.href] || ["admin"])
                    .includes(currentRole)
            ) {
                return;
            }

            const anchor = document.createElement("a");

            anchor.href = link.href;

            anchor.className =
                "nav-item" +
                (link.href === activePage ? " active" : "");

            if (link.href === activePage) {
                anchor.setAttribute("aria-current", "page");
            }

            const iconSpan = createElement("span", "nav-icon");
            iconSpan.setAttribute("aria-hidden", "true");
            iconSpan.innerHTML = ICON_SVGS[link.icon] || "";
            anchor.appendChild(iconSpan);

            anchor.appendChild(
                createElement("span", "", link.label)
            );

            navigation.appendChild(anchor);
        });

        aside.appendChild(navigation);

        // Profile and logout section
        const bottom = createElement("div", "sidebar-bottom");

        const profile = createElement("div", "sidebar-profile");

        profile.appendChild(
            createElement("div", "profile-avatar", session.avatar)
        );

        const profileInfo = createElement("div", "profile-info");

        profileInfo.appendChild(
            createElement("strong", "", session.name)
        );

        profileInfo.appendChild(
            createElement("span", "", session.role)
        );

        profile.appendChild(profileInfo);

        const logoutButton = createElement(
            "button",
            "logout-btn",
            "↪"
        );

        logoutButton.type = "button";
        logoutButton.id = "logoutBtn";
        logoutButton.title = "Logout from portal";

        logoutButton.setAttribute(
            "aria-label",
            "Logout"
        );

        profile.appendChild(logoutButton);

        bottom.appendChild(profile);
        aside.appendChild(bottom);

        return aside;
    }

    // Insert sidebar immediately without making API requests.
    function injectSidebar() {
        const layout = document.querySelector(".page-layout");

        if (!layout || layout.querySelector("aside.sidebar")) {
            return;
        }

        const sidebar = buildSidebar();

        layout.prepend(sidebar);
    }

    function initComponents() {
        injectSidebar();
    }

    // Initialize sidebar and components.
    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            initComponents,
            { once: true }
        );
    } else {
        initComponents();
    }

})();
