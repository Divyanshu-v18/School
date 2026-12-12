document.addEventListener("DOMContentLoaded", async () => {
    const isAdmin = window.getAdminSession()?.user?.role === "admin";
    let session;
    if (isAdmin) { try { session = await window.schoolSession.check(); } catch { return; } }
    let allExams = [];
    let allClasses = [];
    let editingExam = null;
    let activeDetailExam = null;
    let currentExamSubjects = [];

    const examTableBody = document.getElementById("examTableBody");
    const searchInput = document.getElementById("examSearchInput");
    const classFilter = document.getElementById("examClassFilter");

    // Create / Edit modal
    const scheduleModal = document.getElementById("scheduleExamModal");
    const examModalTitle = document.getElementById("examModalTitle");
    const examSubmitBtn = document.getElementById("examSubmitBtn");
    const openScheduleBtn = document.getElementById("openScheduleExamBtn");
    const closeScheduleBtn = document.getElementById("closeScheduleExamBtn");
    const cancelScheduleBtn = document.getElementById("cancelScheduleExamBtn");
    const scheduleForm = document.getElementById("scheduleExamForm");
    const examClassList = document.getElementById("examClassList");
    const examClassSelectAll = document.getElementById("examClassSelectAll");
    const examClassSelectedCount = document.getElementById("examClassSelectedCount");

    // Exam Detail / Subjects modal
    const examSubjectsModal = document.getElementById("examSubjectsModal");
    const examSubjectsModalTitle = document.getElementById("examSubjectsModalTitle");
    const examSubjectsModalSub = document.getElementById("examSubjectsModalSub");
    const examSubjectsGrouped = document.getElementById("examSubjectsGrouped");
    const detailAddClassSelect = document.getElementById("detailAddClassSelect");
    const detailAddClassBtn = document.getElementById("detailAddClassBtn");
    const detailDuplicateExamBtn = document.getElementById("detailDuplicateExamBtn");
    const closeExamSubjectsBtn = document.getElementById("closeExamSubjectsBtn");
    const okExamSubjectsBtn = document.getElementById("okExamSubjectsBtn");

    // Result Entry modal
    const openResultEntryBtn = document.getElementById("openResultEntryBtn");
    const resultsModal = document.getElementById("examResultsModal");
    const closeResultsBtn = document.getElementById("closeResultsModalBtn");
    const cancelResultsModalBtn = document.getElementById("cancelResultsModalBtn");
    const resExamSelect = document.getElementById("resExamSelect");
    const resClassSelect = document.getElementById("resClassSelect");
    const resSubjectSelect = document.getElementById("resSubjectSelect");
    const resultCsvBar = document.getElementById("resultCsvBar");
    const resultSheetMaxBadge = document.getElementById("resultSheetMaxBadge");
    const downloadResultCsvBtn = document.getElementById("downloadResultCsvBtn");
    const importResultCsvInput = document.getElementById("importResultCsvInput");
    const resultEntryFeedback = document.getElementById("resultEntryFeedback");
    const resultsTableBody = document.getElementById("resultsTableBody");
    const saveResultBatchBtn = document.getElementById("saveResultBatchBtn");

    // Student Report modal
    const openStudentReportBtn = document.getElementById("openStudentReportBtn");
    const studentReportModal = document.getElementById("studentReportModal");
    const closeStudentReportBtn = document.getElementById("closeStudentReportBtn");
    const okStudentReportBtn = document.getElementById("okStudentReportBtn");
    const repExamSelect = document.getElementById("repExamSelect");
    const repClassSelect = document.getElementById("repClassSelect");
    const repStudentSelect = document.getElementById("repStudentSelect");
    const repSummaryBar = document.getElementById("repSummaryBar");
    const repSubjectsCount = document.getElementById("repSubjectsCount");
    const repTotalMarks = document.getElementById("repTotalMarks");
    const repPercentage = document.getElementById("repPercentage");
    const repTableBody = document.getElementById("repTableBody");

    let currentResultSheet = null;
    let resultLoadVersion = 0;
    let scheduleSaving = false;
    let resultSaving = false;

    function isPositiveId(value) {
        const id = Number(value);
        return Number.isSafeInteger(id) && id > 0;
    }

    function showTableMessage(tbody, colspan, message) {
        if (!tbody) return;
        const row = document.createElement("tr");
        const cell = document.createElement("td");
        cell.colSpan = colspan;
        cell.className = "table-loading";
        cell.textContent = message;
        row.appendChild(cell);
        tbody.replaceChildren(row);
    }

    function openModal(modal) {
        if (modal) modal.style.display = "flex";
    }

    function closeModal(modal) {
        if (modal) modal.style.display = "none";
    }

    function updateSelectedCount() {
        if (!examClassList || !examClassSelectedCount) return;
        const boxes = Array.from(examClassList.querySelectorAll('input[type="checkbox"]'));
        const checked = boxes.filter(b => b.checked).length;
        examClassSelectedCount.textContent = `${checked} selected`;
        if (examClassSelectAll) {
            examClassSelectAll.checked = boxes.length > 0 && checked === boxes.length;
        }
    }

    function renderClassCheckboxes(selectedIds = []) {
        if (!examClassList) return;
        examClassList.replaceChildren();
        if (allClasses.length === 0) {
            examClassList.textContent = "No classes available.";
            updateSelectedCount();
            return;
        }
        const selectedSet = new Set(selectedIds.map(Number));
        allClasses.forEach(cls => {
            const label = document.createElement("label");
            label.className = "class-checkbox-item";

            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.value = String(cls.id);
            cb.checked = selectedSet.has(Number(cls.id));
            cb.addEventListener("change", updateSelectedCount);

            const span = document.createElement("span");
            span.textContent = cls.display_name || cls.name;

            label.append(cb, span);
            examClassList.appendChild(label);
        });
        updateSelectedCount();
    }

    if (examClassSelectAll) {
        examClassSelectAll.addEventListener("change", () => {
            if (!examClassList) return;
            const boxes = examClassList.querySelectorAll('input[type="checkbox"]');
            boxes.forEach(b => {
                b.checked = examClassSelectAll.checked;
            });
            updateSelectedCount();
        });
    }

    async function loadClasses() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/classes`);
            if (!res.ok) return;
            const data = await res.json();
            if (!Array.isArray(data)) return;
            allClasses = data;

            if (classFilter) {
                const prev = classFilter.value;
                const allOpt = document.createElement("option");
                allOpt.value = "";
                allOpt.textContent = "All Classes";
                classFilter.replaceChildren(allOpt);
                allClasses.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = String(c.id);
                    opt.textContent = c.display_name || c.name;
                    classFilter.appendChild(opt);
                });
                classFilter.value = prev;
            }
            renderClassCheckboxes();
        } catch (err) {
            console.warn("Could not load classes:", err);
        }
    }

    async function loadExams() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/exams`);
            if (!res.ok) throw new Error("Failed to fetch exams");
            const data = await res.json();
            if (!Array.isArray(data)) throw new Error("Invalid exams response");
            allExams = data;
            renderExams();
        } catch (err) {
            console.error("Error loading exams:", err);
            showTableMessage(examTableBody, 6, "Failed to load examinations.");
        }
    }

    function formatDateRange(start, end) {
        if (start && end) return `${start} to ${end}`;
        if (start) return start;
        if (end) return `Until ${end}`;
        return "—";
    }

    function renderExams() {
        if (!examTableBody) return;

        const term = (searchInput?.value || "").toLowerCase().trim();
        const filterClassId = classFilter?.value ? Number(classFilter.value) : null;

        const filtered = allExams.filter(ex => {
            const haystack = [ex.name, ex.term, ex.academic_year]
                .filter(Boolean)
                .join(" ")
                .toLowerCase();
            const matchesSearch = !term || haystack.includes(term);

            const classes = Array.isArray(ex.classes) ? ex.classes : [];
            const matchesClass = !filterClassId || classes.some(c => Number(c.class_id) === filterClassId);
            return matchesSearch && matchesClass;
        });

        examTableBody.replaceChildren();
        if (filtered.length === 0) {
            showTableMessage(examTableBody, 6, "No exams found matching filters.");
            return;
        }

        filtered.forEach(ex => {
            const row = document.createElement("tr");

            const nameCell = document.createElement("td");
            const nameStrong = document.createElement("strong");
            nameStrong.textContent = String(ex.name ?? "");
            nameCell.appendChild(nameStrong);

            const termCell = document.createElement("td");
            const parts = [ex.term, ex.academic_year].filter(Boolean);
            termCell.textContent = parts.length ? parts.join(" · ") : "—";

            const dateCell = document.createElement("td");
            dateCell.textContent = formatDateRange(ex.start_date, ex.end_date);

            const classesCell = document.createElement("td");
            const classes = Array.isArray(ex.classes) ? ex.classes : [];
            if (classes.length === 0) {
                classesCell.textContent = "—";
            } else {
                classes.slice(0, 4).forEach(c => {
                    const pill = document.createElement("span");
                    pill.className = "exam-class-pill";
                    pill.textContent = c.display_name || c.name;
                    classesCell.appendChild(pill);
                });
                if (classes.length > 4) {
                    const more = document.createElement("span");
                    more.className = "exam-class-pill";
                    more.textContent = `+${classes.length - 4}`;
                    classesCell.appendChild(more);
                }
            }

            const marksCell = document.createElement("td");
            marksCell.textContent = `${String(ex.default_max_marks ?? 100)} marks`;

            const actionsCell = document.createElement("td");

            const subjectsBtn = document.createElement("button");
            subjectsBtn.type = "button";
            subjectsBtn.className = "btn-secondary-sm";
            subjectsBtn.textContent = `Details (${ex.subjects_count ?? 0})`;
            subjectsBtn.addEventListener("click", () => openExamSubjectsModal(ex));

            const resultsBtn = document.createElement("button");
            resultsBtn.type = "button";
            resultsBtn.className = "btn-view-results";
            resultsBtn.textContent = "Results";
            resultsBtn.addEventListener("click", () => openResults(ex));

            const editBtn = document.createElement("button");
            editBtn.type = "button";
            editBtn.className = "btn-secondary-sm";
            editBtn.textContent = "Edit";
            editBtn.addEventListener("click", () => openEditExamModal(ex));

            const dupBtn = document.createElement("button");
            dupBtn.type = "button";
            dupBtn.className = "btn-secondary-sm";
            dupBtn.textContent = "Duplicate";
            dupBtn.addEventListener("click", () => duplicateExam(ex));

            const deleteBtn = document.createElement("button");
            deleteBtn.type = "button";
            deleteBtn.className = "delete-btn";
            deleteBtn.textContent = "Delete";
            deleteBtn.addEventListener("click", () => deleteExam(ex.id));

            actionsCell.append(subjectsBtn, resultsBtn, editBtn, dupBtn, deleteBtn);
            row.append(nameCell, termCell, dateCell, classesCell, marksCell, actionsCell);
            examTableBody.appendChild(row);
        });
    }

    function openCreateExamModal() {
        editingExam = null;
        if (examModalTitle) examModalTitle.textContent = "Create Exam";
        if (examSubmitBtn) examSubmitBtn.textContent = "Save Exam";
        if (scheduleForm) scheduleForm.reset();
        if (session) document.getElementById("examAcademicYear").value = window.schoolSession.label(session.academic_year);
        const maxInput = document.getElementById("examDefaultMaxMarks");
        if (maxInput) maxInput.value = "100";
        renderClassCheckboxes([]);
        openModal(scheduleModal);
    }

    function openEditExamModal(ex) {
        editingExam = ex;
        if (examModalTitle) examModalTitle.textContent = "Edit Exam";
        if (examSubmitBtn) examSubmitBtn.textContent = "Update Exam";
        document.getElementById("examName").value = ex.name || "";
        document.getElementById("examTerm").value = ex.term || "";
        document.getElementById("examAcademicYear").value = ex.academic_year || "";
        document.getElementById("examStartDate").value = ex.start_date || "";
        document.getElementById("examEndDate").value = ex.end_date || "";
        document.getElementById("examDefaultMaxMarks").value = String(ex.default_max_marks ?? 100);
        const classIds = (ex.classes || []).map(c => c.class_id);
        renderClassCheckboxes(classIds);
        openModal(scheduleModal);
    }

    if (openScheduleBtn) openScheduleBtn.addEventListener("click", openCreateExamModal);
    if (closeScheduleBtn) closeScheduleBtn.addEventListener("click", () => closeModal(scheduleModal));
    if (cancelScheduleBtn) cancelScheduleBtn.addEventListener("click", () => closeModal(scheduleModal));
    if (closeExamSubjectsBtn) closeExamSubjectsBtn.addEventListener("click", () => closeModal(examSubjectsModal));
    if (okExamSubjectsBtn) okExamSubjectsBtn.addEventListener("click", () => closeModal(examSubjectsModal));
    if (closeResultsBtn) closeResultsBtn.addEventListener("click", () => closeModal(resultsModal));

    if (scheduleForm) {
        scheduleForm.addEventListener("submit", async event => {
            event.preventDefault();
            if (scheduleSaving) return;
            const defaultMax = Number(document.getElementById("examDefaultMaxMarks").value);
            const selectedClassIds = Array.from(
                examClassList.querySelectorAll('input[type="checkbox"]:checked')
            ).map(cb => Number(cb.value));

            const payload = {
                name: document.getElementById("examName").value.trim(),
                term: document.getElementById("examTerm").value.trim() || null,
                academic_year: session?.academic_year || null,
                start_date: document.getElementById("examStartDate").value || null,
                end_date: document.getElementById("examEndDate").value || null,
                default_max_marks: defaultMax,
                class_ids: selectedClassIds
            };

            if (!payload.name || selectedClassIds.length === 0 || !Number.isInteger(defaultMax) || defaultMax <= 0) {
                alert("Enter an exam name, positive default max marks, and select at least one class.");
                return;
            }

            scheduleSaving = true;
            const label = examSubmitBtn?.textContent;
            if (examSubmitBtn) { examSubmitBtn.disabled = true; examSubmitBtn.textContent = "Saving…"; }
            try {
                const url = editingExam
                    ? `${window.API_BASE_URL}/exams/${editingExam.id}`
                    : `${window.API_BASE_URL}/exams`;
                const method = editingExam ? "PUT" : "POST";

                const res = await authenticatedFetch(url, {
                    method,
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                if (!res.ok) {
                    const errData = await res.json().catch(() => ({}));
                    throw new Error(errData?.detail || "Failed to save exam");
                }

                closeModal(scheduleModal);
                await loadExams();
            } catch (err) {
                console.error("Error saving exam:", err);
                alert("Error: " + err.message);
            } finally {
                scheduleSaving = false;
                if (examSubmitBtn) { examSubmitBtn.disabled = false; examSubmitBtn.textContent = label; }
            }
        });
    }

    async function openExamSubjectsModal(ex) {
        activeDetailExam = ex;
        if (examSubjectsModalTitle) examSubjectsModalTitle.textContent = `${ex.name} — Details & Subjects`;
        if (examSubjectsModalSub) {
            const meta = [ex.term, ex.academic_year, `Default Max: ${ex.default_max_marks}`].filter(Boolean);
            examSubjectsModalSub.textContent = meta.join(" · ");
        }
        if (examSubjectsGrouped) {
            examSubjectsGrouped.innerHTML = '<p class="table-loading">Loading subjects...</p>';
        }
        openModal(examSubjectsModal);

        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/exams/${ex.id}`);
            if (!res.ok) throw new Error("Failed to load exam details");
            const detail = await res.json();
            activeDetailExam = detail;

            const participatingClasses = Array.isArray(detail.classes) ? detail.classes : [];
            const participatingIds = new Set(participatingClasses.map(c => Number(c.class_id)));

            // Populate "Add Class" dropdown with classes not yet in this exam
            if (detailAddClassSelect) {
                const placeholder = document.createElement("option");
                placeholder.value = "";
                const available = allClasses.filter(c => !participatingIds.has(Number(c.id)));
                placeholder.textContent = available.length
                    ? "Add a class to this exam..."
                    : "All classes are already included";
                detailAddClassSelect.replaceChildren(placeholder);
                available.forEach(c => {
                    const opt = document.createElement("option");
                    opt.value = String(c.id);
                    opt.textContent = c.display_name || c.name;
                    detailAddClassSelect.appendChild(opt);
                });
                detailAddClassSelect.disabled = available.length === 0;
                if (detailAddClassBtn) detailAddClassBtn.disabled = available.length === 0;
            }

            const rows = Array.isArray(detail.class_subjects) ? detail.class_subjects : [];
            if (!examSubjectsGrouped) return;
            examSubjectsGrouped.replaceChildren();

            if (participatingClasses.length === 0) {
                const empty = document.createElement("p");
                empty.className = "table-loading";
                empty.textContent = "No classes added to this exam yet.";
                examSubjectsGrouped.appendChild(empty);
                return;
            }

            const byClassId = new Map();
            participatingClasses.forEach(c => byClassId.set(Number(c.class_id), { cls: c, subjects: [] }));
            rows.forEach(item => {
                const bucket = byClassId.get(Number(item.class_id));
                if (bucket) bucket.subjects.push(item);
            });

            byClassId.forEach(({ cls, subjects }) => {
                const group = document.createElement("div");
                group.className = "exam-class-group";

                const header = document.createElement("div");
                header.className = "exam-class-group-header";
                header.setAttribute("role", "button");
                header.setAttribute("aria-expanded", "false");
                const titleSpan = document.createElement("span");
                titleSpan.textContent = `▸ ${cls.display_name || cls.name}`;
                const countSpan = document.createElement("span");
                const activeCount = subjects.filter(s => s.is_active).length;
                countSpan.textContent = `${activeCount}/${subjects.length} active`;
                header.append(titleSpan, countSpan);

                const body = document.createElement("div");
                body.className = "exam-class-group-body";

                header.addEventListener("click", () => {
                    const expanded = group.classList.toggle("is-expanded");
                    header.setAttribute("aria-expanded", String(expanded));
                    titleSpan.textContent = `${expanded ? "▾" : "▸"} ${cls.display_name || cls.name}`;
                });

                group.append(header, body);

                if (subjects.length === 0) {
                    const emptyRow = document.createElement("div");
                    emptyRow.className = "exam-subject-row";
                    emptyRow.textContent = "No subjects assigned to this class yet.";
                    body.appendChild(emptyRow);
                } else {
                    subjects.forEach(item => {
                        const row = document.createElement("div");
                        row.className = `exam-subject-row${item.is_active ? "" : " is-inactive"}`;

                        const toggleLabel = document.createElement("label");
                        toggleLabel.className = "exam-subject-toggle";

                        const activeCb = document.createElement("input");
                        activeCb.type = "checkbox";
                        activeCb.checked = Boolean(item.is_active);

                        const subName = document.createElement("span");
                        subName.textContent = item.subject_code
                            ? `${item.subject_name} (${item.subject_code})`
                            : item.subject_name;
                        toggleLabel.append(activeCb, subName);

                        const marksWrap = document.createElement("div");
                        marksWrap.className = "exam-subject-marks-wrap";
                        const marksLabel = document.createElement("span");
                        marksLabel.textContent = "Max:";
                        const marksInput = document.createElement("input");
                        marksInput.type = "number";
                        marksInput.min = "1";
                        marksInput.className = "ecs-marks-input";
                        marksInput.placeholder = String(detail.default_max_marks);
                        marksInput.value = item.max_marks != null ? String(item.max_marks) : "";
                        marksWrap.append(marksLabel, marksInput);

                        async function saveEcs() {
                            const rawMarks = marksInput.value.trim();
                            const maxMarks = rawMarks ? Number(rawMarks) : null;
                            if (maxMarks !== null && (!Number.isInteger(maxMarks) || maxMarks <= 0)) {
                                alert("Max marks must be a positive whole number.");
                                return;
                            }
                            try {
                                const r = await authenticatedFetch(
                                    `${window.API_BASE_URL}/exam-class-subjects/${item.id}`,
                                    {
                                        method: "PUT",
                                        headers: { "Content-Type": "application/json" },
                                        body: JSON.stringify({ max_marks: maxMarks, is_active: activeCb.checked })
                                    }
                                );
                                if (!r.ok) throw new Error("Failed to update");
                                row.classList.toggle("is-inactive", !activeCb.checked);
                                item.is_active = activeCb.checked;
                                countSpan.textContent = `${subjects.filter(s => s.is_active).length}/${subjects.length} active`;
                                await loadExams();
                            } catch (err) {
                                alert("Error updating exam subject: " + err.message);
                            }
                        }

                        marksInput.addEventListener("change", saveEcs);
                        activeCb.addEventListener("change", saveEcs);

                        row.append(toggleLabel, marksWrap);
                        body.appendChild(row);
                    });
                }

                examSubjectsGrouped.appendChild(group);
            });
        } catch (err) {
            console.error("Error loading exam subjects:", err);
            if (examSubjectsGrouped) {
                examSubjectsGrouped.innerHTML = '<p class="table-loading">Error loading exam subjects.</p>';
            }
        }
    }

    if (detailAddClassBtn) {
        detailAddClassBtn.addEventListener("click", async () => {
            if (!activeDetailExam || !detailAddClassSelect?.value) return;
            const classId = Number(detailAddClassSelect.value);
            try {
                const res = await authenticatedFetch(
                    `${window.API_BASE_URL}/exams/${activeDetailExam.id}/classes`,
                    {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ class_ids: [classId] })
                    }
                );
                if (!res.ok) {
                    const errData = await res.json().catch(() => ({}));
                    throw new Error(errData?.detail || "Failed to add class");
                }
                await loadExams();
                await openExamSubjectsModal(activeDetailExam);
            } catch (err) {
                alert("Error adding class: " + err.message);
            }
        });
    }

    async function duplicateExam(ex) {
        if (!ex || !isPositiveId(ex.id)) return;
        const suggested = `${ex.name} (Copy)`;
        const newName = prompt("Enter a name for the duplicated exam:", suggested);
        if (newName === null) return;
        const trimmed = newName.trim();
        if (!trimmed) {
            alert("Exam name cannot be empty.");
            return;
        }
        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/exams/${ex.id}/duplicate`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ name: trimmed })
                }
            );
            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData?.detail || "Failed to duplicate exam");
            }
            closeModal(examSubjectsModal);
            await loadExams();
        } catch (err) {
            alert("Error duplicating exam: " + err.message);
        }
    }

    if (detailDuplicateExamBtn) {
        detailDuplicateExamBtn.addEventListener("click", () => {
            if (activeDetailExam) duplicateExam(activeDetailExam);
        });
    }

    async function openResults(ex = null) {
        currentResultSheet = null;
        if (resultEntryFeedback) resultEntryFeedback.textContent = "";
        if (resultCsvBar) resultCsvBar.style.display = "none";
        if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;

        if (resExamSelect) {
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = "Select Exam";
            resExamSelect.replaceChildren(placeholder);
            allExams.forEach(item => {
                const opt = document.createElement("option");
                opt.value = String(item.id);
                opt.textContent = item.term ? `${item.name} (${item.term})` : item.name;
                resExamSelect.appendChild(opt);
            });
            if (ex && isPositiveId(ex.id)) {
                resExamSelect.value = String(ex.id);
            }
        }

        openModal(resultsModal);
        await onResultExamChange();
    }

    async function onResultExamChange() {
        resultLoadVersion++;
        currentResultSheet = null;
        if (resultCsvBar) resultCsvBar.style.display = "none";
        if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;
        if (resultEntryFeedback) resultEntryFeedback.textContent = "";

        const examId = Number(resExamSelect?.value);
        if (!isPositiveId(examId)) {
            if (resClassSelect) {
                resClassSelect.innerHTML = '<option value="">Select exam first...</option>';
                resClassSelect.disabled = true;
            }
            if (resSubjectSelect) {
                resSubjectSelect.innerHTML = '<option value="">Select class first...</option>';
                resSubjectSelect.disabled = true;
            }
            showTableMessage(resultsTableBody, 5, "Select an exam, class, and subject to load students.");
            return;
        }

        const examObj = allExams.find(e => Number(e.id) === examId);
        const classes = Array.isArray(examObj?.classes) ? examObj.classes : [];
        if (resClassSelect) {
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = classes.length ? "Select Class" : "No classes in this exam";
            resClassSelect.replaceChildren(placeholder);
            classes.forEach(c => {
                const opt = document.createElement("option");
                opt.value = String(c.class_id);
                opt.textContent = c.display_name || c.name;
                resClassSelect.appendChild(opt);
            });
            resClassSelect.disabled = classes.length === 0;
        }
        if (resSubjectSelect) {
            resSubjectSelect.innerHTML = '<option value="">Select class first...</option>';
            resSubjectSelect.disabled = true;
        }
        showTableMessage(resultsTableBody, 5, "Select a class and active subject.");
    }

    async function onResultClassChange() {
        const version = ++resultLoadVersion;
        if (resSubjectSelect) {
            resSubjectSelect.replaceChildren();
            resSubjectSelect.disabled = true;
        }
        currentResultSheet = null;
        if (resultCsvBar) resultCsvBar.style.display = "none";
        if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;
        if (resultEntryFeedback) resultEntryFeedback.textContent = "";

        const examId = Number(resExamSelect?.value);
        const classId = Number(resClassSelect?.value);
        if (!isPositiveId(examId) || !isPositiveId(classId)) {
            if (resSubjectSelect) {
                resSubjectSelect.innerHTML = '<option value="">Select class first...</option>';
                resSubjectSelect.disabled = true;
            }
            showTableMessage(resultsTableBody, 5, "Select a class and active subject.");
            return;
        }

        try {
            // Only returns active subjects (is_active = TRUE)
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/exams/${examId}/class-subjects?class_id=${classId}`
            );
            const activeSubjects = res.ok ? await res.json() : [];
            if (version !== resultLoadVersion) return;
            if (resSubjectSelect) {
                const placeholder = document.createElement("option");
                placeholder.value = "";
                placeholder.textContent = activeSubjects.length
                    ? "Select Subject"
                    : "No active subjects for this class";
                resSubjectSelect.replaceChildren(placeholder);
                activeSubjects.forEach(s => {
                    const opt = document.createElement("option");
                    opt.value = String(s.class_subject_id);
                    opt.textContent = `${s.subject_name} (Max: ${s.effective_max_marks})`;
                    resSubjectSelect.appendChild(opt);
                });
                resSubjectSelect.disabled = activeSubjects.length === 0;
            }
            showTableMessage(resultsTableBody, 5, "Select an active subject to load students.");
        } catch (err) {
            if (version !== resultLoadVersion) return;
            console.error("Failed to load active subjects:", err);
            showTableMessage(resultsTableBody, 5, "Error loading active subjects.");
        }
    }

    async function loadResultSheet() {
        const version = ++resultLoadVersion;
        currentResultSheet = null;
        if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;
        if (resultCsvBar) resultCsvBar.style.display = "none";
        const examId = Number(resExamSelect?.value);
        const classId = Number(resClassSelect?.value);
        const classSubjectId = Number(resSubjectSelect?.value);

        if (!isPositiveId(examId) || !isPositiveId(classId) || !isPositiveId(classSubjectId)) {
            currentResultSheet = null;
            if (resultCsvBar) resultCsvBar.style.display = "none";
            if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;
            return;
        }

        showTableMessage(resultsTableBody, 5, "Loading students...");
        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/exams/${examId}/result-sheet?class_id=${classId}&class_subject_id=${classSubjectId}`
            );
            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData?.detail || "Failed to load result sheet");
            }
            const sheet = await res.json();
            if (version !== resultLoadVersion) return;
            currentResultSheet = sheet;

            if (resultSheetMaxBadge) resultSheetMaxBadge.textContent = `Max Marks: ${sheet.max_marks}`;
            if (resultCsvBar) resultCsvBar.style.display = "flex";

            const students = Array.isArray(sheet.students) ? sheet.students : [];
            if (students.length === 0) {
                showTableMessage(resultsTableBody, 5, `No students found in ${sheet.class_display_name || sheet.class_name}.`);
                if (saveResultBatchBtn) saveResultBatchBtn.disabled = true;
                return;
            }

            resultsTableBody.replaceChildren();
            students.forEach(st => {
                const tr = document.createElement("tr");

                const idTd = document.createElement("td");
                idTd.textContent = `#${st.student_id}`;

                const admTd = document.createElement("td");
                admTd.textContent = st.admission_no || "—";

                const nameTd = document.createElement("td");
                const strong = document.createElement("strong");
                strong.textContent = st.student_name;
                nameTd.appendChild(strong);

                const secTd = document.createElement("td");
                secTd.textContent = st.section || "—";

                const marksTd = document.createElement("td");
                const input = document.createElement("input");
                input.type = "number";
                input.min = "0";
                input.max = String(sheet.max_marks);
                input.step = "1";
                input.className = "result-marks-input";
                input.dataset.studentId = String(st.student_id);
                input.dataset.admissionNo = st.admission_no || "";
                input.placeholder = `0-${sheet.max_marks}`;
                if (st.marks_obtained !== null && st.marks_obtained !== undefined) {
                    input.value = String(st.marks_obtained);
                }

                input.addEventListener("input", () => validateResultInput(input, sheet.max_marks));
                marksTd.appendChild(input);

                tr.append(idTd, admTd, nameTd, secTd, marksTd);
                resultsTableBody.appendChild(tr);
            });

            if (saveResultBatchBtn) saveResultBatchBtn.disabled = false;
        } catch (err) {
            if (version !== resultLoadVersion) return;
            console.error("Error loading result sheet:", err);
            showTableMessage(resultsTableBody, 5, err.message || "Error loading students.");
        }
    }

    function validateResultInput(input, maxMarks) {
        const raw = input.value.trim();
        if (raw === "") {
            input.classList.remove("is-invalid");
            return true;
        }
        const val = Number(raw);
        const valid = Number.isInteger(val) && val >= 0 && val <= maxMarks;
        input.classList.toggle("is-invalid", !valid);
        return valid;
    }

    if (saveResultBatchBtn) {
        saveResultBatchBtn.addEventListener("click", async () => {
            if (resultSaving || !currentResultSheet || !resultsTableBody) return;
            const maxMarks = Number(currentResultSheet.max_marks);
            const inputs = Array.from(resultsTableBody.querySelectorAll("input.result-marks-input"));

            const entries = [];
            for (const inp of inputs) {
                const raw = inp.value.trim();
                if (raw === "") continue;
                if (!validateResultInput(inp, maxMarks)) {
                    alert(`Marks must be whole numbers between 0 and ${maxMarks}.`);
                    inp.focus();
                    return;
                }
                entries.push({
                    student_id: Number(inp.dataset.studentId),
                    marks_obtained: Number(raw)
                });
            }

            if (entries.length === 0) {
                alert("Enter marks for at least one student before saving.");
                return;
            }

            const submittedVersion = resultLoadVersion;
            resultSaving = true;
            const label = saveResultBatchBtn.textContent;
            saveResultBatchBtn.disabled = true;
            saveResultBatchBtn.textContent = "Saving…";
            let saved = false;
            try {
                const res = await authenticatedFetch(
                    `${window.API_BASE_URL}/exams/${currentResultSheet.exam_id}/results/batch`,
                    {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            class_subject_id: currentResultSheet.class_subject_id,
                            entries
                        })
                    }
                );
                if (!res.ok) {
                    const errData = await res.json().catch(() => ({}));
                    throw new Error(errData?.detail || "Failed to save marks");
                }
                const data = await res.json();
                saved = true;
                if (submittedVersion !== resultLoadVersion) return;
                if (resultEntryFeedback) {
                    resultEntryFeedback.textContent = `Saved ${data.saved_count} mark(s) (Max Marks: ${data.max_marks}).`;
                }
                await loadResultSheet();
            } catch (err) {
                alert("Error saving marks: " + err.message);
            } finally {
                resultSaving = false;
                if (!saved && submittedVersion === resultLoadVersion) saveResultBatchBtn.disabled = false;
                saveResultBatchBtn.textContent = label;
            }
        });
    }

    if (downloadResultCsvBtn) {
        downloadResultCsvBtn.addEventListener("click", () => {
            if (!currentResultSheet) return;
            const lines = ["student_id,admission_no,student_name,marks_obtained"];
            (currentResultSheet.students || []).forEach(st => {
                const safeName = `"${String(st.student_name || "").replace(/"/g, '""')}"`;
                const adm = `"${String(st.admission_no || "").replace(/"/g, '""')}"`;
                const marks = st.marks_obtained !== null && st.marks_obtained !== undefined ? st.marks_obtained : "";
                lines.push(`${st.student_id},${adm},${safeName},${marks}`);
            });
            const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = `results_${currentResultSheet.exam_id}_class_${currentResultSheet.class_name}_${currentResultSheet.subject_code || "sub"}.csv`;
            a.click();
            URL.revokeObjectURL(url);
        });
    }

    if (importResultCsvInput) {
        importResultCsvInput.addEventListener("change", async event => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (!file || !currentResultSheet || !resultsTableBody) return;

            const text = await file.text();
            const rows = text.split(/\r?\n/).map(r => r.trim()).filter(Boolean);
            if (rows.length < 2) {
                alert("CSV must include a header row and at least one student row.");
                return;
            }

            const header = rows[0].split(",").map(h => h.trim().toLowerCase().replace(/^"|"$/g, ""));
            const sidIdx = header.indexOf("student_id");
            const admIdx = header.indexOf("admission_no");
            const marksIdx = header.indexOf("marks_obtained");
            if (marksIdx === -1 || (sidIdx === -1 && admIdx === -1)) {
                alert("CSV header must contain 'marks_obtained' and either 'student_id' or 'admission_no'.");
                return;
            }

            const inputs = Array.from(resultsTableBody.querySelectorAll("input.result-marks-input"));
            const bySid = new Map(inputs.map(i => [i.dataset.studentId, i]));
            const byAdm = new Map(
                inputs.filter(i => i.dataset.admissionNo).map(i => [i.dataset.admissionNo.toLowerCase(), i])
            );

            let applied = 0;
            let skipped = 0;
            const maxMarks = Number(currentResultSheet.max_marks);

            for (let i = 1; i < rows.length; i++) {
                const cols = rows[i].split(",").map(c => c.trim().replace(/^"|"$/g, ""));
                const rawMarks = cols[marksIdx];
                if (rawMarks === undefined || rawMarks === "") continue;

                const targetInput =
                    (sidIdx !== -1 && bySid.get(cols[sidIdx])) ||
                    (admIdx !== -1 && byAdm.get((cols[admIdx] || "").toLowerCase()));

                if (!targetInput) {
                    skipped++;
                    continue;
                }
                const num = Number(rawMarks);
                if (!Number.isInteger(num) || num < 0 || num > maxMarks) {
                    skipped++;
                    continue;
                }
                targetInput.value = String(num);
                validateResultInput(targetInput, maxMarks);
                applied++;
            }

            if (resultEntryFeedback) {
                resultEntryFeedback.textContent = `CSV imported: ${applied} mark(s) populated, ${skipped} row(s) skipped. Click "Save All Marks" to commit.`;
            }
        });
    }

    if (openResultEntryBtn) openResultEntryBtn.addEventListener("click", () => openResults(null));
    if (cancelResultsModalBtn) cancelResultsModalBtn.addEventListener("click", () => closeModal(resultsModal));
    if (resExamSelect) resExamSelect.addEventListener("change", onResultExamChange);
    if (resClassSelect) resClassSelect.addEventListener("change", onResultClassChange);
    if (resSubjectSelect) resSubjectSelect.addEventListener("change", loadResultSheet);

    // ── Student Exam Report Modal ─────────────────────────────────────────
    function openStudentReportModal() {
        if (repSummaryBar) repSummaryBar.style.display = "none";
        if (repExamSelect) {
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = "Select Exam";
            repExamSelect.replaceChildren(placeholder);
            allExams.forEach(item => {
                const opt = document.createElement("option");
                opt.value = String(item.id);
                opt.textContent = item.term ? `${item.name} (${item.term})` : item.name;
                repExamSelect.appendChild(opt);
            });
        }
        if (repClassSelect) {
            repClassSelect.innerHTML = '<option value="">Select exam first...</option>';
            repClassSelect.disabled = true;
        }
        if (repStudentSelect) {
            repStudentSelect.innerHTML = '<option value="">Select class first...</option>';
            repStudentSelect.disabled = true;
        }
        showTableMessage(repTableBody, 4, "Select an exam, class, and student to view report.");
        openModal(studentReportModal);
    }

    async function onReportExamChange() {
        if (repSummaryBar) repSummaryBar.style.display = "none";
        const examId = Number(repExamSelect?.value);
        if (!isPositiveId(examId)) {
            if (repClassSelect) {
                repClassSelect.innerHTML = '<option value="">Select exam first...</option>';
                repClassSelect.disabled = true;
            }
            if (repStudentSelect) {
                repStudentSelect.innerHTML = '<option value="">Select class first...</option>';
                repStudentSelect.disabled = true;
            }
            return;
        }

        const examObj = allExams.find(e => Number(e.id) === examId);
        const classes = Array.isArray(examObj?.classes) ? examObj.classes : [];
        if (repClassSelect) {
            const placeholder = document.createElement("option");
            placeholder.value = "";
            placeholder.textContent = classes.length ? "Select Class" : "No classes in this exam";
            repClassSelect.replaceChildren(placeholder);
            classes.forEach(c => {
                const opt = document.createElement("option");
                opt.value = String(c.name);
                opt.textContent = c.display_name || c.name;
                repClassSelect.appendChild(opt);
            });
            repClassSelect.disabled = classes.length === 0;
        }
        if (repStudentSelect) {
            repStudentSelect.innerHTML = '<option value="">Select class first...</option>';
            repStudentSelect.disabled = true;
        }
    }

    async function onReportClassChange() {
        if (repSummaryBar) repSummaryBar.style.display = "none";
        const className = repClassSelect?.value;
        if (!className) {
            if (repStudentSelect) {
                repStudentSelect.innerHTML = '<option value="">Select class first...</option>';
                repStudentSelect.disabled = true;
            }
            return;
        }
        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/students?class_name=${encodeURIComponent(className)}`
            );
            const students = res.ok ? await res.json() : [];
            if (repStudentSelect) {
                const placeholder = document.createElement("option");
                placeholder.value = "";
                placeholder.textContent = students.length ? "Select Student" : "No students in this class";
                repStudentSelect.replaceChildren(placeholder);
                students.forEach(st => {
                    const opt = document.createElement("option");
                    opt.value = String(st.student_id);
                    opt.textContent = `${st.full_name} (#${st.student_id})`;
                    repStudentSelect.appendChild(opt);
                });
                repStudentSelect.disabled = students.length === 0;
            }
        } catch (err) {
            console.error("Failed to load students for report:", err);
        }
    }

    async function loadStudentReport() {
        const examId = Number(repExamSelect?.value);
        const studentId = Number(repStudentSelect?.value);
        if (!isPositiveId(examId) || !isPositiveId(studentId)) return;

        showTableMessage(repTableBody, 4, "Loading report...");
        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/exams/${examId}/students/${studentId}/report`
            );
            if (!res.ok) throw new Error("Failed to load student report");
            const report = await res.json();

            const subjects = Array.isArray(report.subjects) ? report.subjects : [];
            if (repSummaryBar) repSummaryBar.style.display = "flex";
            if (repSubjectsCount) repSubjectsCount.textContent = String(subjects.length);
            if (repTotalMarks) repTotalMarks.textContent = `${report.total_obtained} / ${report.total_max_marks}`;
            if (repPercentage) repPercentage.textContent = `${report.percentage}%`;

            if (subjects.length === 0) {
                showTableMessage(repTableBody, 4, "No marks recorded for this student in this exam yet.");
                return;
            }

            repTableBody.replaceChildren();
            subjects.forEach(sub => {
                const tr = document.createElement("tr");
                const codeTd = document.createElement("td");
                codeTd.textContent = sub.subject_code || "—";
                const nameTd = document.createElement("td");
                const strong = document.createElement("strong");
                strong.textContent = sub.subject_name;
                nameTd.appendChild(strong);
                const marksTd = document.createElement("td");
                marksTd.textContent = String(sub.marks_obtained);
                const maxTd = document.createElement("td");
                maxTd.textContent = String(sub.max_marks);
                tr.append(codeTd, nameTd, marksTd, maxTd);
                repTableBody.appendChild(tr);
            });
        } catch (err) {
            console.error("Error loading student report:", err);
            showTableMessage(repTableBody, 4, "Error loading student report.");
        }
    }

    if (openStudentReportBtn) openStudentReportBtn.addEventListener("click", openStudentReportModal);
    if (closeStudentReportBtn) closeStudentReportBtn.addEventListener("click", () => closeModal(studentReportModal));
    if (okStudentReportBtn) okStudentReportBtn.addEventListener("click", () => closeModal(studentReportModal));
    if (repExamSelect) repExamSelect.addEventListener("change", onReportExamChange);
    if (repClassSelect) repClassSelect.addEventListener("change", onReportClassChange);
    if (repStudentSelect) repStudentSelect.addEventListener("change", loadStudentReport);

    async function deleteExam(id) {
        const examId = Number(id);
        if (!isPositiveId(examId)) return;
        if (!confirm("Are you sure you want to delete this exam?")) return;

        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/exams/${examId}`, {
                method: "DELETE"
            });
            if (!res.ok) {
                const data = await res.json().catch(() => ({}));
                throw new Error(data?.detail || "Failed to delete exam");
            }
            await loadExams();
        } catch (err) {
            console.error("Error deleting exam:", err);
            alert("Error: " + err.message);
        }
    }

    if (searchInput) searchInput.addEventListener("input", renderExams);
    if (classFilter) classFilter.addEventListener("change", renderExams);

    loadClasses();
    loadExams();
});
