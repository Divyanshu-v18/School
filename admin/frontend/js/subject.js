document.addEventListener("DOMContentLoaded", () => {
    let allSubjects = [];
    let allClasses = [];
    let allTeachers = [];
    let filteredClassSubjectIds = null; // null = all classes; Set = subject IDs in chosen class
    let editingSubject = null;
    let assigningSubject = null;

    const tableBody       = document.getElementById("subjectTableBody");
    const searchInput     = document.getElementById("subjectSearchInput");
    const classFilter     = document.getElementById("classFilter");
    const pageBanner      = document.getElementById("subjectPageBanner");

    // Add / Edit Subject Modal
    const addModal              = document.getElementById("addSubjectModal");
    const openAddBtn            = document.getElementById("openAddSubjectBtn");
    const closeAddBtn           = document.getElementById("closeAddSubjectBtn");
    const cancelAddBtn          = document.getElementById("cancelAddSubjectBtn");
    const addForm               = document.getElementById("addSubjectForm");
    const modalTitle            = document.getElementById("subjectModalTitle");
    const submitBtn             = document.getElementById("subjectSubmitBtn");
    const formError             = document.getElementById("subjectFormError");
    const subCodePreview        = document.getElementById("subCodePreview");
    const subClassTeacherList   = document.getElementById("subClassTeacherList");
    const subClassSelectAll     = document.getElementById("subClassSelectAll");
    const subClassSelectedCount = document.getElementById("subClassSelectedCount");

    // Assign to Classes Modal
    const assignModal     = document.getElementById("assignSubjectModal");
    const closeAssignBtn  = document.getElementById("closeAssignModalBtn");
    const cancelAssignBtn = document.getElementById("cancelAssignModalBtn");
    const assignForm      = document.getElementById("assignSubjectForm");
    const assignTitle     = document.getElementById("assignModalTitle");
    const assignMeta      = document.getElementById("assignSubjectMeta");
    const assignClassList = document.getElementById("assignClassList");
    const assignSelectAll = document.getElementById("assignSelectAll");
    const assignCountEl   = document.getElementById("assignSelectedCount");
    const assignTeacher   = document.getElementById("assignTeacher");
    const assignPeriods   = document.getElementById("assignPeriods");
    const assignError     = document.getElementById("assignFormError");
    const assignSuccess   = document.getElementById("assignFormSuccess");

    // Assigned Classes Modal
    const assignedModal      = document.getElementById("assignedClassesModal");
    const assignedModalTitle = document.getElementById("assignedClassesModalTitle");
    const assignedModalBody  = document.getElementById("assignedClassesBody");
    const closeAssignedBtn   = document.getElementById("closeAssignedClassesBtn");
    const okAssignedBtn      = document.getElementById("okAssignedClassesBtn");

    function showBanner(msg, isError = false) {
        if (!pageBanner) return;
        pageBanner.textContent = msg;
        pageBanner.classList.toggle("is-error", isError);
        pageBanner.style.display = "block";
    }

    function clearBanner() {
        if (!pageBanner) return;
        pageBanner.textContent = "";
        pageBanner.classList.remove("is-error");
        pageBanner.style.display = "none";
    }

    function showFormError(el, msg) {
        if (!el) return;
        el.textContent = msg;
        el.style.display = "block";
    }

    function clearFeedback(el) {
        if (!el) return;
        el.textContent = "";
        el.style.display = "none";
    }

    // ── Add / Edit Subject Modal ──────────────────────────────────────────
    function updateSubClassSelectedCount() {
        if (!subClassTeacherList || !subClassSelectedCount) return;
        const boxes = Array.from(subClassTeacherList.querySelectorAll('input[type="checkbox"]'));
        const checked = boxes.filter(b => b.checked).length;
        subClassSelectedCount.textContent = `${checked} selected`;
        if (subClassSelectAll) {
            subClassSelectAll.checked = boxes.length > 0 && checked === boxes.length;
        }
    }

    function renderSubClassTeacherList(assignedClasses = []) {
        if (!subClassTeacherList) return;
        subClassTeacherList.replaceChildren();

        if (allClasses.length === 0) {
            subClassTeacherList.textContent = "No classes available.";
            updateSubClassSelectedCount();
            return;
        }

        const assignedByClassId = new Map();
        assignedClasses.forEach(item => {
            assignedByClassId.set(Number(item.class_id), item);
        });

        allClasses.forEach(cls => {
            const existing = assignedByClassId.get(Number(cls.id));
            const isChecked = Boolean(existing);

            const row = document.createElement("div");
            row.className = `class-teacher-row${isChecked ? " is-checked" : ""}`;

            const label = document.createElement("label");
            label.className = "class-teacher-check";

            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = String(cls.id);
            cb.checked = isChecked;

            const clsText = document.createElement("span");
            clsText.textContent = cls.display_name || cls.name;
            label.append(cb, clsText);

            const sel = document.createElement("select");
            sel.className = "class-teacher-select";
            sel.disabled = !isChecked;
            sel.setAttribute("aria-label", `Teacher for ${cls.display_name || cls.name}`);

            const emptyOpt = document.createElement("option");
            emptyOpt.value = "";
            emptyOpt.textContent = "No teacher assigned";
            sel.appendChild(emptyOpt);

            allTeachers.forEach(t => {
                const opt = document.createElement("option");
                opt.value = String(t.teacher_id);
                opt.textContent = t.full_name || `Teacher #${t.teacher_id}`;
                sel.appendChild(opt);
            });

            if (existing && existing.teacher_id != null) {
                sel.value = String(existing.teacher_id);
            }

            cb.addEventListener("change", () => {
                sel.disabled = !cb.checked;
                row.classList.toggle("is-checked", cb.checked);
                if (!cb.checked) sel.value = "";
                updateSubClassSelectedCount();
            });

            row.append(label, sel);
            subClassTeacherList.appendChild(row);
        });

        updateSubClassSelectedCount();
    }

    if (subClassSelectAll) {
        subClassSelectAll.addEventListener("change", () => {
            if (!subClassTeacherList) return;
            subClassTeacherList.querySelectorAll(".class-teacher-row").forEach(row => {
                const cb = row.querySelector('input[type="checkbox"]');
                const sel = row.querySelector(".class-teacher-select");
                if (cb) cb.checked = subClassSelectAll.checked;
                if (sel) {
                    sel.disabled = !subClassSelectAll.checked;
                    if (!subClassSelectAll.checked) sel.value = "";
                }
                row.classList.toggle("is-checked", subClassSelectAll.checked);
            });
            updateSubClassSelectedCount();
        });
    }

    function openAddModal() {
        editingSubject = null;
        if (addForm) addForm.reset();
        clearFeedback(formError);
        if (modalTitle) modalTitle.textContent = "Add New Subject";
        if (submitBtn)  submitBtn.textContent  = "Save Subject";
        if (subCodePreview) {
            subCodePreview.textContent = "";
            subCodePreview.style.display = "none";
        }
        renderSubClassTeacherList([]);
        if (addModal)   addModal.style.display = "flex";
    }

    function openEditModal(sub) {
        editingSubject = sub;
        if (addForm) addForm.reset();
        clearFeedback(formError);
        if (modalTitle) modalTitle.textContent = "Edit Subject";
        if (submitBtn)  submitBtn.textContent  = "Update Subject";
        if (subCodePreview) {
            subCodePreview.textContent = String(sub.code ?? "");
            subCodePreview.style.display = sub.code ? "inline-block" : "none";
        }

        const nameEl = document.getElementById("subName");
        const descEl = document.getElementById("subDesc");
        if (nameEl) nameEl.value = String(sub.name ?? "");
        if (descEl) descEl.value = String(sub.description ?? "");

        renderSubClassTeacherList(Array.isArray(sub.assigned_classes) ? sub.assigned_classes : []);
        if (addModal) addModal.style.display = "flex";
    }

    function closeAddModal() {
        if (addModal) addModal.style.display = "none";
        editingSubject = null;
        if (addForm) addForm.reset();
        clearFeedback(formError);
        if (modalTitle) modalTitle.textContent = "Add New Subject";
        if (submitBtn)  submitBtn.textContent  = "Save Subject";
        if (subCodePreview) {
            subCodePreview.textContent = "";
            subCodePreview.style.display = "none";
        }
        if (subClassSelectAll) subClassSelectAll.checked = false;
        if (subClassSelectedCount) subClassSelectedCount.textContent = "0 selected";
    }

    // ── Assign to Classes Modal ───────────────────────────────────────────
    function updateAssignSelectedCount() {
        if (!assignClassList || !assignCountEl) return;
        const boxes = Array.from(assignClassList.querySelectorAll('input[type="checkbox"]'));
        const checked = boxes.filter(b => b.checked).length;
        assignCountEl.textContent = `${checked} selected`;
        if (assignSelectAll) {
            assignSelectAll.checked = boxes.length > 0 && checked === boxes.length;
        }
    }

    function openAssignModal(sub) {
        assigningSubject = sub;
        if (assignForm) assignForm.reset();
        clearFeedback(assignError);
        clearFeedback(assignSuccess);

        if (assignTitle) assignTitle.textContent = `Assign "${sub.name}" to Classes`;
        if (assignMeta) {
            assignMeta.replaceChildren();
            const codeBadge = document.createElement("span");
            codeBadge.className = "subject-code-badge";
            codeBadge.textContent = String(sub.code ?? "");
            const nameStrong = document.createElement("strong");
            nameStrong.textContent = String(sub.name ?? "");
            assignMeta.append(codeBadge, nameStrong);
        }

        const alreadyAssignedIds = new Set(
            (sub.assigned_classes || []).map(c => Number(c.class_id))
        );

        if (assignClassList) {
            assignClassList.replaceChildren();
            if (allClasses.length === 0) {
                assignClassList.textContent = "No classes available.";
            } else {
                allClasses.forEach(cls => {
                    const label = document.createElement("label");
                    const isAssigned = alreadyAssignedIds.has(Number(cls.id));
                    label.className = `class-checkbox-item${isAssigned ? " is-assigned" : ""}`;

                    const cb = document.createElement("input");
                    cb.type = "checkbox";
                    cb.value = String(cls.id);
                    cb.addEventListener("change", updateAssignSelectedCount);

                    const text = document.createElement("span");
                    text.textContent = cls.display_name || cls.name;

                    label.append(cb, text);
                    if (isAssigned) {
                        const tag = document.createElement("span");
                        tag.className = "class-assigned-tag";
                        tag.textContent = "Assigned";
                        label.appendChild(tag);
                    }
                    assignClassList.appendChild(label);
                });
            }
        }

        if (assignSelectAll) assignSelectAll.checked = false;
        updateAssignSelectedCount();
        if (assignModal) assignModal.style.display = "flex";
    }

    function closeAssignModal() {
        if (assignModal) assignModal.style.display = "none";
        assigningSubject = null;
        if (assignForm) assignForm.reset();
        clearFeedback(assignError);
        clearFeedback(assignSuccess);
    }

    // ── Assigned Classes Modal ────────────────────────────────────────────
    function openAssignedClassesModal(sub) {
        if (!assignedModal || !assignedModalBody) return;
        if (assignedModalTitle) {
            assignedModalTitle.textContent = `${sub.name} (${sub.code}) — Assigned Classes`;
        }
        assignedModalBody.replaceChildren();

        const classes = Array.isArray(sub.assigned_classes) ? sub.assigned_classes : [];
        if (classes.length === 0) {
            const p = document.createElement("p");
            p.style.color = "var(--text-muted)";
            p.textContent = "This subject is not assigned to any classes yet.";
            assignedModalBody.appendChild(p);
        } else {
            const ul = document.createElement("ul");
            ul.className = "assigned-classes-list";
            classes.forEach(c => {
                const li = document.createElement("li");
                const nameSpan = document.createElement("span");
                nameSpan.textContent = c.display_name || `Class ${c.name}`;
                const link = document.createElement("a");
                link.href = `class_details.html?class=${encodeURIComponent(c.display_name || c.name)}`;
                link.textContent = "View Class →";
                li.append(nameSpan, link);
                ul.appendChild(li);
            });
            assignedModalBody.appendChild(ul);
        }
        assignedModal.style.display = "flex";
    }

    function closeAssignedModal() {
        if (assignedModal) assignedModal.style.display = "none";
    }

    // Modal backdrop & button listeners
    if (addModal) addModal.addEventListener("click", e => { if (e.target === addModal) closeAddModal(); });
    if (openAddBtn) openAddBtn.addEventListener("click", openAddModal);
    if (closeAddBtn) closeAddBtn.addEventListener("click", closeAddModal);
    if (cancelAddBtn) cancelAddBtn.addEventListener("click", closeAddModal);

    if (assignModal) assignModal.addEventListener("click", e => { if (e.target === assignModal) closeAssignModal(); });
    if (closeAssignBtn) closeAssignBtn.addEventListener("click", closeAssignModal);
    if (cancelAssignBtn) cancelAssignBtn.addEventListener("click", closeAssignModal);

    if (assignedModal) assignedModal.addEventListener("click", e => { if (e.target === assignedModal) closeAssignedModal(); });
    if (closeAssignedBtn) closeAssignedBtn.addEventListener("click", closeAssignedModal);
    if (okAssignedBtn) okAssignedBtn.addEventListener("click", closeAssignedModal);

    if (assignSelectAll) {
        assignSelectAll.addEventListener("change", () => {
            if (!assignClassList) return;
            assignClassList.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                cb.checked = assignSelectAll.checked;
            });
            updateAssignSelectedCount();
        });
    }

    // ── Data Loaders ──────────────────────────────────────────────────────
    async function loadClassesAndTeachers() {
        try {
            const [clsRes, tchRes] = await Promise.all([
                authenticatedFetch(`${window.API_BASE_URL}/classes`),
                authenticatedFetch(`${window.API_BASE_URL}/teachers`),
            ]);

            if (clsRes.ok) {
                const clsData = await clsRes.json();
                if (Array.isArray(clsData)) {
                    allClasses = clsData;
                    if (classFilter) {
                        const prev = classFilter.value;
                        const firstOpt = document.createElement("option");
                        firstOpt.value = "";
                        firstOpt.textContent = "All Classes";
                        classFilter.replaceChildren(firstOpt);
                        allClasses.forEach(c => {
                            const opt = document.createElement("option");
                            opt.value = String(c.id);
                            opt.textContent = c.display_name || c.name;
                            classFilter.appendChild(opt);
                        });
                        classFilter.value = prev;
                    }
                }
            }

            if (tchRes.ok) {
                const tchData = await tchRes.json();
                if (Array.isArray(tchData)) {
                    allTeachers = tchData;
                    if (assignTeacher) {
                        const firstOpt = document.createElement("option");
                        firstOpt.value = "";
                        firstOpt.textContent = "Unassigned";
                        assignTeacher.replaceChildren(firstOpt);
                        allTeachers.forEach(t => {
                            const opt = document.createElement("option");
                            opt.value = String(t.teacher_id);
                            opt.textContent = t.full_name || `Teacher #${t.teacher_id}`;
                            assignTeacher.appendChild(opt);
                        });
                    }
                }
            }
        } catch (err) {
            console.warn("Could not load classes/teachers:", err);
        }
    }

    async function loadSubjects() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/subjects`);
            if (!res.ok) throw new Error("Failed to fetch subjects");
            const data = await res.json();
            if (!Array.isArray(data)) throw new Error("Invalid subjects response");
            allSubjects = data;
            renderSubjects();
        } catch (err) {
            console.error("Error loading subjects:", err);
            if (tableBody) {
                tableBody.replaceChildren();
                const row = document.createElement("tr");
                const cell = document.createElement("td");
                cell.colSpan = 5;
                cell.className = "table-loading";
                cell.textContent = "Failed to load subjects. Please check backend.";
                row.appendChild(cell);
                tableBody.appendChild(row);
            }
        }
    }

    async function handleClassFilterChange() {
        const classId = (classFilter?.value || "").trim();
        if (!classId) {
            filteredClassSubjectIds = null;
            renderSubjects();
            return;
        }
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/classes/${encodeURIComponent(classId)}/subjects`);
            if (!res.ok) throw new Error("Failed to load class subjects");
            const rows = await res.json();
            filteredClassSubjectIds = new Set(rows.map(r => Number(r.subject_id)));
            renderSubjects();
        } catch (err) {
            console.error("Class filter error:", err);
            showBanner("Could not filter subjects by selected class.", true);
        }
    }

    // ── Render Table ──────────────────────────────────────────────────────
    function renderSubjects() {
        if (!tableBody) return;
        const term = (searchInput?.value || "").toLowerCase().trim();

        const filtered = allSubjects.filter(sub => {
            const name = String(sub.name ?? "");
            const code = String(sub.code ?? "");
            const matchesSearch = name.toLowerCase().includes(term) || code.toLowerCase().includes(term);
            const matchesClass = !filteredClassSubjectIds || filteredClassSubjectIds.has(Number(sub.id));
            return matchesSearch && matchesClass;
        });

        tableBody.replaceChildren();

        if (filtered.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");
            cell.colSpan = 5;
            cell.className = "table-loading";
            cell.textContent = "No subjects found matching your criteria.";
            row.appendChild(cell);
            tableBody.appendChild(row);
            return;
        }

        filtered.forEach(sub => {
            const row             = document.createElement("tr");
            const codeCell        = document.createElement("td");
            const nameCell        = document.createElement("td");
            const descriptionCell = document.createElement("td");
            const assignedCell    = document.createElement("td");
            const actionsCell     = document.createElement("td");

            const codeBadge = document.createElement("span");
            codeBadge.className = "subject-code-badge";
            codeBadge.textContent = String(sub.code ?? "");
            codeCell.appendChild(codeBadge);

            const subjectName = document.createElement("span");
            subjectName.className = "subject-name-text";
            subjectName.textContent = String(sub.name ?? "");
            nameCell.appendChild(subjectName);

            const descText = String(sub.description || "—");
            const descSpan = document.createElement("span");
            descSpan.className = "subject-desc-text";
            descSpan.textContent = descText;
            if (descText !== "—") descSpan.title = descText;
            descriptionCell.appendChild(descSpan);

            const count = Number(sub.assigned_classes_count ?? 0);
            const assignedBtn = document.createElement("button");
            assignedBtn.type = "button";
            assignedBtn.className = `assigned-count-btn${count === 0 ? " is-zero" : ""}`;
            assignedBtn.textContent = count === 1 ? "Assigned to 1 class" : `Assigned to ${count} classes`;
            assignedBtn.addEventListener("click", () => openAssignedClassesModal(sub));
            assignedCell.appendChild(assignedBtn);

            const actionsWrap = document.createElement("div");
            actionsWrap.className = "subject-actions";

            const editButton = document.createElement("button");
            editButton.type = "button";
            editButton.className = "edit-btn";
            editButton.textContent = "Edit";
            editButton.addEventListener("click", () => openEditModal(sub));

            const assignButton = document.createElement("button");
            assignButton.type = "button";
            assignButton.className = "assign-btn";
            assignButton.textContent = "Assign";
            assignButton.addEventListener("click", () => openAssignModal(sub));

            const deleteButton = document.createElement("button");
            deleteButton.type = "button";
            deleteButton.className = "delete-btn";
            deleteButton.textContent = "Delete";
            deleteButton.addEventListener("click", () => deleteSubject(sub.id, sub.name));

            actionsWrap.append(editButton, assignButton, deleteButton);
            actionsCell.appendChild(actionsWrap);

            row.append(codeCell, nameCell, descriptionCell, assignedCell, actionsCell);
            tableBody.appendChild(row);
        });
    }

    // ── Add / Edit Subject Submit ─────────────────────────────────────────
    if (addForm) {
        addForm.addEventListener("submit", async event => {
            event.preventDefault();
            clearFeedback(formError);
            clearBanner();

            const assignments = [];
            if (subClassTeacherList) {
                subClassTeacherList.querySelectorAll(".class-teacher-row").forEach(row => {
                    const cb = row.querySelector('input[type="checkbox"]');
                    const sel = row.querySelector(".class-teacher-select");
                    if (cb && cb.checked) {
                        const classId = Number(cb.value);
                        const teacherId = sel && sel.value ? Number(sel.value) : null;
                        if (Number.isSafeInteger(classId) && classId > 0) {
                            assignments.push({ class_id: classId, teacher_id: teacherId });
                        }
                    }
                });
            }

            const payload = {
                name: document.getElementById("subName")?.value.trim() || "",
                description: document.getElementById("subDesc")?.value.trim() || null,
                assignments,
            };

            if (!payload.name) {
                showFormError(formError, "Please enter a subject name.");
                return;
            }

            try {
                let res;
                if (editingSubject) {
                    const id = Number(editingSubject.id);
                    if (!Number.isSafeInteger(id) || id <= 0) {
                        showFormError(formError, "Invalid subject ID. Please try again.");
                        return;
                    }
                    res = await authenticatedFetch(`${window.API_BASE_URL}/subjects/${id}`, {
                        method: "PUT",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                    });
                } else {
                    res = await authenticatedFetch(`${window.API_BASE_URL}/subjects`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                    });
                }

                if (!res.ok) {
                    let msg = editingSubject ? "Failed to update subject." : "Failed to create subject.";
                    try {
                        const err = await res.json();
                        if (err?.detail) msg = err.detail;
                    } catch (_) {}
                    showFormError(formError, msg);
                    return;
                }

                const wasEdit = Boolean(editingSubject);
                closeAddModal();
                await loadSubjects();
                if (classFilter && classFilter.value) await handleClassFilterChange();
                showBanner(wasEdit ? "Subject updated across all assigned classes." : "Subject created successfully.");
            } catch (err) {
                console.error("Error saving subject:", err);
                showFormError(formError, "Network error. Could not reach the backend.");
            }
        });
    }

    // ── Assign to Classes Submit ──────────────────────────────────────────
    if (assignForm) {
        assignForm.addEventListener("submit", async event => {
            event.preventDefault();
            clearFeedback(assignError);
            clearFeedback(assignSuccess);

            if (!assigningSubject || !assignClassList) return;

            const classIds = Array.from(assignClassList.querySelectorAll('input[type="checkbox"]:checked'))
                .map(cb => Number(cb.value))
                .filter(n => Number.isSafeInteger(n) && n > 0);

            if (classIds.length === 0) {
                showFormError(assignError, "Select at least one class.");
                return;
            }

            const teacherVal = assignTeacher?.value ? Number(assignTeacher.value) : null;
            const periodsRaw = assignPeriods?.value ? assignPeriods.value.trim() : "";
            const periodsVal = periodsRaw ? Number(periodsRaw) : null;

            if (periodsVal !== null && (!Number.isInteger(periodsVal) || periodsVal <= 0)) {
                showFormError(assignError, "Periods per week must be a positive whole number.");
                return;
            }

            try {
                const res = await authenticatedFetch(`${window.API_BASE_URL}/class-subjects`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        subject_id: Number(assigningSubject.id),
                        class_ids: classIds,
                        teacher_id: teacherVal,
                        periods_per_week: periodsVal,
                    }),
                });

                const data = await res.json().catch(() => ({}));
                if (!res.ok) {
                    showFormError(assignError, data?.detail || "Failed to assign classes.");
                    return;
                }

                const created = Array.isArray(data.created) ? data.created : [];
                const skipped = Array.isArray(data.skipped) ? data.skipped : [];
                const parts = [`Assigned to ${created.length} class${created.length === 1 ? "" : "es"}.`];
                if (skipped.length > 0) {
                    const skippedNames = skipped.map(s => s.display_name || s.name).join(", ");
                    parts.push(`Skipped ${skipped.length} (already assigned): ${skippedNames}.`);
                }

                assignSuccess.textContent = parts.join(" ");
                assignSuccess.style.display = "block";

                await loadSubjects();
                const updated = allSubjects.find(s => Number(s.id) === Number(assigningSubject.id));
                if (updated) {
                    assigningSubject = updated;
                    const assignedIds = new Set((updated.assigned_classes || []).map(c => Number(c.class_id)));
                    assignClassList.querySelectorAll(".class-checkbox-item").forEach(lbl => {
                        const cb = lbl.querySelector('input[type="checkbox"]');
                        const cid = Number(cb?.value);
                        if (assignedIds.has(cid)) {
                            lbl.classList.add("is-assigned");
                            if (!lbl.querySelector(".class-assigned-tag")) {
                                const tag = document.createElement("span");
                                tag.className = "class-assigned-tag";
                                tag.textContent = "Assigned";
                                lbl.appendChild(tag);
                            }
                        }
                    });
                }
                if (classFilter && classFilter.value) await handleClassFilterChange();
            } catch (err) {
                console.error("Assign error:", err);
                showFormError(assignError, "Network error. Could not assign classes.");
            }
        });
    }

    // ── Delete Subject ────────────────────────────────────────────────────
    async function deleteSubject(subjectId, subjectName) {
        clearBanner();
        if (!confirm(`Delete subject "${subjectName}"?`)) return;

        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/subjects/${subjectId}`, {
                method: "DELETE",
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                showBanner(data?.detail || "Failed to delete subject.", true);
                return;
            }
            await loadSubjects();
            if (classFilter && classFilter.value) await handleClassFilterChange();
            showBanner(`Deleted "${subjectName}".`);
        } catch (err) {
            console.error("Delete error:", err);
            showBanner("Network error while deleting subject.", true);
        }
    }

    if (searchInput) searchInput.addEventListener("input", renderSubjects);
    if (classFilter) classFilter.addEventListener("change", handleClassFilterChange);

    loadClassesAndTeachers().then(loadSubjects);
});
