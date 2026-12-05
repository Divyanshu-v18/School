/* ==========================================================================
   SCHOOL CALENDAR & NOTICES
   Full-width Calendar view + Coming Up strip, and wide 2-column
   All Notices & Events board view with URL hash persistence (#calendar/#list).
   Requires api.js with authenticatedFetch().
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const $ = (id) => document.getElementById(id);

    const ALLOWED_CATEGORIES = [
        "general",
        "academic",
        "event",
        "holiday",
        "meeting",
        "urgent"
    ];

    const CATEGORY_LABELS = {
        general: "General",
        academic: "Academic",
        event: "Event",
        holiday: "Holiday",
        meeting: "Meeting",
        urgent: "Urgent"
    };

    const AUDIENCE_LABELS = {
        all: "All",
        students: "Students",
        teachers: "Teachers",
        staff: "Staff",
        parents: "Parents"
    };

    const MONTHS = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ];

    const PAGE_SIZE = 12;

    let allEvents = [];
    let currentDate = getISTNowDate();
    let activeView = getViewFromHash();
    let activeTab = "all";
    let selectedCategory = "";
    let sortBy = "event_date";
    let visibleLimit = PAGE_SIZE;
    let highlightedDate = null;
    let editingEventId = null;
    let pendingDeleteId = null;
    let activeDayModalDate = null;

    const calendarView = $("calendarView");
    const listView = $("listView");
    const viewSwitchBtns = document.querySelectorAll(".view-switch-btn");
    const comingUpCards = $("comingUpCards");
    const comingUpViewAll = $("comingUpViewAll");

    const monthYearTitle = $("currentMonthYear");
    const prevMonthBtn = $("prevMonthBtn");
    const nextMonthBtn = $("nextMonthBtn");
    const todayBtn = $("todayBtn");
    const daysGrid = $("daysGrid");

    const boardCardsContainer = $("boardCardsContainer");
    const loadMoreWrap = $("loadMoreWrap");
    const loadMoreBtn = $("loadMoreBtn");
    const countUpcoming = $("countUpcoming");
    const countAll = $("countAll");
    const countPast = $("countPast");
    const searchInput = $("noticeSearchInput");
    const sortSelect = $("sortSelect");
    const categoryChips = document.querySelectorAll(".cat-chip");
    const panelTabs = document.querySelectorAll(".panel-tab");

    const urgentBanner = $("urgentBanner");
    const urgentBannerText = $("urgentBannerText");
    const viewUrgentBtn = $("viewUrgentBtn");

    const openAddBtn = $("openAddEventBtn");
    const eventModal = $("eventModal");
    const eventModalTitle = $("eventModalTitle");
    const closeEventModalBtn = $("closeEventModalBtn");
    const cancelEventModalBtn = $("cancelEventModalBtn");
    const eventForm = $("eventForm");
    const eventFormError = $("eventFormError");

    const dayDetailModal = $("dayDetailModal");
    const dayDetailTitle = $("dayDetailTitle");
    const dayDetailList = $("dayDetailList");
    const closeDayDetailBtn = $("closeDayDetailBtn");
    const closeDayDetailFooterBtn = $("closeDayDetailFooterBtn");
    const addEventForDayBtn = $("addEventForDayBtn");

    const confirmDeleteModal = $("confirmDeleteModal");
    const confirmDeleteText = $("confirmDeleteText");
    const closeConfirmDeleteBtn = $("closeConfirmDeleteBtn");
    const cancelConfirmDeleteBtn = $("cancelConfirmDeleteBtn");
    const confirmDeleteBtn = $("confirmDeleteBtn");

    const isAdmin = getUserRole() === "admin";

    if (!isAdmin) {
        if (openAddBtn) openAddBtn.style.display = "none";
        if (addEventForDayBtn) addEventForDayBtn.style.display = "none";
    }

    function getUserRole() {
        try {
            const raw = sessionStorage.getItem("abc_school_session");
            if (!raw) return "";
            const parsed = JSON.parse(raw);
            return String(parsed?.user?.role || "").toLowerCase();
        } catch {
            return "";
        }
    }

    function getViewFromHash() {
        return window.location.hash.toLowerCase() === "#list" ? "list" : "calendar";
    }

    function setActiveView(view, updateHash = true) {
        activeView = view === "list" ? "list" : "calendar";
        if (updateHash) {
            const targetHash = `#${activeView}`;
            if (window.location.hash !== targetHash) {
                history.replaceState(null, "", targetHash);
            }
        }
        viewSwitchBtns.forEach((btn) => {
            const match = btn.dataset.view === activeView;
            btn.classList.toggle("active", match);
            btn.setAttribute("aria-selected", match ? "true" : "false");
        });
        if (calendarView) calendarView.style.display = activeView === "calendar" ? "block" : "none";
        if (listView) listView.style.display = activeView === "list" ? "block" : "none";
    }

    function apiBase() {
        return (window.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
    }

    function request(url, options) {
        if (typeof window.authenticatedFetch !== "function") {
            throw new Error("Authentication helper unavailable. Check api.js.");
        }
        return window.authenticatedFetch(url, options);
    }

    function getISTTodayString() {
        return new Intl.DateTimeFormat("en-CA", {
            timeZone: "Asia/Kolkata",
            year: "numeric",
            month: "2-digit",
            day: "2-digit"
        }).format(new Date());
    }

    function getISTNowDate() {
        const [y, m, d] = getISTTodayString().split("-").map(Number);
        return new Date(y, m - 1, d);
    }

    function formatDateYMD(dateObj) {
        const y = dateObj.getFullYear();
        const m = String(dateObj.getMonth() + 1).padStart(2, "0");
        const d = String(dateObj.getDate()).padStart(2, "0");
        return `${y}-${m}-${d}`;
    }

    function validId(id) {
        return /^\d+$/.test(String(id ?? "")) && Number(id) > 0;
    }

    function validDate(value) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value || ""))) return false;
        const [y, m, d] = value.split("-").map(Number);
        const dt = new Date(y, m - 1, d);
        return dt.getFullYear() === y && dt.getMonth() === m - 1 && dt.getDate() === d;
    }

    function normalizeCategory(item) {
        const raw = String(item?.category || item?.event_type || "event").toLowerCase();
        if (raw === "exam") return "academic";
        if (raw === "other") return "general";
        return ALLOWED_CATEGORIES.includes(raw) ? raw : "event";
    }

    function getStartDate(item) {
        const raw = item?.start_date || item?.event_date || "";
        return String(raw).split("T")[0];
    }

    function getEndDate(item) {
        const start = getStartDate(item);
        const rawEnd = item?.end_date ? String(item.end_date).split("T")[0] : "";
        return validDate(rawEnd) && rawEnd >= start ? rawEnd : start;
    }

    function getPublishedDate(item) {
        const raw = item?.published_at || item?.created_at || getStartDate(item);
        return raw ? String(raw).split("T")[0].split(" ")[0] : "";
    }

    function getPublishedTimestamp(item) {
        const raw = item?.published_at || item?.created_at || getStartDate(item);
        const parsed = Date.parse(String(raw || ""));
        return Number.isNaN(parsed) ? 0 : parsed;
    }

    function isShownOnCalendar(item) {
        return item?.show_on_calendar !== false && item?.show_on_calendar !== 0;
    }

    function eventIsOnDate(item, dateStr) {
        const start = getStartDate(item);
        if (!validDate(start)) return false;
        const end = getEndDate(item);
        return dateStr >= start && dateStr <= end;
    }

    function sortItems(list, mode, isPastTab = false) {
        return [...list].sort((a, b) => {
            const pinDiff = Number(Boolean(b.is_pinned)) - Number(Boolean(a.is_pinned));
            if (pinDiff !== 0) return pinDiff;

            const urgDiff = Number(Boolean(b.is_urgent)) - Number(Boolean(a.is_urgent));
            if (urgDiff !== 0) return urgDiff;

            if (mode === "newest") {
                return getPublishedTimestamp(b) - getPublishedTimestamp(a);
            }
            if (mode === "oldest") {
                return getPublishedTimestamp(a) - getPublishedTimestamp(b);
            }

            // Default: event_date
            const dateA = getStartDate(a);
            const dateB = getStartDate(b);
            if (dateA !== dateB) {
                return isPastTab ? dateB.localeCompare(dateA) : dateA.localeCompare(dateB);
            }
            return Number(b.event_id || 0) - Number(a.event_id || 0);
        });
    }

    async function loadEvents() {
        const loadingMsg = (el) => {
            if (!el) return;
            el.replaceChildren();
            const p = document.createElement("p");
            p.className = "muted-loading";
            p.textContent = "Loading events and notices...";
            el.appendChild(p);
        };
        loadingMsg(boardCardsContainer);
        loadingMsg(comingUpCards);

        try {
            const response = await request(`${apiBase()}/calendar/events`);
            if (!response.ok) {
                throw new Error(`Failed to load events (HTTP ${response.status}).`);
            }
            const data = await response.json();
            if (!Array.isArray(data)) {
                throw new Error("Unexpected server response.");
            }
            allEvents = data;
            renderUrgentBanner();
            renderCalendar();
            renderComingUpStrip();
            renderBoardView();
        } catch (error) {
            console.error("Calendar load error:", error);
            if (boardCardsContainer) {
                boardCardsContainer.replaceChildren();
                const box = document.createElement("div");
                box.className = "error-state-box";
                const msg = document.createElement("p");
                msg.textContent = `Unable to load calendar & notices: ${error.message}`;
                const retry = document.createElement("button");
                retry.type = "button";
                retry.className = "retry-btn";
                retry.textContent = "Retry";
                retry.addEventListener("click", loadEvents);
                box.append(msg, retry);
                boardCardsContainer.appendChild(box);
            }
            if (comingUpCards) {
                comingUpCards.replaceChildren();
                const p = document.createElement("p");
                p.className = "muted-loading";
                p.textContent = "Could not load upcoming items.";
                comingUpCards.appendChild(p);
            }
        }
    }

    function renderUrgentBanner() {
        const urgentItems = allEvents.filter(
            (e) => Boolean(e.is_urgent) || normalizeCategory(e) === "urgent"
        );

        if (typeof window.updateUrgentNotifications === "function") {
            window.updateUrgentNotifications(allEvents);
        } else if (typeof window.updateUrgentBellBadge === "function") {
            window.updateUrgentBellBadge(urgentItems);
        }

        if (!urgentBanner || !urgentBannerText) return;

        if (urgentItems.length === 0) {
            urgentBanner.style.display = "none";
            return;
        }

        const latest = urgentItems[0];
        urgentBannerText.textContent =
            urgentItems.length === 1
                ? `Urgent Notice: ${latest.title} (${getStartDate(latest)})`
                : `${urgentItems.length} Urgent Notices active — latest: ${latest.title}`;
        urgentBanner.style.display = "flex";
    }

    function renderCalendar() {
        if (!daysGrid || !monthYearTitle) return;

        const year = currentDate.getFullYear();
        const month = currentDate.getMonth();
        monthYearTitle.textContent = `${MONTHS[month]} ${year}`;
        daysGrid.replaceChildren();

        const firstDayOfWeek = new Date(year, month, 1).getDay();
        const totalDays = new Date(year, month + 1, 0).getDate();
        const todayStr = getISTTodayString();

        function createDayCell(dateObj, otherMonth) {
            const dateStr = formatDateYMD(dateObj);
            const cell = document.createElement("div");
            cell.className = "cal-day-cell";
            if (otherMonth) cell.classList.add("other-month");
            if (dateStr === todayStr) cell.classList.add("today");
            if (highlightedDate && dateStr === highlightedDate) {
                cell.classList.add("selected-highlight");
            }
            cell.dataset.date = dateStr;

            const number = document.createElement("span");
            number.className = "day-number";
            number.textContent = String(dateObj.getDate());
            cell.appendChild(number);

            const dayEvents = allEvents.filter((item) => eventIsOnDate(item, dateStr));
            const container = document.createElement("div");
            container.className = "event-dot-container";

            dayEvents.slice(0, 2).forEach((item) => {
                const cat = normalizeCategory(item);
                const start = getStartDate(item);
                const end = getEndDate(item);
                const pill = document.createElement("span");
                pill.className = `event-dot-pill dot-${cat}`;

                if (end > start) {
                    if (dateStr === start) pill.classList.add("span-start");
                    else if (dateStr === end) pill.classList.add("span-end");
                    else pill.classList.add("span-mid");
                }

                const prefix = item.is_pinned ? "📌 " : item.is_urgent ? "⚠ " : "";
                pill.textContent = `${prefix}${item.title || "Untitled"}`;
                pill.title = end > start ? `${item.title} (${start} to ${end})` : item.title;
                container.appendChild(pill);
            });

            if (dayEvents.length > 2) {
                const more = document.createElement("span");
                more.className = "more-events-label";
                more.textContent = `+${dayEvents.length - 2} more`;
                container.appendChild(more);
            }

            cell.appendChild(container);
            cell.addEventListener("click", () => openDayDetailModal(dateStr));
            daysGrid.appendChild(cell);
        }

        for (let i = firstDayOfWeek - 1; i >= 0; i--) {
            createDayCell(new Date(year, month, -i), true);
        }

        for (let day = 1; day <= totalDays; day++) {
            createDayCell(new Date(year, month, day), false);
        }

        const remainder = (7 - ((firstDayOfWeek + totalDays) % 7)) % 7;
        for (let day = 1; day <= remainder; day++) {
            createDayCell(new Date(year, month + 1, day), true);
        }
    }

    function renderComingUpStrip() {
        if (!comingUpCards) return;
        const todayStr = getISTTodayString();
        const upcoming = sortItems(
            allEvents.filter((item) => getEndDate(item) >= todayStr),
            "event_date",
            false
        ).slice(0, 4);

        comingUpCards.replaceChildren();

        if (upcoming.length === 0) {
            const p = document.createElement("p");
            p.className = "muted-loading";
            p.textContent = "No upcoming events or notices.";
            comingUpCards.appendChild(p);
            return;
        }

        upcoming.forEach((item) => {
            const cat = normalizeCategory(item);
            const start = getStartDate(item);
            const end = getEndDate(item);

            const card = document.createElement("div");
            card.className = `coming-up-card ${cat}`;
            card.addEventListener("click", () => jumpToDate(start));

            const top = document.createElement("div");
            top.className = "coming-up-card-top";

            const title = document.createElement("span");
            title.className = "coming-up-title";
            title.textContent = item.title || "Untitled";
            title.title = item.title || "";

            const badge = document.createElement("span");
            badge.className = `badge-cat ${cat}`;
            badge.textContent = CATEGORY_LABELS[cat] || cat;

            top.append(title, badge);

            const dateEl = document.createElement("span");
            dateEl.className = "coming-up-date";
            dateEl.textContent = end && end !== start ? `📅 ${start} → ${end}` : `📅 ${start}`;

            card.append(top, dateEl);
            comingUpCards.appendChild(card);
        });
    }

    function getTabBuckets() {
        const todayStr = getISTTodayString();
        return {
            upcoming: allEvents.filter((item) => getEndDate(item) >= todayStr),
            all: allEvents,
            past: allEvents.filter((item) => getEndDate(item) < todayStr)
        };
    }

    function renderBoardView() {
        if (!boardCardsContainer) return;

        const buckets = getTabBuckets();
        if (countUpcoming) countUpcoming.textContent = String(buckets.upcoming.length);
        if (countAll) countAll.textContent = String(buckets.all.length);
        if (countPast) countPast.textContent = String(buckets.past.length);

        const term = (searchInput?.value || "").trim().toLowerCase();
        const baseList = buckets[activeTab] || buckets.upcoming;

        const filtered = baseList.filter((item) => {
            const cat = normalizeCategory(item);
            const matchesCat = !selectedCategory || cat === selectedCategory;
            const matchesTerm =
                !term ||
                String(item.title || "").toLowerCase().includes(term) ||
                String(item.description || "").toLowerCase().includes(term);
            return matchesCat && matchesTerm;
        });

        const sorted = sortItems(filtered, sortBy, activeTab === "past");
        const visible = sorted.slice(0, visibleLimit);

        boardCardsContainer.replaceChildren();

        if (visible.length === 0) {
            const empty = document.createElement("p");
            empty.className = "muted-loading";
            empty.textContent = "No notices found.";
            boardCardsContainer.appendChild(empty);
            if (loadMoreWrap) loadMoreWrap.style.display = "none";
            return;
        }

        if (sortBy === "event_date") {
            // Group under month headings (e.g. "November 2026")
            const groups = new Map();
            visible.forEach((item) => {
                const start = getStartDate(item);
                let label = "Undated";
                if (validDate(start)) {
                    const [y, m] = start.split("-").map(Number);
                    label = `${MONTHS[m - 1]} ${y}`;
                }
                if (!groups.has(label)) groups.set(label, []);
                groups.get(label).push(item);
            });

            groups.forEach((items, headingText) => {
                const groupEl = document.createElement("div");
                groupEl.className = "month-group";

                const heading = document.createElement("h4");
                heading.className = "month-group-heading";
                heading.textContent = headingText;

                const grid = document.createElement("div");
                grid.className = "board-grid";
                items.forEach((item) => grid.appendChild(buildEventCard(item)));

                groupEl.append(heading, grid);
                boardCardsContainer.appendChild(groupEl);
            });
        } else {
            const grid = document.createElement("div");
            grid.className = "board-grid";
            visible.forEach((item) => grid.appendChild(buildEventCard(item)));
            boardCardsContainer.appendChild(grid);
        }

        if (loadMoreWrap) {
            loadMoreWrap.style.display = sorted.length > visibleLimit ? "flex" : "none";
        }
    }

    function buildEventCard(item, { showJumpLink = true } = {}) {
        const cat = normalizeCategory(item);
        const start = getStartDate(item);
        const end = getEndDate(item);
        const published = getPublishedDate(item);
        const audience = String(item.audience || "all").toLowerCase();

        const card = document.createElement("div");
        card.className = `event-card-item ${cat}`;

        const top = document.createElement("div");
        top.className = "event-card-top";

        const title = document.createElement("span");
        title.className = "event-card-title";
        title.textContent = item.title || "Untitled";

        const badges = document.createElement("div");
        badges.className = "event-card-badges";

        if (item.is_pinned) {
            const pinBadge = document.createElement("span");
            pinBadge.className = "badge-flag pinned";
            pinBadge.textContent = "📌 Pinned";
            badges.appendChild(pinBadge);
        }

        if (item.is_urgent && cat !== "urgent") {
            const urgBadge = document.createElement("span");
            urgBadge.className = "badge-flag urgent";
            urgBadge.textContent = "Urgent";
            badges.appendChild(urgBadge);
        }

        const catBadge = document.createElement("span");
        catBadge.className = `badge-cat ${cat}`;
        catBadge.textContent = CATEGORY_LABELS[cat] || cat;
        badges.appendChild(catBadge);

        if (audience && audience !== "all") {
            const audBadge = document.createElement("span");
            audBadge.className = "badge-flag audience";
            audBadge.textContent = AUDIENCE_LABELS[audience] || audience;
            badges.appendChild(audBadge);
        }

        top.append(title, badges);
        card.appendChild(top);

        const meta = document.createElement("div");
        meta.className = "event-card-meta";

        const dateSpan = document.createElement("span");
        const rangeText = end && end !== start ? `${start} → ${end}` : start || "No date";
        dateSpan.textContent = `📅 ${rangeText}`;
        meta.appendChild(dateSpan);

        if (published) {
            const pubSpan = document.createElement("span");
            pubSpan.textContent = `🕒 Published: ${published}`;
            meta.appendChild(pubSpan);
        }

        card.appendChild(meta);

        if (item.description) {
            const desc = document.createElement("p");
            desc.className = "event-card-desc";
            desc.textContent = String(item.description);
            card.appendChild(desc);
        }

        if (showJumpLink || isAdmin) {
            const footer = document.createElement("div");
            footer.className = "event-card-footer";

            if (showJumpLink && validDate(start)) {
                const jumpBtn = document.createElement("button");
                jumpBtn.type = "button";
                jumpBtn.className = "show-on-cal-btn";
                jumpBtn.textContent = "📅 Show on calendar";
                jumpBtn.addEventListener("click", () => {
                    setActiveView("calendar");
                    jumpToDate(start);
                });
                footer.appendChild(jumpBtn);
            }

            if (isAdmin) {
                const actions = document.createElement("div");
                actions.className = "event-card-actions";

                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "edit-event-btn";
                editBtn.textContent = "Edit";
                editBtn.addEventListener("click", () => {
                    closeDayDetailModal();
                    openEditModal(item);
                });

                const deleteBtn = document.createElement("button");
                deleteBtn.type = "button";
                deleteBtn.className = "delete-event-btn";
                deleteBtn.textContent = "Delete";
                deleteBtn.addEventListener("click", () => {
                    openConfirmDeleteModal(item);
                });

                actions.append(editBtn, deleteBtn);
                footer.appendChild(actions);
            }

            card.appendChild(footer);
        }

        return card;
    }

    function jumpToDate(dateStr) {
        if (!validDate(dateStr)) return;
        const [y, m] = dateStr.split("-").map(Number);
        currentDate = new Date(y, m - 1, 1);
        highlightedDate = dateStr;
        renderCalendar();

        const box = document.querySelector(".calendar-box");
        box?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function openDayDetailModal(dateStr) {
        if (!dayDetailModal || !dayDetailTitle || !dayDetailList) return;
        activeDayModalDate = dateStr;
        dayDetailTitle.textContent = `Events & Notices — ${dateStr}`;
        dayDetailList.replaceChildren();

        const dayEvents = sortItems(
            allEvents.filter((item) => eventIsOnDate(item, dateStr)),
            "event_date",
            false
        );

        if (dayEvents.length === 0) {
            const empty = document.createElement("p");
            empty.className = "muted-loading";
            empty.textContent = "No events or notices scheduled for this date.";
            dayDetailList.appendChild(empty);
        } else {
            dayEvents.forEach((item) => {
                dayDetailList.appendChild(buildEventCard(item, { showJumpLink: false }));
            });
        }

        dayDetailModal.style.display = "flex";
    }

    function closeDayDetailModal() {
        if (dayDetailModal) dayDetailModal.style.display = "none";
        activeDayModalDate = null;
    }

    function showFormError(message) {
        if (!eventFormError) return;
        eventFormError.textContent = message;
        eventFormError.style.display = "block";
    }

    function clearFormError() {
        if (!eventFormError) return;
        eventFormError.textContent = "";
        eventFormError.style.display = "none";
    }

    function openAddModal(prefillDate = null) {
        if (!isAdmin || !eventModal || !eventForm) return;
        editingEventId = null;
        eventForm.reset();
        clearFormError();
        if (eventModalTitle) eventModalTitle.textContent = "Add Event / Notice";
        const initialDate = validDate(prefillDate) ? prefillDate : getISTTodayString();
        $("evtStartDate").value = initialDate;
        $("evtEndDate").value = initialDate;
        $("evtCategory").value = "event";
        $("evtAudience").value = "all";
        eventModal.style.display = "flex";
    }

    function openEditModal(item) {
        if (!isAdmin || !eventModal || !eventForm) return;
        editingEventId = item.event_id;
        clearFormError();
        if (eventModalTitle) eventModalTitle.textContent = "Edit Event / Notice";

        $("evtTitle").value = item.title || "";
        $("evtCategory").value = normalizeCategory(item);
        $("evtAudience").value = String(item.audience || "all").toLowerCase();
        $("evtStartDate").value = getStartDate(item);
        $("evtEndDate").value = getEndDate(item);
        $("evtDesc").value = item.description || "";
        $("evtUrgent").checked = Boolean(item.is_urgent);
        $("evtPinned").checked = Boolean(item.is_pinned);

        eventModal.style.display = "flex";
    }

    function closeEventModal() {
        if (eventModal) eventModal.style.display = "none";
        editingEventId = null;
    }

    function openConfirmDeleteModal(item) {
        if (!isAdmin || !confirmDeleteModal) return;
        pendingDeleteId = item.event_id;
        if (confirmDeleteText) {
            confirmDeleteText.textContent = `Are you sure you want to delete "${item.title}"? This action cannot be undone.`;
        }
        confirmDeleteModal.style.display = "flex";
    }

    function closeConfirmDeleteModal() {
        if (confirmDeleteModal) confirmDeleteModal.style.display = "none";
        pendingDeleteId = null;
    }

    async function handleDeleteConfirmed() {
        if (!validId(pendingDeleteId)) return;
        const id = pendingDeleteId;
        confirmDeleteBtn.disabled = true;

        try {
            const response = await request(
                `${apiBase()}/calendar/events/${encodeURIComponent(id)}`,
                { method: "DELETE" }
            );
            if (!response.ok) {
                let msg = `Failed to delete (HTTP ${response.status}).`;
                try {
                    const result = await response.json();
                    if (typeof result.detail === "string") msg = result.detail;
                } catch {}
                throw new Error(msg);
            }
            closeConfirmDeleteModal();
            closeDayDetailModal();
            await loadEvents();
        } catch (error) {
            alert(`Unable to delete item: ${error.message}`);
        } finally {
            confirmDeleteBtn.disabled = false;
        }
    }

    // View Switcher & Hash Sync
    viewSwitchBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
            setActiveView(btn.dataset.view || "calendar");
        });
    });

    comingUpViewAll?.addEventListener("click", (e) => {
        e.preventDefault();
        setActiveView("list");
    });

    window.addEventListener("hashchange", () => {
        setActiveView(getViewFromHash(), false);
    });

    // Calendar Navigation
    prevMonthBtn?.addEventListener("click", () => {
        currentDate = new Date(currentDate.getFullYear(), currentDate.getMonth() - 1, 1);
        renderCalendar();
    });

    nextMonthBtn?.addEventListener("click", () => {
        currentDate = new Date(currentDate.getFullYear(), currentDate.getMonth() + 1, 1);
        renderCalendar();
    });

    todayBtn?.addEventListener("click", () => {
        currentDate = getISTNowDate();
        highlightedDate = getISTTodayString();
        renderCalendar();
    });

    // Board Sub-tabs, Filters, Sort & Pagination
    panelTabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            panelTabs.forEach((t) => {
                t.classList.remove("active");
                t.setAttribute("aria-selected", "false");
            });
            tab.classList.add("active");
            tab.setAttribute("aria-selected", "true");
            activeTab = tab.dataset.tab || "upcoming";
            visibleLimit = PAGE_SIZE;
            renderBoardView();
        });
    });

    categoryChips.forEach((chip) => {
        chip.addEventListener("click", () => {
            categoryChips.forEach((c) => c.classList.remove("active"));
            chip.classList.add("active");
            selectedCategory = chip.dataset.category || "";
            visibleLimit = PAGE_SIZE;
            renderBoardView();
        });
    });

    searchInput?.addEventListener("input", () => {
        visibleLimit = PAGE_SIZE;
        renderBoardView();
    });

    sortSelect?.addEventListener("change", () => {
        sortBy = sortSelect.value || "event_date";
        visibleLimit = PAGE_SIZE;
        renderBoardView();
    });

    loadMoreBtn?.addEventListener("click", () => {
        visibleLimit += PAGE_SIZE;
        renderBoardView();
    });

    viewUrgentBtn?.addEventListener("click", () => {
        setActiveView("list");
        activeTab = "all";
        selectedCategory = "urgent";
        visibleLimit = PAGE_SIZE;
        panelTabs.forEach((t) => {
            const match = t.dataset.tab === "all";
            t.classList.toggle("active", match);
            t.setAttribute("aria-selected", match ? "true" : "false");
        });
        categoryChips.forEach((c) => {
            c.classList.toggle("active", c.dataset.category === "urgent");
        });
        renderBoardView();
    });

    // Modal Listeners
    openAddBtn?.addEventListener("click", () => openAddModal());
    closeEventModalBtn?.addEventListener("click", closeEventModal);
    cancelEventModalBtn?.addEventListener("click", closeEventModal);

    closeDayDetailBtn?.addEventListener("click", closeDayDetailModal);
    closeDayDetailFooterBtn?.addEventListener("click", closeDayDetailModal);
    addEventForDayBtn?.addEventListener("click", () => {
        const targetDate = activeDayModalDate;
        closeDayDetailModal();
        openAddModal(targetDate);
    });

    closeConfirmDeleteBtn?.addEventListener("click", closeConfirmDeleteModal);
    cancelConfirmDeleteBtn?.addEventListener("click", closeConfirmDeleteModal);
    confirmDeleteBtn?.addEventListener("click", handleDeleteConfirmed);

    $("evtCategory")?.addEventListener("change", (e) => {
        if (e.target.value === "urgent") {
            $("evtUrgent").checked = true;
        }
    });

    eventForm?.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearFormError();

        const title = $("evtTitle")?.value.trim() || "";
        const category = $("evtCategory")?.value || "event";
        const audience = $("evtAudience")?.value || "all";
        const startDate = $("evtStartDate")?.value || "";
        const endDate = $("evtEndDate")?.value || "";
        const description = $("evtDesc")?.value.trim() || null;
        const isUrgent = Boolean($("evtUrgent")?.checked) || category === "urgent";
        const isPinned = Boolean($("evtPinned")?.checked);

        if (!title) {
            showFormError("Title is required.");
            return;
        }
        if (!validDate(startDate)) {
            showFormError("Please enter a valid start date.");
            return;
        }
        if (!validDate(endDate)) {
            showFormError("End date is required.");
            return;
        }
        if (endDate < startDate) {
            showFormError("End date must be on or after the start date.");
            return;
        }

        const payload = {
            title,
            category,
            audience,
            start_date: startDate,
            end_date: endDate,
            description,
            is_urgent: isUrgent,
            is_pinned: isPinned,
            show_on_calendar: true
        };

        const submitBtn = $("saveEventBtn");
        if (submitBtn) submitBtn.disabled = true;

        try {
            const isEdit = validId(editingEventId);
            const url = isEdit
                ? `${apiBase()}/calendar/events/${encodeURIComponent(editingEventId)}`
                : `${apiBase()}/calendar/events`;
            const response = await request(url, {
                method: isEdit ? "PUT" : "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                let message = `Failed to save (HTTP ${response.status}).`;
                try {
                    const result = await response.json();
                    if (typeof result.detail === "string") {
                        message = result.detail;
                    } else if (Array.isArray(result.detail) && result.detail[0]?.msg) {
                        message = result.detail[0].msg;
                    }
                } catch {}
                throw new Error(message);
            }

            closeEventModal();
            await loadEvents();
        } catch (error) {
            showFormError(error.message);
        } finally {
            if (submitBtn) submitBtn.disabled = false;
        }
    });

    setActiveView(activeView, false);
    loadEvents();
});
