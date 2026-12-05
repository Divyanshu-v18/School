document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const modal = document.getElementById("addAssignmentModal");
    const openBtn = document.getElementById("openAddAssignmentBtn");
    const closeBtn = document.getElementById("closeAddAssignmentBtn");
    const cancelBtn = document.getElementById("cancelAddAssignmentBtn");
    const form = document.getElementById("addAssignmentForm");
    const grid = document.getElementById("assignmentsList");

    const statusFilter = document.getElementById("asgStatusFilter");
    const actionError = document.getElementById("asgActionError");

    const titleInput = document.getElementById("asgTitle");
    const classSelect = document.getElementById("asgClass");
    const sectionSelect = document.getElementById("asgSection");
    const subjectSelect = document.getElementById("asgSubject");
    const dueInput = document.getElementById("asgDueDate");
    const instructionsInput = document.getElementById("asgInstructions");
    const formError = document.getElementById("asgFormError");
    const saveBtn = document.getElementById("saveAssignmentBtn");

    let classCatalog = [];
    let classLoadToken = 0;
    let isSubmitting = false;
    let activeRequestKey = null;
    let uncertainOutcome = false;
    const transitionInFlight = new Set();

    function newRequestKey(prefix = "asg_") {
        if (window.crypto && typeof window.crypto.randomUUID === "function") {
            return prefix + window.crypto.randomUUID().replace(/-/g, "");
        }
        return prefix + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 12);
    }

    function getSessionRole() {
        try {
            const raw = sessionStorage.getItem("abc_school_session");
            return JSON.parse(raw || "null")?.user?.role || "";
        } catch {
            return "";
        }
    }

    function schoolTodayIso() {
        try {
            const parts = new Intl.DateTimeFormat("en-CA", {
                timeZone: "Asia/Kolkata",
                year: "numeric",
                month: "2-digit",
                day: "2-digit",
            }).formatToParts(new Date());
            const map = Object.fromEntries(parts.map(p => [p.type, p.value]));
            return `${map.year}-${map.month}-${map.day}`;
        } catch {
            const d = new Date();
            const m = String(d.getMonth() + 1).padStart(2, "0");
            const day = String(d.getDate()).padStart(2, "0");
            return `${d.getFullYear()}-${m}-${day}`;
        }
    }

    function formatUtcToIst(isoString) {
        if (!isoString) return "";
        let normalized = String(isoString).trim();
        if (!normalized) return "";
        if (!normalized.includes("T") && normalized.includes(" ")) {
            normalized = normalized.replace(" ", "T");
        }
        if (!normalized.endsWith("Z") && !/[+-]\d{2}:?\d{2}$/.test(normalized)) {
            normalized += "Z";
        }
        const dt = new Date(normalized);
        if (!Number.isFinite(dt.getTime())) return isoString;
        try {
            return new Intl.DateTimeFormat("en-IN", {
                timeZone: "Asia/Kolkata",
                dateStyle: "medium",
                timeStyle: "short",
            }).format(dt) + " IST";
        } catch {
            return dt.toISOString();
        }
    }

    function showFormError(message) {
        if (!formError) return;
        if (!message) {
            formError.textContent = "";
            formError.hidden = true;
        } else {
            formError.textContent = message;
            formError.hidden = false;
        }
    }

    function showActionError(message) {
        if (!actionError) return;
        if (!message) {
            actionError.textContent = "";
            actionError.hidden = true;
        } else {
            actionError.textContent = message;
            actionError.hidden = false;
        }
    }

    function setSavingState(saving) {
        isSubmitting = saving;
        if (saveBtn) {
            saveBtn.disabled = saving;
            saveBtn.textContent = saving ? "Saving..." : "Save Assignment";
        }
    }

    function resetDependentSelectors() {
        if (sectionSelect) {
            sectionSelect.innerHTML = "";
            const allOpt = document.createElement("option");
            allOpt.value = "";
            allOpt.textContent = "All Sections";
            sectionSelect.appendChild(allOpt);
        }
        if (subjectSelect) {
            subjectSelect.innerHTML = "";
            const opt = document.createElement("option");
            opt.value = "";
            opt.textContent = "Select Class First";
            subjectSelect.appendChild(opt);
            subjectSelect.disabled = true;
        }
    }

    function closeModal() {
        if (isSubmitting) return;
        if (modal) modal.style.display = "none";
        showFormError("");
        uncertainOutcome = false;
    }

    function openModal() {
        if (form) form.reset();
        resetDependentSelectors();
        showFormError("");
        uncertainOutcome = false;
        activeRequestKey = newRequestKey();
        if (dueInput) dueInput.min = schoolTodayIso();
        if (modal) modal.style.display = "flex";
    }

    function renderStateCard(text, isError = false) {
        if (!grid) return;
        grid.innerHTML = "";
        const card = document.createElement("div");
        card.className = "assignment-state-card" + (isError ? " assignment-state-error" : "");
        const p = document.createElement("p");
        p.textContent = text;
        card.appendChild(p);
        if (isError) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "assignment-retry-btn";
            btn.textContent = "Retry";
            btn.addEventListener("click", loadAssignments);
            card.appendChild(btn);
        }
        grid.appendChild(card);
    }

    async function handleTransition(item, action, button) {
        if (transitionInFlight.has(item.id)) return;
        const isPublish = action === "publish";
        const confirmMsg = isPublish
            ? `Publish "${item.title}"? It will become ready for student delivery.`
            : `Unpublish "${item.title}" back to Draft? Publication history will be preserved.`;
        if (!window.confirm(confirmMsg)) return;

        showActionError("");
        transitionInFlight.add(item.id);
        button.disabled = true;
        button.textContent = isPublish ? "Publishing..." : "Unpublishing...";

        const reqKey = newRequestKey(isPublish ? "pub_" : "unpub_");
        try {
            const res = await window.authenticatedFetch(
                `/assignments/${encodeURIComponent(item.id)}/${action}`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        request_key: reqKey,
                        expected_status: item.status || "Draft",
                    }),
                }
            );
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                throw new Error(data.detail || `Failed to ${action} assignment.`);
            }
            await loadAssignments();
        } catch (err) {
            button.disabled = false;
            button.textContent = isPublish ? "Publish" : "Unpublish";
            if (err?.name === "TypeError" || err?.name === "AbortError") {
                showActionError(
                    "Connection interrupted while updating publication status. Please refresh to verify current state before retrying."
                );
            } else {
                showActionError(err?.message || `Unable to ${action} assignment.`);
            }
        } finally {
            transitionInFlight.delete(item.id);
        }
    }

    function buildAssignmentCard(item) {
        const card = document.createElement("div");
        card.className = "assignment-card";
        card.dataset.assignmentId = String(item.id);

        const top = document.createElement("div");
        top.className = "assignment-top";

        const classLabel = document.createElement("span");
        classLabel.className = "assignment-class";
        const clsText = item.class_display_name || item.class_name || "Class";
        const secText = item.section ? ` (${item.section})` : " (All Sections)";
        const subText = item.subject_name || "Subject";
        classLabel.textContent = `${clsText}${secText} - ${subText}`;

        const dueLabel = document.createElement("span");
        dueLabel.className = "assignment-due";
        dueLabel.textContent = `Due: ${item.due_date}`;

        top.append(classLabel, dueLabel);

        const heading = document.createElement("h3");
        heading.className = "assignment-title";
        heading.textContent = item.title;

        const description = document.createElement("p");
        description.className = "assignment-desc";
        description.textContent = item.instructions || "No extra instructions specified.";

        const footer = document.createElement("div");
        footer.className = "assignment-footer";

        const left = document.createElement("div");
        left.className = "assignment-footer-left";

        const creator = document.createElement("span");
        creator.className = "submissions-badge";
        const byName = item.created_by_name || item.teacher_name || "Faculty";
        creator.textContent = `Created by: ${byName}`;
        left.appendChild(creator);

        const isPublished = item.status === "Published";
        if (isPublished && item.published_at) {
            const pubMeta = document.createElement("span");
            pubMeta.className = "assignment-pub-meta";
            const pubBy = item.published_by_name ? ` by ${item.published_by_name}` : "";
            pubMeta.textContent = `Published: ${formatUtcToIst(item.published_at)}${pubBy}`;
            left.appendChild(pubMeta);
        }

        const right = document.createElement("div");
        right.className = "assignment-footer-right";

        const badge = document.createElement("span");
        badge.className = isPublished ? "status-published" : "status-draft";
        badge.textContent = isPublished ? "Published" : "Draft";
        right.appendChild(badge);

        const actionBtn = document.createElement("button");
        actionBtn.type = "button";
        if (isPublished) {
            actionBtn.className = "btn-card-unpublish";
            actionBtn.textContent = "Unpublish";
            actionBtn.addEventListener("click", () => handleTransition(item, "unpublish", actionBtn));
        } else {
            actionBtn.className = "btn-card-publish";
            actionBtn.textContent = "Publish";
            actionBtn.addEventListener("click", () => handleTransition(item, "publish", actionBtn));
        }
        right.appendChild(actionBtn);

        footer.append(left, right);
        card.append(top, heading, description, footer);
        return card;
    }

    function renderAssignments(items) {
        if (!grid) return;
        const selectedStatus = statusFilter ? statusFilter.value : "";
        if (!Array.isArray(items) || items.length === 0) {
            const emptyText = selectedStatus
                ? `No ${selectedStatus.toLowerCase()} assignments found.`
                : "No assignments have been created yet.";
            renderStateCard(emptyText, false);
            return;
        }
        grid.innerHTML = "";
        const frag = document.createDocumentFragment();
        items.forEach(item => frag.appendChild(buildAssignmentCard(item)));
        grid.appendChild(frag);
    }

    async function loadAssignments() {
        renderStateCard("Loading assignments...", false);
        showActionError("");
        try {
            const selectedStatus = statusFilter ? statusFilter.value : "";
            const url = selectedStatus
                ? `/assignments?status=${encodeURIComponent(selectedStatus)}`
                : "/assignments";
            const res = await window.authenticatedFetch(url);
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                throw new Error(data.detail || "Unable to load assignments.");
            }
            renderAssignments(data.assignments || []);
        } catch (err) {
            if (err && err.name === "AbortError") return;
            renderStateCard(err?.message || "Failed to load assignments. Please try again.", true);
        }
    }

    async function loadClassOptions() {
        if (!classSelect) return;
        try {
            const role = getSessionRole();
            const settingsClasses = await window.getClassSettings();
            let list = Array.isArray(settingsClasses) ? settingsClasses : [];

            if (role === "teacher") {
                const res = await window.authenticatedFetch("/classes");
                if (res.ok) {
                    const allowed = await res.json();
                    const allowedIds = new Set((allowed || []).map(c => Number(c.id)));
                    list = list.filter(c => allowedIds.has(Number(c.id)));
                }
            }

            classCatalog = list;
            classSelect.innerHTML = "";
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = list.length ? "Select Class" : "No authorized classes";
            classSelect.appendChild(placeholder);

            list.forEach(c => {
                const opt = document.createElement("option");
                opt.value = String(c.id);
                opt.textContent = c.display_name || c.name;
                classSelect.appendChild(opt);
            });
        } catch (err) {
            console.error("Failed to load classes:", err);
        }
    }

    async function onClassChange() {
        const token = ++classLoadToken;
        const selectedId = classSelect ? classSelect.value : "";
        showFormError("");

        if (sectionSelect) {
            sectionSelect.innerHTML = "";
            const allOpt = document.createElement("option");
            allOpt.value = "";
            allOpt.textContent = "All Sections";
            sectionSelect.appendChild(allOpt);
        }

        if (!selectedId) {
            resetDependentSelectors();
            return;
        }

        const clsObj = classCatalog.find(c => String(c.id) === String(selectedId));
        if (clsObj && Array.isArray(clsObj.sections) && sectionSelect) {
            clsObj.sections.forEach(sec => {
                const opt = document.createElement("option");
                opt.value = sec;
                opt.textContent = `Section ${sec}`;
                sectionSelect.appendChild(opt);
            });
        }

        if (subjectSelect) {
            subjectSelect.innerHTML = "";
            const loadingOpt = document.createElement("option");
            loadingOpt.value = "";
            loadingOpt.textContent = "Loading subjects...";
            subjectSelect.appendChild(loadingOpt);
            subjectSelect.disabled = true;
        }

        try {
            const res = await window.authenticatedFetch(`/classes/${encodeURIComponent(selectedId)}/subjects`);
            if (token !== classLoadToken) return;
            const data = await res.json().catch(() => []);
            if (!res.ok) {
                throw new Error(data.detail || "Unable to load subjects for this class.");
            }
            if (!subjectSelect) return;
            subjectSelect.innerHTML = "";
            if (!Array.isArray(data) || data.length === 0) {
                const emptyOpt = document.createElement("option");
                emptyOpt.value = "";
                emptyOpt.textContent = "No subjects assigned to this class";
                subjectSelect.appendChild(emptyOpt);
                subjectSelect.disabled = true;
                return;
            }
            const pickOpt = document.createElement("option");
            pickOpt.value = "";
            pickOpt.textContent = "Select Subject";
            subjectSelect.appendChild(pickOpt);
            data.forEach(cs => {
                const opt = document.createElement("option");
                opt.value = String(cs.id);
                opt.textContent = cs.teacher_name
                    ? `${cs.subject_name} (${cs.teacher_name})`
                    : cs.subject_name;
                subjectSelect.appendChild(opt);
            });
            subjectSelect.disabled = false;
        } catch (err) {
            if (token !== classLoadToken) return;
            if (subjectSelect) {
                subjectSelect.innerHTML = "";
                const errOpt = document.createElement("option");
                errOpt.value = "";
                errOpt.textContent = "Failed to load subjects";
                subjectSelect.appendChild(errOpt);
                subjectSelect.disabled = true;
            }
            showFormError(err?.message || "Could not load subjects for the selected class.");
        }
    }

    function isValidCalendarDate(iso) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return false;
        const parsed = new Date(`${iso}T00:00:00`);
        return (
            Number.isFinite(parsed.getTime()) &&
            parsed.getFullYear() === Number(iso.slice(0, 4)) &&
            parsed.getMonth() + 1 === Number(iso.slice(5, 7)) &&
            parsed.getDate() === Number(iso.slice(8, 10))
        );
    }

    if (openBtn) openBtn.addEventListener("click", openModal);
    if (closeBtn) closeBtn.addEventListener("click", closeModal);
    if (cancelBtn) cancelBtn.addEventListener("click", closeModal);
    if (modal) {
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal();
        });
    }
    if (classSelect) classSelect.addEventListener("change", onClassChange);
    if (statusFilter) statusFilter.addEventListener("change", loadAssignments);

    [titleInput, classSelect, sectionSelect, subjectSelect, dueInput, instructionsInput].forEach(el => {
        if (el) {
            el.addEventListener("input", () => {
                if (!uncertainOutcome) {
                    activeRequestKey = newRequestKey();
                }
            });
        }
    });

    if (form) {
        form.addEventListener("submit", async event => {
            event.preventDefault();
            if (isSubmitting) return;
            showFormError("");

            const title = (titleInput?.value || "").trim();
            const classId = Number(classSelect?.value || 0);
            const section = (sectionSelect?.value || "").trim() || null;
            const classSubjectId = Number(subjectSelect?.value || 0);
            const due = (dueInput?.value || "").trim();
            const instructions = (instructionsInput?.value || "").trim() || null;

            if (!title || !classId || !classSubjectId || !due) {
                showFormError("Please complete all required assignment fields (Title, Class, Subject, Due Date).");
                return;
            }
            if (!isValidCalendarDate(due)) {
                showFormError("Please enter a valid due date.");
                return;
            }
            if (due < schoolTodayIso()) {
                showFormError("Due date cannot be in the past.");
                return;
            }

            if (!activeRequestKey) {
                activeRequestKey = newRequestKey();
            }

            setSavingState(true);
            try {
                const res = await window.authenticatedFetch("/assignments", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        title,
                        class_id: classId,
                        section,
                        class_subject_id: classSubjectId,
                        due_date: due,
                        instructions,
                        request_key: activeRequestKey,
                    }),
                });
                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    uncertainOutcome = false;
                    activeRequestKey = newRequestKey();
                    throw new Error(data.detail || "Failed to save assignment.");
                }

                uncertainOutcome = false;
                activeRequestKey = null;
                setSavingState(false);
                closeModal();
                form.reset();
                resetDependentSelectors();
                await loadAssignments();
            } catch (err) {
                setSavingState(false);
                const msg = err?.message || "Network error while saving assignment.";
                if (err?.name === "TypeError" || err?.name === "AbortError") {
                    uncertainOutcome = true;
                    showFormError(
                        "Connection interrupted before confirmation. Refresh the list to check if it was saved, or click Save Assignment again safely (same request key preserved)."
                    );
                    loadAssignments();
                } else {
                    showFormError(msg);
                }
            }
        });
    }

    loadClassOptions();
    loadAssignments();
});
