
document.addEventListener("DOMContentLoaded", () => {
    // Validate the class requested through the URL.
    const allowedClasses = [
        "Kids Care", "Nursery", "LKG", "UKG",
        "Class 1", "Class 2", "Class 3", "Class 4",
        "Class 5", "Class 6", "Class 7", "Class 8",
        "Class 9", "Class 10", "Class 11", "Class 12"
    ];

    const params = new URLSearchParams(window.location.search);
    const requestedClass = params.get("class");
    const selectedClass = requestedClass || "Class";

    const classTitle = document.getElementById("classTitle");
    const breadcrumbClass = document.getElementById("breadcrumbClass");
    const classCategory = document.getElementById("classCategory");
    const studentsBody = document.getElementById("classStudentsBody");
    const rosterSubtitle = document.getElementById("studentRosterSubtitle");
    const sectionsBody = document.getElementById("sectionsTableBody");

    // Only allow known class names from the application.
    if (requestedClass && !allowedClasses.includes(requestedClass)) {
        if (classTitle) classTitle.textContent = "Invalid class";
        if (breadcrumbClass) breadcrumbClass.textContent = "Invalid class";
        if (classCategory) classCategory.textContent = "Invalid class selection";
        document.title = "Invalid Class | Class Details";

        if (studentsBody) {
            showTableMessage(studentsBody, 4, "Invalid class selection.");
        }
        if (sectionsBody) {
            showTableMessage(sectionsBody, 4, "Invalid class selection.");
        }

        console.warn("Rejected an unknown class parameter.");
        return;
    }

    const categoryByClass = {
        "Kids Care": "Kids Care",
        "Nursery": "Nursery Class",
        "LKG": "Lower Kindergarten",
        "UKG": "Upper Kindergarten",
        "Class 1": "Primary",
        "Class 2": "Primary",
        "Class 3": "Primary",
        "Class 4": "Primary",
        "Class 5": "Primary",
        "Class 6": "Middle School",
        "Class 7": "Middle School",
        "Class 8": "Middle School",
        "Class 9": "Secondary",
        "Class 10": "Secondary",
        "Class 11": "Secondary",
        "Class 12": "Secondary"
    };

    const classValueMap = {
        "Kids Care": "KIDSCARE",
        "Nursery": "NUR",
        "LKG": "LKG",
        "UKG": "UKG",
        "Class 1": "1",
        "Class 2": "2",
        "Class 3": "3",
        "Class 4": "4",
        "Class 5": "5",
        "Class 6": "6",
        "Class 7": "7",
        "Class 8": "8",
        "Class 9": "9",
        "Class 10": "10",
        "Class 11": "11",
        "Class 12": "12"
    };

    if (classTitle) classTitle.textContent = selectedClass;
    if (breadcrumbClass) breadcrumbClass.textContent = selectedClass;

    if (classCategory) {
        classCategory.textContent =
            categoryByClass[selectedClass] ||
            "Class information and academic overview";
    }

    document.title = `${selectedClass} | Class Details`;

    const selectedClassValue = classValueMap[selectedClass] || selectedClass;

    if (!studentsBody || !rosterSubtitle || !sectionsBody) {
        console.error("Student roster elements were not found in HTML.");
        return;
    }

    rosterSubtitle.textContent = `Students enrolled in ${selectedClass}`;

    const apiBase = window.API_BASE_URL;
    if (typeof apiBase !== "string" || !apiBase.trim()) {
        console.error("API_BASE_URL is not configured.");
        showTableMessage(studentsBody, 4, "Backend configuration is missing.");
        showTableMessage(sectionsBody, 4, "Backend configuration is missing.");
        return;
    }

    function showTableMessage(tbody, colspan, message, rowClass = "") {
        if (!tbody) return;

        const row = document.createElement("tr");
        if (rowClass) row.className = rowClass;

        const cell = document.createElement("td");
        cell.colSpan = colspan;
        cell.textContent = message;

        row.appendChild(cell);
        tbody.replaceChildren(row);
    }

    function createCell(row, value) {
        const cell = row.insertCell();
        cell.textContent = String(value ?? "");
        return cell;
    }

    function isPositiveId(value) {
        const id = Number(value);
        return Number.isSafeInteger(id) && id > 0;
    }

    async function getSectionTeacher(section) {
        try {
            const response = await authenticatedFetch(
                `${apiBase}/timetable?class_name=${encodeURIComponent(selectedClassValue)}&section=${encodeURIComponent(section)}`
            );

            if (!response.ok) return "Not assigned";

            const slots = await response.json();
            if (!Array.isArray(slots)) return "Not assigned";

            const teacher = slots.find(
                slot => typeof slot.teacher_name === "string" &&
                    slot.teacher_name.trim()
            )?.teacher_name;

            return teacher || "Not assigned";
        } catch (error) {
            console.warn("Could not load section teacher:", error);
            return "Not assigned";
        }
    }

    async function updateClassAttendance(students) {
        const presentEl = document.getElementById("attPresentCount");
        const absentEl = document.getElementById("attAbsentCount");
        const noteEl = document.getElementById("attNote");

        if (!presentEl || !absentEl) return;

        if (!students || students.length === 0) {
            presentEl.textContent = "0";
            absentEl.textContent = "0";
            if (noteEl) noteEl.textContent = "No students enrolled";
            return;
        }

        // Use the local calendar date rather than UTC's date.
        const now = new Date();
        const today = [
            now.getFullYear(),
            String(now.getMonth() + 1).padStart(2, "0"),
            String(now.getDate()).padStart(2, "0")
        ].join("-");

        try {
            const response = await authenticatedFetch(
                `${apiBase}/attendance?date_val=${encodeURIComponent(today)}&class_name=${encodeURIComponent(selectedClassValue)}`
            );

            const attendanceMap = new Map();

            if (response.ok) {
                const records = await response.json();

                if (Array.isArray(records)) {
                    records.forEach(record => {
                        if (record.student_id != null) {
                            attendanceMap.set(
                                String(record.student_id),
                                record.status
                            );
                        }
                    });
                }
            }

            let presentCount = 0;
            let absentCount = 0;
            let notMarkedCount = 0;

            students.forEach(student => {
                const studentId = student.student_id ?? student.id;
                const status = attendanceMap.get(String(studentId));

                if (status === "Present") {
                    presentCount++;
                } else if (status === "Absent") {
                    absentCount++;
                } else {
                    notMarkedCount++;
                }
            });

            presentEl.textContent = String(presentCount);
            absentEl.textContent = String(absentCount);

            if (noteEl) {
                noteEl.textContent = notMarkedCount > 0
                    ? `${notMarkedCount} student${notMarkedCount === 1 ? "" : "s"} N/A (unmarked)`
                    : "All attendance marked for today";
            }
        } catch (error) {
            console.warn("Could not load class attendance:", error);
            presentEl.textContent = "0";
            absentEl.textContent = "0";
            if (noteEl) noteEl.textContent = `${students.length} students N/A`;
        }
    }

    let currentClassObj = null;
    let allClassesCache = [];
    let allSubjectsCache = [];
    let allTeachersCache = [];
    let classSubjectsList = [];
    let editingAssignment = null;

    function showClassFeedback(msg, isError = false) {
        const el = document.getElementById("classSubjectsFeedback");
        if (!el) return;
        el.textContent = msg;
        el.classList.toggle("is-error", isError);
        el.style.display = "block";
    }

    function showCdError(elId, msg) {
        const el = document.getElementById(elId);
        if (!el) return;
        el.textContent = msg;
        el.style.display = "block";
    }

    function clearCdError(elId) {
        const el = document.getElementById(elId);
        if (!el) return;
        el.textContent = "";
        el.style.display = "none";
    }

    function populateTeacherSelect(selectEl) {
        if (!selectEl) return;
        const first = document.createElement("option");
        first.value = "";
        first.textContent = "Unassigned";
        selectEl.replaceChildren(first);
        allTeachersCache.forEach(t => {
            const opt = document.createElement("option");
            opt.value = String(t.teacher_id);
            opt.textContent = t.full_name || `Teacher #${t.teacher_id}`;
            selectEl.appendChild(opt);
        });
    }

    async function loadClassMetaCaches() {
        try {
            const [clsRes, subRes, tchRes] = await Promise.all([
                authenticatedFetch(`${apiBase}/classes`),
                authenticatedFetch(`${apiBase}/subjects`),
                authenticatedFetch(`${apiBase}/teachers`),
            ]);
            if (clsRes.ok) {
                const clsData = await clsRes.json();
                if (Array.isArray(clsData)) {
                    allClassesCache = clsData;
                    const targetVal = selectedClassValue.trim().toLowerCase();
                    const targetDisp = selectedClass.trim().toLowerCase();
                    currentClassObj = allClassesCache.find(c =>
                        String(c.name ?? "").trim().toLowerCase() === targetVal ||
                        String(c.display_name ?? "").trim().toLowerCase() === targetDisp
                    ) || null;
                }
            }
            if (subRes.ok) {
                const subData = await subRes.json();
                if (Array.isArray(subData)) allSubjectsCache = subData;
            }
            if (tchRes.ok) {
                const tchData = await tchRes.json();
                if (Array.isArray(tchData)) allTeachersCache = tchData;
            }
        } catch (err) {
            console.warn("Could not load class/subject/teacher metadata:", err);
        }
    }

    function renderClassSubjectsTable(matchedSubjects) {
        const tbody = document.getElementById("classSubjectsTableBody");
        if (!tbody) return;

        tbody.replaceChildren();
        if (!matchedSubjects.length) {
            showTableMessage(tbody, 5, `No subjects assigned to ${selectedClass} yet.`);
            return;
        }

        matchedSubjects.forEach(item => {
            const tr = document.createElement("tr");

            const tdCode = document.createElement("td");
            const badge = document.createElement("span");
            badge.className = "cd-code-badge";
            badge.textContent = String(item.subject_code || "—");
            tdCode.appendChild(badge);

            const tdName = document.createElement("td");
            const strong = document.createElement("strong");
            strong.textContent = String(item.subject_name ?? "");
            tdName.appendChild(strong);

            const tdTeacher = document.createElement("td");
            tdTeacher.textContent = item.teacher_name || "Unassigned";

            const tdPeriods = document.createElement("td");
            tdPeriods.textContent = item.periods_per_week ? `${item.periods_per_week} / wk` : "—";

            const tdActions = document.createElement("td");
            const actionsWrap = document.createElement("div");
            actionsWrap.className = "cd-row-actions";

            const editBtn = document.createElement("button");
            editBtn.type = "button";
            editBtn.className = "cd-edit-btn";
            editBtn.textContent = "Edit";
            editBtn.addEventListener("click", () => openEditClassSubjectModal(item));

            const removeBtn = document.createElement("button");
            removeBtn.type = "button";
            removeBtn.className = "cd-remove-btn";
            removeBtn.textContent = "Remove";
            removeBtn.addEventListener("click", () => removeClassSubject(item));

            actionsWrap.append(editBtn, removeBtn);
            tdActions.appendChild(actionsWrap);

            tr.append(tdCode, tdName, tdTeacher, tdPeriods, tdActions);
            tbody.appendChild(tr);
        });
    }

    async function updateClassSubjects() {
        const countEl = document.getElementById("subjectsCount");
        const listEl = document.getElementById("subjectsTooltipList");
        const noteEl = document.getElementById("subjectsNote");

        if (!countEl || !listEl) return;

        try {
            if (!currentClassObj) {
                await loadClassMetaCaches();
            }
            if (!currentClassObj) {
                throw new Error("Class not found in system");
            }

            const response = await authenticatedFetch(`${apiBase}/classes/${currentClassObj.id}/subjects`);
            if (!response.ok) throw new Error("Failed to load subjects");

            const matchedSubjects = await response.json();
            if (!Array.isArray(matchedSubjects)) {
                throw new Error("Invalid subjects response");
            }

            classSubjectsList = matchedSubjects;
            countEl.textContent = String(matchedSubjects.length);

            if (noteEl) {
                noteEl.textContent = matchedSubjects.length === 1
                    ? "1 subject taught in this class"
                    : `${matchedSubjects.length} subjects taught in this class`;
            }

            listEl.replaceChildren();

            if (matchedSubjects.length === 0) {
                const item = document.createElement("li");
                item.className = "tooltip-empty";
                item.textContent = `No subjects assigned to ${selectedClass}`;
                listEl.appendChild(item);
            } else {
                matchedSubjects.forEach(subject => {
                    const item = document.createElement("li");
                    item.className = "subjects-tooltip-item";

                    const name = document.createElement("span");
                    name.className = "tooltip-subject-name";
                    name.textContent = String(subject.subject_name ?? "");
                    name.title = String(subject.subject_name ?? "");

                    const code = document.createElement("span");
                    code.className = "tooltip-subject-code";
                    code.textContent = String(subject.subject_code || "—");

                    item.append(name, code);
                    listEl.appendChild(item);
                });
            }

            renderClassSubjectsTable(matchedSubjects);
        } catch (error) {
            console.warn("Could not load subjects for class:", error);
            countEl.textContent = "0";

            const item = document.createElement("li");
            item.className = "tooltip-empty";
            item.textContent = "Unable to load subjects";
            listEl.replaceChildren(item);

            const tbody = document.getElementById("classSubjectsTableBody");
            if (tbody) showTableMessage(tbody, 5, "Unable to load class subjects.");
        }
    }

    // ── Class Subjects Modals & Actions ───────────────────────────────────
    const addCsModal = document.getElementById("addClassSubjectModal");
    const addCsForm = document.getElementById("addClassSubjectForm");
    const editCsModal = document.getElementById("editClassSubjectModal");
    const editCsForm = document.getElementById("editClassSubjectForm");
    const copyModal = document.getElementById("copySubjectsModal");
    const copyForm = document.getElementById("copySubjectsForm");

    async function openAddClassSubjectModal() {
        await loadClassMetaCaches();
        if (addCsForm) addCsForm.reset();
        clearCdError("addClassSubjectError");

        const existingGroup = document.getElementById("existingSubjectGroup");
        const newGroup = document.getElementById("newSubjectGroup");
        if (existingGroup) existingGroup.style.display = "flex";
        if (newGroup) newGroup.style.display = "none";

        const subSelect = document.getElementById("csExistingSubject");
        if (subSelect) {
            const assignedIds = new Set(classSubjectsList.map(s => Number(s.subject_id)));
            const first = document.createElement("option");
            first.value = "";
            first.textContent = "Select a subject...";
            subSelect.replaceChildren(first);

            allSubjectsCache.forEach(s => {
                const opt = document.createElement("option");
                opt.value = String(s.id);
                const already = assignedIds.has(Number(s.id));
                opt.textContent = `${s.name} (${s.code})${already ? " — Already assigned" : ""}`;
                if (already) opt.disabled = true;
                subSelect.appendChild(opt);
            });
        }
        populateTeacherSelect(document.getElementById("csAddTeacher"));
        if (addCsModal) addCsModal.style.display = "flex";
    }

    function openEditClassSubjectModal(item) {
        editingAssignment = item;
        clearCdError("editClassSubjectError");
        const titleEl = document.getElementById("editClassSubjectTitle");
        if (titleEl) titleEl.textContent = `Edit ${item.subject_name} (${item.subject_code})`;

        const tchEl = document.getElementById("csEditTeacher");
        populateTeacherSelect(tchEl);
        if (tchEl) tchEl.value = item.teacher_id ? String(item.teacher_id) : "";

        const perEl = document.getElementById("csEditPeriods");
        if (perEl) perEl.value = item.periods_per_week ? String(item.periods_per_week) : "";

        const notesEl = document.getElementById("csEditNotes");
        if (notesEl) notesEl.value = item.notes || "";

        if (editCsModal) editCsModal.style.display = "flex";
    }

    async function openCopySubjectsModal() {
        await loadClassMetaCaches();
        if (copyForm) copyForm.reset();
        clearCdError("copySubjectsError");

        const srcSelect = document.getElementById("copySourceClass");
        if (srcSelect) {
            const first = document.createElement("option");
            first.value = "";
            first.textContent = "Select source class...";
            srcSelect.replaceChildren(first);
            allClassesCache.forEach(c => {
                if (currentClassObj && Number(c.id) === Number(currentClassObj.id)) return;
                const opt = document.createElement("option");
                opt.value = String(c.id);
                opt.textContent = `${c.display_name || c.name} (${c.subject_count || 0} subjects)`;
                srcSelect.appendChild(opt);
            });
        }
        if (copyModal) copyModal.style.display = "flex";
    }

    async function removeClassSubject(item) {
        if (!confirm(`Remove "${item.subject_name}" from ${selectedClass}?`)) return;
        try {
            const res = await authenticatedFetch(`${apiBase}/class-subjects/${item.id}`, {
                method: "DELETE",
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                showClassFeedback(data?.detail || "Failed to remove subject from class.", true);
                return;
            }
            showClassFeedback(`Removed "${item.subject_name}" from ${selectedClass}.`);
            await updateClassSubjects();
        } catch (err) {
            showClassFeedback("Network error while removing subject.", true);
        }
    }

    document.querySelectorAll('input[name="addSubMode"]').forEach(radio => {
        radio.addEventListener("change", () => {
            const isNew = radio.value === "new" && radio.checked;
            const existingGroup = document.getElementById("existingSubjectGroup");
            const newGroup = document.getElementById("newSubjectGroup");
            if (existingGroup) existingGroup.style.display = isNew ? "none" : "flex";
            if (newGroup) newGroup.style.display = isNew ? "block" : "none";
        });
    });

    const openAddCsBtn = document.getElementById("openAddClassSubjectBtn");
    const closeAddCsBtn = document.getElementById("closeAddClassSubjectBtn");
    const cancelAddCsBtn = document.getElementById("cancelAddClassSubjectBtn");
    if (openAddCsBtn) openAddCsBtn.addEventListener("click", openAddClassSubjectModal);
    if (closeAddCsBtn) closeAddCsBtn.addEventListener("click", () => { if (addCsModal) addCsModal.style.display = "none"; });
    if (cancelAddCsBtn) cancelAddCsBtn.addEventListener("click", () => { if (addCsModal) addCsModal.style.display = "none"; });

    const closeEditCsBtn = document.getElementById("closeEditClassSubjectBtn");
    const cancelEditCsBtn = document.getElementById("cancelEditClassSubjectBtn");
    if (closeEditCsBtn) closeEditCsBtn.addEventListener("click", () => { if (editCsModal) editCsModal.style.display = "none"; });
    if (cancelEditCsBtn) cancelEditCsBtn.addEventListener("click", () => { if (editCsModal) editCsModal.style.display = "none"; });

    const openCopyBtn = document.getElementById("openCopySubjectsBtn");
    const closeCopyBtn = document.getElementById("closeCopySubjectsBtn");
    const cancelCopyBtn = document.getElementById("cancelCopySubjectsBtn");
    if (openCopyBtn) openCopyBtn.addEventListener("click", openCopySubjectsModal);
    if (closeCopyBtn) closeCopyBtn.addEventListener("click", () => { if (copyModal) copyModal.style.display = "none"; });
    if (cancelCopyBtn) cancelCopyBtn.addEventListener("click", () => { if (copyModal) copyModal.style.display = "none"; });

    if (addCsForm) {
        addCsForm.addEventListener("submit", async e => {
            e.preventDefault();
            clearCdError("addClassSubjectError");
            if (!currentClassObj) {
                showCdError("addClassSubjectError", "Class could not be resolved.");
                return;
            }

            const mode = document.querySelector('input[name="addSubMode"]:checked')?.value || "existing";
            let subjectId = null;

            if (mode === "new") {
                const name = document.getElementById("csNewSubjectName")?.value.trim() || "";
                const desc = document.getElementById("csNewSubjectDesc")?.value.trim() || null;
                if (!name) {
                    showCdError("addClassSubjectError", "Enter a subject name.");
                    return;
                }
                const createRes = await authenticatedFetch(`${apiBase}/subjects`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ name, description: desc }),
                });
                const createData = await createRes.json().catch(() => ({}));
                if (!createRes.ok) {
                    showCdError("addClassSubjectError", createData?.detail || "Could not create subject.");
                    return;
                }
                subjectId = Number(createData.id);
            } else {
                subjectId = Number(document.getElementById("csExistingSubject")?.value);
                if (!Number.isSafeInteger(subjectId) || subjectId <= 0) {
                    showCdError("addClassSubjectError", "Select a subject.");
                    return;
                }
            }

            const teacherRaw = document.getElementById("csAddTeacher")?.value;
            const teacherId = teacherRaw ? Number(teacherRaw) : null;
            const periodsRaw = document.getElementById("csAddPeriods")?.value.trim();
            const periods = periodsRaw ? Number(periodsRaw) : null;

            const assignRes = await authenticatedFetch(`${apiBase}/class-subjects`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    subject_id: subjectId,
                    class_ids: [Number(currentClassObj.id)],
                    teacher_id: teacherId,
                    periods_per_week: periods,
                }),
            });
            const assignData = await assignRes.json().catch(() => ({}));
            if (!assignRes.ok) {
                showCdError("addClassSubjectError", assignData?.detail || "Could not assign subject.");
                return;
            }

            if (addCsModal) addCsModal.style.display = "none";
            allSubjectsCache = [];
            showClassFeedback("Subject added to class.");
            await updateClassSubjects();
        });
    }

    if (editCsForm) {
        editCsForm.addEventListener("submit", async e => {
            e.preventDefault();
            clearCdError("editClassSubjectError");
            if (!editingAssignment) return;

            const teacherRaw = document.getElementById("csEditTeacher")?.value;
            const teacherId = teacherRaw ? Number(teacherRaw) : null;
            const periodsRaw = document.getElementById("csEditPeriods")?.value.trim();
            const periods = periodsRaw ? Number(periodsRaw) : null;
            const notes = document.getElementById("csEditNotes")?.value.trim() || null;

            const res = await authenticatedFetch(`${apiBase}/class-subjects/${editingAssignment.id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    teacher_id: teacherId,
                    periods_per_week: periods,
                    notes,
                }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                showCdError("editClassSubjectError", data?.detail || "Failed to update assignment.");
                return;
            }
            if (editCsModal) editCsModal.style.display = "none";
            editingAssignment = null;
            showClassFeedback("Class subject updated.");
            await updateClassSubjects();
        });
    }

    if (copyForm) {
        copyForm.addEventListener("submit", async e => {
            e.preventDefault();
            clearCdError("copySubjectsError");
            if (!currentClassObj) return;

            const sourceId = Number(document.getElementById("copySourceClass")?.value);
            if (!Number.isSafeInteger(sourceId) || sourceId <= 0) {
                showCdError("copySubjectsError", "Select a source class.");
                return;
            }

            const res = await authenticatedFetch(`${apiBase}/class-subjects/copy`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    source_class_id: sourceId,
                    target_class_ids: [Number(currentClassObj.id)],
                }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
                showCdError("copySubjectsError", data?.detail || "Failed to copy subjects.");
                return;
            }

            if (copyModal) copyModal.style.display = "none";
            showClassFeedback(data.message || "Subjects copied.");
            await updateClassSubjects();
        });
    }

    async function renderSections(students) {
        const studentsBySection = new Map();

        students.forEach(student => {
            const section = String(student.section ?? "").trim();
            if (!section) return;

            if (!studentsBySection.has(section)) {
                studentsBySection.set(section, []);
            }

            studentsBySection.get(section).push(student);
        });

        const sections = Array.from(studentsBySection.keys()).sort(
            (a, b) => a.localeCompare(b, undefined, { numeric: true })
        );

        sectionsBody.replaceChildren();

        if (sections.length === 0) {
            const row = sectionsBody.insertRow();
            row.className = "empty-row";

            const cell = row.insertCell();
            cell.colSpan = 4;

            const state = document.createElement("div");
            state.className = "table-empty-state";

            const title = document.createElement("strong");
            title.textContent = "No sections to display";

            const message = document.createElement("span");
            message.textContent = "Add students to a section to see it here.";

            state.append(title, message);
            cell.appendChild(state);
            return;
        }

        const sectionTeachers = await Promise.all(
            sections.map(getSectionTeacher)
        );

        sections.forEach((section, index) => {
            const row = sectionsBody.insertRow();
            row.className = "section-row";
            row.tabIndex = 0;
            row.setAttribute("role", "link");
            row.setAttribute(
                "aria-label",
                `Open ${selectedClass} section ${section}`
            );

            const destination =
                `section_details.html?class=${encodeURIComponent(selectedClassValue)}` +
                `&class_display=${encodeURIComponent(selectedClass)}` +
                `&section=${encodeURIComponent(section)}`;

            const openSection = () => {
                window.location.href = destination;
            };

            row.addEventListener("click", event => {
                // Let the actual link handle its own click.
                if (event.target.closest("a")) return;
                openSection();
            });

            row.addEventListener("keydown", event => {
                if (event.target !== row) return;

                if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    openSection();
                }
            });

            createCell(row, selectedClass);

            const sectionCell = row.insertCell();
            const link = document.createElement("a");
            link.className = "section-details-link";
            link.href = destination;
            link.textContent = `Section ${section}`;
            sectionCell.appendChild(link);

            createCell(row, studentsBySection.get(section).length);
            createCell(row, sectionTeachers[index]);
        });
    }

    async function loadClassStudents() {
        try {
            const response = await authenticatedFetch(`${apiBase}/students`);

            if (!response.ok) {
                throw new Error(`Could not load students: ${response.status}`);
            }

            const result = await response.json();

            const students = Array.isArray(result)
                ? result
                : result?.students;

            if (!Array.isArray(students)) {
                throw new Error("Unexpected student API response.");
            }

            const filteredStudents = students.filter(student => {
                const studentClass = String(
                    student.class ??
                    student.class_name ??
                    student.grade ??
                    ""
                ).trim();

                return studentClass.toLowerCase() ===
                    selectedClassValue.trim().toLowerCase();
            });

            await renderSections(filteredStudents);

            studentsBody.replaceChildren();

            if (filteredStudents.length === 0) {
                showTableMessage(
                    studentsBody,
                    4,
                    `No students found in ${selectedClass}.`
                );
            } else {
                filteredStudents.forEach(student => {
                    const row = studentsBody.insertRow();

                    const fullName =
                        student.full_name ||
                        [student.first_name, student.last_name]
                            .filter(Boolean)
                            .join(" ") ||
                        student.name ||
                        "—";

                    const values = [
                        student.student_id ?? student.id ?? "—",
                        fullName,
                        student.phone ?? student.parent_phone ?? "—",
                        selectedClass
                    ];

                    values.forEach(value => createCell(row, value));
                });
            }

            // Update Total Students card
            const totalStudentsCard = [
                ...document.querySelectorAll(".stat-card")
            ].find(card =>
                card.querySelector(".stat-label")
                    ?.textContent.trim() === "Total Students"
            );

            const totalNumber =
                totalStudentsCard?.querySelector(".stat-number");

            if (totalNumber) {
                totalNumber.textContent = String(filteredStudents.length);
            }

            await updateClassAttendance(filteredStudents);
            await updateClassSubjects();
        } catch (error) {
            console.error("Error loading class students:", error);

            showTableMessage(
                studentsBody,
                4,
                "Unable to load students. Please check the backend."
            );

            showTableMessage(
                sectionsBody,
                4,
                "Unable to load sections. Please check the backend.",
                "empty-row"
            );
        }
    }

    loadClassStudents();
});
