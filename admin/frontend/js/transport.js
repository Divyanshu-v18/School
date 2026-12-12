document.addEventListener("DOMContentLoaded", () => {
    // Current in-memory datasets
    let allStudents = [];
    let allDrivers = [];
    let allVehicles = [];
    let allDirectoryStudents = [];
    let editingTransportStudentId = null;

    // Tab buttons & panels
    const tabStudentsBtn = document.getElementById("tabStudentsBtn");
    const tabDriversBtn = document.getElementById("tabDriversBtn");
    const tabVehiclesBtn = document.getElementById("tabVehiclesBtn");

    const panelStudents = document.getElementById("panelStudents");
    const panelDrivers = document.getElementById("panelDrivers");
    const panelVehicles = document.getElementById("panelVehicles");

    // KPI / Count elements
    const statStudentCount = document.getElementById("statStudentCount");
    const statDriverCount = document.getElementById("statDriverCount");
    const statVehicleCount = document.getElementById("statVehicleCount");

    const tabCountStudents = document.getElementById("tabCountStudents");
    const tabCountDrivers = document.getElementById("tabCountDrivers");
    const tabCountVehicles = document.getElementById("tabCountVehicles");

    // Table bodies
    const studentsTableBody = document.getElementById("studentsTableBody");
    const driversTableBody = document.getElementById("driversTableBody");
    const vehiclesTableBody = document.getElementById("vehiclesTableBody");

    // Filters and search inputs
    const studentSearchInput = document.getElementById("studentSearchInput");
    const studentClassFilter = document.getElementById("studentClassFilter");
    const studentRouteFilter = document.getElementById("studentRouteFilter");

    const driverSearchInput = document.getElementById("driverSearchInput");
    const driverStatusFilter = document.getElementById("driverStatusFilter");

    const vehicleSearchInput = document.getElementById("vehicleSearchInput");
    const vehicleTypeFilter = document.getElementById("vehicleTypeFilter");

    // Modal elements
    const addModal = document.getElementById("addModal");
    const openAddBtn = document.getElementById("openAddBtn");
    const closeModalBtn = document.getElementById("closeModalBtn");
    const modalTitle = document.getElementById("modalTitle");

    const modalTypeStudentBtn = document.getElementById("modalTypeStudentBtn");
    const modalTypeDriverBtn = document.getElementById("modalTypeDriverBtn");
    const modalTypeVehicleBtn = document.getElementById("modalTypeVehicleBtn");

    const studentEnrollForm = document.getElementById("studentEnrollForm");
    const driverAddForm = document.getElementById("driverAddForm");
    const vehicleAddForm = document.getElementById("vehicleAddForm");

    const cancelEnrollBtn = document.getElementById("cancelEnrollBtn");
    const cancelDriverBtn = document.getElementById("cancelDriverBtn");
    const cancelVehicleBtn = document.getElementById("cancelVehicleBtn");

    const enrollStudentSelect = document.getElementById("enrollStudentSelect");
    const enrollRoute = document.getElementById("enrollRoute");
    const enrollStop = document.getElementById("enrollStop");
    const enrollPhone = document.getElementById("enrollPhone");

    const driverVehicleSelect = document.getElementById("driverVehicle");

    // ==========================================
    // TAB NAVIGATION
    // ==========================================
    function switchTab(targetTab) {
        [tabStudentsBtn, tabDriversBtn, tabVehiclesBtn].forEach(btn => {
            if (!btn) return;
            btn.classList.toggle("active", btn.getAttribute("data-tab") === targetTab);
        });

        if (panelStudents) panelStudents.classList.toggle("active", targetTab === "students");
        if (panelDrivers) panelDrivers.classList.toggle("active", targetTab === "drivers");
        if (panelVehicles) panelVehicles.classList.toggle("active", targetTab === "vehicles");
    }

    if (tabStudentsBtn) tabStudentsBtn.addEventListener("click", () => switchTab("students"));
    if (tabDriversBtn) tabDriversBtn.addEventListener("click", () => switchTab("drivers"));
    if (tabVehiclesBtn) tabVehiclesBtn.addEventListener("click", () => switchTab("vehicles"));

    // ==========================================
    // INITIAL LOAD
    // ==========================================
    async function loadAllData() {
        await Promise.all([
            fetchStudents(),
            fetchDrivers(),
            fetchVehicles(),
            fetchDirectoryStudents()
        ]);

        populateRouteFiltersAndDropdowns();
        updateStats();
    }

    async function fetchStudents() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/students`);
            if (!res.ok) throw new Error("Failed to fetch transport students");

            allStudents = await res.json();
            renderStudentsTable();
        } catch (err) {
            console.error("Error loading transport students:", err);
            if (studentsTableBody) {
                studentsTableBody.innerHTML =
                    `<tr><td colspan="8" class="table-loading">Failed to load transport enrolled students.</td></tr>`;
            }
        }
    }

    async function fetchDrivers() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/drivers`);
            if (!res.ok) throw new Error("Failed to fetch drivers");

            allDrivers = await res.json();
            renderDriversTable();
        } catch (err) {
            console.error("Error loading drivers:", err);
            if (driversTableBody) {
                driversTableBody.innerHTML =
                    `<tr><td colspan="8" class="table-loading">Failed to load drivers list.</td></tr>`;
            }
        }
    }

    async function fetchVehicles() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/vehicles`);
            if (!res.ok) throw new Error("Failed to fetch vehicles");

            allVehicles = await res.json();
            renderVehiclesTable();
        } catch (err) {
            console.error("Error loading vehicles:", err);
            if (vehiclesTableBody) {
                vehiclesTableBody.innerHTML =
                    `<tr><td colspan="8" class="table-loading">Failed to load vehicles list.</td></tr>`;
            }
        }
    }

    async function fetchDirectoryStudents() {
        try {
            const res = await authenticatedFetch(`${window.API_BASE_URL}/students`);
            if (res.ok) {
                allDirectoryStudents = await res.json();
                populateStudentDirectoryDropdown();
            }
        } catch (err) {
            console.warn("Could not load student directory:", err);
        }
    }

    // ==========================================
    // STATS
    // ==========================================
    function updateStats() {
        const studentCount = allStudents.length;
        const driverCount = allDrivers.length;
        const vehicleCount = allVehicles.length;

        if (statStudentCount) statStudentCount.textContent = studentCount;
        if (statDriverCount) statDriverCount.textContent = driverCount;
        if (statVehicleCount) statVehicleCount.textContent = vehicleCount;

        if (tabCountStudents) tabCountStudents.textContent = studentCount;
        if (tabCountDrivers) tabCountDrivers.textContent = driverCount;
        if (tabCountVehicles) tabCountVehicles.textContent = vehicleCount;
    }

    // ==========================================
    // RENDER STUDENTS
    // ==========================================
    function renderStudentsTable() {
        if (!studentsTableBody) return;

        const term = (studentSearchInput?.value || "").toLowerCase().trim();
        const selectedClass = (studentClassFilter?.value || "").trim().toUpperCase();
        const selectedRoute = (studentRouteFilter?.value || "").trim();

        const filtered = allStudents.filter(item => {
            const matchesSearch =
                (item.full_name || "").toLowerCase().includes(term) ||
                String(item.student_id).includes(term) ||
                (item.pickup_drop_stop || "").toLowerCase().includes(term) ||
                (item.route_name || "").toLowerCase().includes(term) ||
                (item.vehicle_number || "").toLowerCase().includes(term);

            const matchesClass =
                !selectedClass || String(item.class).toUpperCase() === selectedClass;

            const matchesRoute = !selectedRoute || item.route_name === selectedRoute;

            return matchesSearch && matchesClass && matchesRoute;
        });

        if (filtered.length === 0) {
            studentsTableBody.innerHTML =
                `<tr><td colspan="8" class="table-loading">No transport-enrolled students match the criteria.</td></tr>`;
            return;
        }

        studentsTableBody.innerHTML = filtered.map(item => `
            <tr>
                <td><strong>#${escapeHtml(item.student_id)}</strong></td>
                <td>
                    <strong>${escapeHtml(item.full_name)}</strong>
                    ${item.admission_no
                        ? `<div style="font-size:11px;color:#888;">Adm: ${escapeHtml(item.admission_no)}</div>`
                        : ""}
                </td>
                <td>
                    <span style="font-weight:600;">Class ${escapeHtml(item.class || "-")}</span>
                    ${escapeHtml(item.section ? `(${item.section})` : "")}
                </td>
                <td>📍 ${escapeHtml(item.pickup_drop_stop)}</td>
                <td><span class="route-badge">${escapeHtml(item.route_name)}</span></td>
                <td><span class="bus-badge">${escapeHtml(item.vehicle_number || "Unassigned")}</span></td>
                <td>📞 ${escapeHtml(item.emergency_contact || "-")}</td>
                <td style="text-align:center;">
                    <button
                        class="btn-table-edit"
                        type="button"
                        style="display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border:1px solid #d9dfd4;border-radius:8px;background:#f7f9f5;color:#59664f;cursor:pointer;"
                        data-edit-student="${escapeHtml(item.student_id)}"
                        title="Edit transport details"
                        aria-label="Edit transport details for ${escapeHtml(item.full_name)}"
                    >
                        <svg viewBox="0 0 24 24" width="17" height="17"
                            fill="none" stroke="currentColor" stroke-width="2"
                            stroke-linecap="round" stroke-linejoin="round"
                            aria-hidden="true">
                            <path d="M12 20h9"></path>
                            <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4Z"></path>
                        </svg>
                    </button>
                </td>
            </tr>
        `).join("");
    }

    // ==========================================
    // RENDER DRIVERS
    // ==========================================
    function renderDriversTable() {
        if (!driversTableBody) return;

        const term = (driverSearchInput?.value || "").toLowerCase().trim();
        const selectedStatus = (driverStatusFilter?.value || "").trim();

        const filtered = allDrivers.filter(d => {
            const matchesSearch =
                (d.full_name || "").toLowerCase().includes(term) ||
                (d.phone || "").toLowerCase().includes(term) ||
                (d.license_number || "").toLowerCase().includes(term) ||
                (d.route_name || "").toLowerCase().includes(term) ||
                (d.vehicle_number || "").toLowerCase().includes(term);

            const matchesStatus = !selectedStatus || d.status === selectedStatus;
            return matchesSearch && matchesStatus;
        });

        if (filtered.length === 0) {
            driversTableBody.innerHTML =
                `<tr><td colspan="8" class="table-loading">No drivers found matching criteria.</td></tr>`;
            return;
        }

        driversTableBody.innerHTML = filtered.map(d => {
            let statusClass = "active";
            if (d.status === "On Route") statusClass = "on-route";
            else if (d.status === "On Leave") statusClass = "on-leave";

            return `
                <tr>
                    <td><strong>#DR-${d.driver_id}</strong></td>
                    <td><strong>${escapeHtml(d.full_name)}</strong></td>
                    <td>📞 ${escapeHtml(d.phone)}</td>
                    <td><code style="font-size:13px;font-weight:600;">${escapeHtml(d.license_number)}</code></td>
                    <td>
                        ${d.vehicle_number
                            ? `<span class="bus-badge">${escapeHtml(d.vehicle_number)}</span>`
                            : '<span style="color:#999;font-style:italic;">None Assigned</span>'}
                    </td>
                    <td><span class="status-badge ${statusClass}">${escapeHtml(d.status)}</span></td>
                    <td>${escapeHtml(d.route_name || "-")}</td>
                    <td style="text-align:center;">
                        <button class="btn-table-remove" type="button"
                            data-delete-type="driver"
                            data-record-id="${escapeHtml(d.driver_id)}">
                            Remove
                        </button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    // ==========================================
    // RENDER VEHICLES
    // ==========================================
    function renderVehiclesTable() {
        if (!vehiclesTableBody) return;

        const term = (vehicleSearchInput?.value || "").toLowerCase().trim();
        const selectedType = (vehicleTypeFilter?.value || "").trim();

        const filtered = allVehicles.filter(v => {
            const matchesSearch =
                (v.vehicle_number || "").toLowerCase().includes(term) ||
                (v.model_name || "").toLowerCase().includes(term) ||
                (v.route_name || "").toLowerCase().includes(term) ||
                (v.driver_name || "").toLowerCase().includes(term);

            const matchesType = !selectedType || v.vehicle_type === selectedType;
            return matchesSearch && matchesType;
        });

        if (filtered.length === 0) {
            vehiclesTableBody.innerHTML =
                `<tr><td colspan="8" class="table-loading">No vehicles found matching criteria.</td></tr>`;
            return;
        }

        vehiclesTableBody.innerHTML = filtered.map(v => {
            let statusClass = v.status === "Active" ? "active" : "inactive";

            return `
                <tr>
                    <td><strong>#VH-${v.vehicle_id}</strong></td>
                    <td><strong>${escapeHtml(v.vehicle_number)}</strong></td>
                    <td>${escapeHtml(v.vehicle_type)}</td>
                    <td>${escapeHtml(v.model_name)}</td>
                    <td>${escapeHtml(v.capacity)} Seats</td>
                    <td>${escapeHtml(v.route_name)}</td>
                    <td>${v.fitness_expiry ? escapeHtml(v.fitness_expiry) : "-"}</td>
                    <td><span class="status-badge ${statusClass}">${escapeHtml(v.status)}</span></td>
                    <td style="text-align:center;">
                        <button class="btn-table-remove" type="button"
                            data-delete-type="vehicle"
                            data-record-id="${escapeHtml(v.vehicle_id)}">
                            Remove
                        </button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    // ==========================================
    // DROPDOWN POPULATION
    // ==========================================
    function populateRouteFiltersAndDropdowns() {
        const routes = [...new Set([
            ...allStudents.map(s => s.route_name),
            ...allVehicles.map(v => v.route_name)
        ].filter(Boolean))].sort();

        if (studentRouteFilter) {
            const current = studentRouteFilter.value;
            studentRouteFilter.innerHTML =
                `<option value="">All Routes</option>` +
                routes.map(r => `<option value="${escapeHtml(r)}">${escapeHtml(r)}</option>`).join("");
            studentRouteFilter.value = current;
        }

        const routeList = document.getElementById("enrollRoutes");
        if (routeList) {
            routeList.innerHTML = routes.map(r =>
                `<option value="${escapeHtml(r)}"></option>`
            ).join("");
        }

        const vehicleSelect = document.getElementById("enrollVehicle");
        if (vehicleSelect) {
            const current = vehicleSelect.value;
            vehicleSelect.innerHTML =
                `<option value="">-- No Vehicle --</option>` +
                allVehicles.map(v =>
                    `<option value="${escapeHtml(v.vehicle_id)}">${escapeHtml(v.vehicle_number)} (${escapeHtml(v.route_name)})</option>`
                ).join("");
            vehicleSelect.value = current;
        }

        if (driverVehicleSelect) {
            const current = driverVehicleSelect.value;
            driverVehicleSelect.innerHTML =
                `<option value="">-- No Vehicle --</option>` +
                allVehicles.map(v =>
                    `<option value="${escapeHtml(v.vehicle_id)}">${escapeHtml(v.vehicle_number)}</option>`
                ).join("");
            driverVehicleSelect.value = current;
        }
    }

    // ==========================================
    // STUDENT DIRECTORY DROPDOWN
    // ==========================================
    function populateStudentDirectoryDropdown() {
        if (!enrollStudentSelect) return;

        const currentValue = enrollStudentSelect.value;
        const enrolledIds = new Set(allStudents.map(s => String(s.student_id)));

        enrollStudentSelect.innerHTML =
            `<option value="">-- Choose Student from Directory --</option>` +
            allDirectoryStudents.map(s => {
                const isEnrolled = enrolledIds.has(String(s.student_id));
                return `
                    <option
                        value="${escapeHtml(s.student_id)}"
                        data-phone="${escapeHtml(s.father_phone || s.mother_phone || "")}"
                        ${isEnrolled ? "disabled" : ""}
                    >
                        #${escapeHtml(s.student_id)} - ${escapeHtml(s.full_name)}
                        (Class ${escapeHtml(s.class || "-")}${s.section ? ` ${escapeHtml(s.section)}` : ""})
                        ${isEnrolled ? "[Already Enrolled]" : ""}
                    </option>
                `;
            }).join("");

        enrollStudentSelect.value = currentValue;
    }

    // Auto-fill phone when student selected
    if (enrollStudentSelect && enrollPhone) {
        enrollStudentSelect.addEventListener("change", () => {
            const selectedOpt = enrollStudentSelect.selectedOptions[0];
            const saved = allStudents.find(
                s => String(s.student_id) === enrollStudentSelect.value
            );

            enrollRoute.value = saved?.route_name || "";
            enrollStop.value = saved?.pickup_drop_stop || "";
            document.getElementById("enrollVehicle").value = saved?.vehicle_id || "";
            enrollPhone.value = saved
                ? saved.emergency_contact || ""
                : selectedOpt?.dataset.phone || "";
        });
    }

    // ==========================================
    // FILTER & SEARCH EVENTS
    // ==========================================
    if (studentSearchInput) studentSearchInput.addEventListener("input", renderStudentsTable);
    if (studentClassFilter) studentClassFilter.addEventListener("change", renderStudentsTable);
    if (studentRouteFilter) studentRouteFilter.addEventListener("change", renderStudentsTable);

    if (driverSearchInput) driverSearchInput.addEventListener("input", renderDriversTable);
    if (driverStatusFilter) driverStatusFilter.addEventListener("change", renderDriversTable);

    if (vehicleSearchInput) vehicleSearchInput.addEventListener("input", renderVehiclesTable);
    if (vehicleTypeFilter) vehicleTypeFilter.addEventListener("change", renderVehiclesTable);

    // ==========================================
    // MODAL LOGIC
    // ==========================================
    function setModalForm(type) {
        [modalTypeStudentBtn, modalTypeDriverBtn, modalTypeVehicleBtn]
            .forEach(b => b?.classList.remove("active"));

        if (studentEnrollForm) studentEnrollForm.style.display = "none";
        if (driverAddForm) driverAddForm.style.display = "none";
        if (vehicleAddForm) vehicleAddForm.style.display = "none";

        if (type === "student") {
            modalTypeStudentBtn?.classList.add("active");

            if (modalTitle) {
                modalTitle.textContent = editingTransportStudentId
                    ? "Edit Student Transport"
                    : "Enroll Student for Transport";
            }

            if (studentEnrollForm) studentEnrollForm.style.display = "block";
            populateStudentDirectoryDropdown();

        } else if (type === "driver") {
            modalTypeDriverBtn?.classList.add("active");
            if (modalTitle) modalTitle.textContent = "Register New Driver";
            if (driverAddForm) driverAddForm.style.display = "block";

        } else if (type === "vehicle") {
            modalTypeVehicleBtn?.classList.add("active");
            if (modalTitle) modalTitle.textContent = "Add Vehicle to Fleet";
            if (vehicleAddForm) vehicleAddForm.style.display = "block";
        }
    }

    if (modalTypeStudentBtn) modalTypeStudentBtn.addEventListener("click", () => setModalForm("student"));
    if (modalTypeDriverBtn) modalTypeDriverBtn.addEventListener("click", () => setModalForm("driver"));
    if (modalTypeVehicleBtn) modalTypeVehicleBtn.addEventListener("click", () => setModalForm("vehicle"));

    function openModal(defaultType) {
        if (!addModal) return;
        addModal.style.display = "flex";
        setModalForm(defaultType || "student");
    }

    function closeModal() {
        if (!addModal) return;

        addModal.style.display = "none";

        if (studentEnrollForm) studentEnrollForm.reset();
        if (driverAddForm) driverAddForm.reset();
        if (vehicleAddForm) vehicleAddForm.reset();

        editingTransportStudentId = null;

        if (enrollStudentSelect) enrollStudentSelect.disabled = false;
        if (modalTitle) modalTitle.textContent = "Enroll Student for Transport";
    }

    // ==========================================
    // EDIT STUDENT TRANSPORT
    // ==========================================
    function openTransportStudentEdit(studentId) {
        const student = allStudents.find(
            item => Number(item.student_id) === Number(studentId)
        );

        if (!student) {
            alert("Could not find this transport enrollment. Please refresh the page.");
            return;
        }

        editingTransportStudentId = Number(student.student_id);

        openModal("student");

        enrollStudentSelect.value = String(student.student_id);
        enrollStudentSelect.disabled = true;

        enrollRoute.value = student.route_name || "";
        enrollStop.value = student.pickup_drop_stop || "";
        document.getElementById("enrollVehicle").value = student.vehicle_id || "";
        enrollPhone.value = student.emergency_contact || "";
    }

    if (openAddBtn) {
        openAddBtn.addEventListener("click", () => {
            editingTransportStudentId = null;
            if (enrollStudentSelect) enrollStudentSelect.disabled = false;

            let defaultType = "student";

            if (panelDrivers?.classList.contains("active")) defaultType = "driver";
            else if (panelVehicles?.classList.contains("active")) defaultType = "vehicle";

            openModal(defaultType);
        });
    }

    if (closeModalBtn) closeModalBtn.addEventListener("click", closeModal);
    if (cancelEnrollBtn) cancelEnrollBtn.addEventListener("click", closeModal);
    if (cancelDriverBtn) cancelDriverBtn.addEventListener("click", closeModal);
    if (cancelVehicleBtn) cancelVehicleBtn.addEventListener("click", closeModal);

    if (addModal) {
        addModal.addEventListener("click", e => {
            if (e.target === addModal) closeModal();
        });
    }

    // ==========================================
    // FORM SUBMISSIONS
    // ==========================================

    // 1. Enroll / Update Student
    if (studentEnrollForm) {
        studentEnrollForm.addEventListener("submit", async e => {
            e.preventDefault();

            const sid = Number(enrollStudentSelect.value);
            const route = enrollRoute.value.trim();
            const stop = enrollStop.value.trim();
            const phone = enrollPhone.value.trim();
            const wasEditing = editingTransportStudentId !== null;

            if (!sid || !route || !stop) {
                alert("Please fill in all required fields.");
                return;
            }

            const vId = Number(document.getElementById("enrollVehicle").value) || null;

            try {
                const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/students`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        student_id: sid,
                        route_name: route,
                        pickup_drop_stop: stop,
                        vehicle_id: vId,
                        emergency_contact: phone || null
                    })
                });

                if (!res.ok) {
                    const err = await res.json();
                    throw new Error(err.detail || "Failed to save student transport details");
                }

                closeModal();
                await fetchStudents();
                updateStats();
                switchTab("students");

                alert(wasEditing
                    ? "Student transport details updated successfully!"
                    : "Student enrolled for transport successfully!");

            } catch (err) {
                console.error(err);
                alert("Error saving student transport details: " + err.message);
            }
        });
    }

    // ==========================================
    // ADD DRIVER
    // ==========================================
    if (driverAddForm) {
        driverAddForm.addEventListener("submit", async e => {
            e.preventDefault();

            const name = document.getElementById("driverName").value.trim();
            const phone = document.getElementById("driverPhone").value.trim();
            const license = document.getElementById("driverLicense").value.trim();
            const vId = driverVehicleSelect.value ? Number(driverVehicleSelect.value) : null;
            const status = document.getElementById("driverStatus").value;

            if (!name || !phone || !license) {
                alert("Please fill in all required fields.");
                return;
            }

            try {
                const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/drivers`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        full_name: name,
                        phone,
                        license_number: license,
                        vehicle_id: vId,
                        status
                    })
                });

                if (!res.ok) {
                    const err = await res.json();
                    throw new Error(err.detail || "Failed to add driver");
                }

                closeModal();
                await fetchDrivers();
                await fetchVehicles();
                updateStats();
                switchTab("drivers");
                alert("Driver registered successfully!");

            } catch (err) {
                console.error(err);
                alert("Error registering driver: " + err.message);
            }
        });
    }

    // ==========================================
    // ADD VEHICLE
    // ==========================================
    if (vehicleAddForm) {
        vehicleAddForm.addEventListener("submit", async e => {
            e.preventDefault();

            const plate = document.getElementById("vehiclePlate").value.trim();
            const type = document.getElementById("vehicleType").value;
            const model = document.getElementById("vehicleModel").value.trim();
            const capacity = Number(document.getElementById("vehicleCapacity").value);
            const route = document.getElementById("vehicleRoute").value.trim();
            const fitness = document.getElementById("vehicleFitness").value || null;

            if (!plate || !model || !capacity || !route) {
                alert("Please fill in all required fields.");
                return;
            }

            try {
                const res = await authenticatedFetch(`${window.API_BASE_URL}/transport/vehicles`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        vehicle_number: plate,
                        vehicle_type: type,
                        model_name: model,
                        capacity,
                        route_name: route,
                        fitness_expiry: fitness,
                        status: "Active"
                    })
                });

                if (!res.ok) {
                    const err = await res.json();
                    throw new Error(err.detail || "Failed to add vehicle");
                }

                closeModal();
                await fetchVehicles();
                populateRouteFiltersAndDropdowns();
                updateStats();
                switchTab("vehicles");
                alert("Vehicle added to fleet successfully!");

            } catch (err) {
                console.error(err);
                alert("Error adding vehicle: " + err.message);
            }
        });
    }

    // ==========================================
    // DELETE HANDLERS
    // ==========================================
    window.deleteTransportStudent = async function(enrollmentId) {
        if (!confirm("Are you sure you want to remove this student's transport enrollment?")) return;

        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/transport/students/${enrollmentId}`,
                { method: "DELETE" }
            );

            if (!res.ok) {
                let msg = "Failed to remove enrollment";
                try {
                    const data = await res.json();
                    if (typeof data.detail === "string") msg = data.detail;
                } catch (_) {}
                throw new Error(msg);
            }

            await fetchStudents();
            updateStats();

        } catch (err) {
            alert("Error removing student: " + err.message);
        }
    };

    window.deleteTransportDriver = async function(driverId) {
        if (!confirm("Are you sure you want to delete this driver?")) return;

        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/transport/drivers/${driverId}`,
                { method: "DELETE" }
            );

            if (!res.ok) {
                let msg = "Failed to delete driver";
                try {
                    const data = await res.json();
                    if (typeof data.detail === "string") msg = data.detail;
                } catch (_) {}
                throw new Error(msg);
            }

            await fetchDrivers();
            await fetchVehicles();
            updateStats();

        } catch (err) {
            alert("Error deleting driver: " + err.message);
        }
    };

    window.deleteTransportVehicle = async function(vehicleId) {
        if (!confirm("Are you sure you want to delete this vehicle from fleet?")) return;

        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/transport/vehicles/${vehicleId}`,
                { method: "DELETE" }
            );

            if (!res.ok) {
                let msg = "Failed to delete vehicle";
                try {
                    const data = await res.json();
                    if (typeof data.detail === "string") msg = data.detail;
                } catch (_) {}
                throw new Error(msg);
            }

            await fetchVehicles();
            await fetchDrivers();
            await fetchStudents();
            populateRouteFiltersAndDropdowns();
            updateStats();

        } catch (err) {
            alert("Error deleting vehicle: " + err.message);
        }
    };

    // ==========================================
    // CLICK HANDLERS
    // ==========================================
    document.addEventListener("click", event => {
        const editButton = event.target.closest("button[data-edit-student]");

        if (editButton) {
            const studentId = Number(editButton.dataset.editStudent);

            if (!Number.isSafeInteger(studentId) || studentId <= 0) {
                alert("Invalid student ID.");
                return;
            }

            openTransportStudentEdit(studentId);
            return;
        }

        const button = event.target.closest(
            "button[data-delete-type][data-record-id]"
        );

        if (!button) return;

        const id = Number(button.dataset.recordId);
        const type = button.dataset.deleteType;

        if (!Number.isSafeInteger(id) || id <= 0) {
            alert("Invalid record ID.");
            return;
        }

        if (type === "student") {
            window.deleteTransportStudent(id);
        } else if (type === "driver") {
            window.deleteTransportDriver(id);
        } else if (type === "vehicle") {
            window.deleteTransportVehicle(id);
        }
    });

    // ==========================================
    // HELPER
    // ==========================================
    function escapeHtml(str) {
        if (str === null || str === undefined) return "";

        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Run initial load
    loadAllData();
});