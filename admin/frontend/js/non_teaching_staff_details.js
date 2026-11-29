/* ==========================================================================
   NON-TEACHING STAFF DETAILS VIEW
   Displays staff profile: Overview, Attendance, and Salary.
   Provides print, edit, and delete actions.
   Requires api.js, sidebar.js, and script.js.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const params = new URLSearchParams(window.location.search);
    const currentStaffKey = params.get("staff_key") || "";
    let currentStaffData = null;

    function getApiBase() {
        return (window.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
    }

    function goBackToStaff() {
        window.location.href = "non_teaching_staff.html";
    }

    const backToStaff = document.getElementById("backToStaff");
    if (backToStaff) {
        backToStaff.addEventListener("click", goBackToStaff);
    }

    const printStaffBtn = document.getElementById("printStaffBtn");
    if (printStaffBtn) {
        printStaffBtn.addEventListener("click", () => window.print());
    }

    /* --------------------------------------------------------------------------
       MODAL HELPERS
       -------------------------------------------------------------------------- */
    const editStaffModal = document.getElementById("editStaffModal");
    const editStaffForm = document.getElementById("editStaffForm");

    function openModal(modalEl) {
        if (!modalEl) return;
        modalEl.classList.add("open");
        document.body.style.overflow = "hidden";
    }

    function closeModal(modalEl) {
        if (!modalEl) return;
        modalEl.classList.remove("open");
        document.body.style.overflow = "";
    }

    document.querySelectorAll("[data-close]").forEach(btn => {
        btn.addEventListener("click", () => {
            closeModal(document.getElementById(btn.dataset.close));
        });
    });

    if (editStaffModal) {
        editStaffModal.addEventListener("click", e => {
            if (e.target === editStaffModal) closeModal(editStaffModal);
        });
    }

    document.addEventListener("keydown", e => {
        if (e.key === "Escape") closeModal(editStaffModal);
    });

    const editStaffBtn = document.getElementById("editStaffBtn");
    if (editStaffBtn) {
        editStaffBtn.addEventListener("click", () => {
            if (!currentStaffData) {
                alert("Staff details are still loading.");
                return;
            }
            document.getElementById("editFullName").value = currentStaffData.full_name || "";
            document.getElementById("editPost").value = currentStaffData.post || "";
            document.getElementById("editGender").value = currentStaffData.gender || "Male";
            document.getElementById("editPhone").value = currentStaffData.phone || "";
            document.getElementById("editEmail").value = currentStaffData.email || "";
            document.getElementById("editQualification").value = currentStaffData.qualification || "";

            const addr = currentStaffData.address || {};
            document.getElementById("editStreet").value = addr.street || "";
            document.getElementById("editCity").value = addr.city || "";
            openModal(editStaffModal);
        });
    }

    if (editStaffForm) {
        editStaffForm.addEventListener("submit", async e => {
            e.preventDefault();
            const updateBtn = document.getElementById("updateStaffBtn");
            updateBtn.disabled = true;
            updateBtn.textContent = "Updating...";

            const addr = currentStaffData?.address || {};
            const payload = {
                full_name: document.getElementById("editFullName").value.trim(),
                post: document.getElementById("editPost").value.trim(),
                gender: document.getElementById("editGender").value,
                phone: document.getElementById("editPhone").value.trim(),
                email: document.getElementById("editEmail").value.trim(),
                qualification: document.getElementById("editQualification").value.trim() || null,
                street: document.getElementById("editStreet").value.trim() || null,
                city: document.getElementById("editCity").value.trim() || null,
                state: addr.state || null,
                pincode: addr.pincode || null,
                category: currentStaffData?.category || null,
                blood_group: currentStaffData?.blood_group || null,
                cl: currentStaffData?.cl_balance ?? null
            };

            try {
                const res = await apiRequest("PUT", `/non-teaching-staff/${encodeURIComponent(currentStaffKey)}`, payload);
                alert(res?.message || "Staff details updated successfully!");
                closeModal(editStaffModal);
                await loadStaffOverview();
            } catch (error) {
                console.error("Update staff error:", error);
                alert(error.message || "Failed to update staff details.");
            } finally {
                updateBtn.disabled = false;
                updateBtn.textContent = "Update Staff Member";
            }
        });
    }

    const deleteStaffBtn = document.getElementById("deleteStaffBtn");
    if (deleteStaffBtn) {
        deleteStaffBtn.addEventListener("click", () => {
            if (!currentStaffKey) {
                alert("A valid staff key was not provided.");
                return;
            }
            deleteStaff(currentStaffKey, currentStaffData?.full_name || "this staff member");
        });
    }

    function deleteStaff(staffKey, staffName) {
        if (typeof window.showDeleteConfirmationModal !== "function") {
            if (confirm(`Are you sure you want to permanently delete ${staffName}?`)) {
                apiRequest("DELETE", `/non-teaching-staff/${encodeURIComponent(staffKey)}`)
                    .then(() => {
                        alert("Staff member deleted successfully!");
                        goBackToStaff();
                    })
                    .catch(err => alert(err.message || "Failed to delete staff member."));
            }
            return;
        }

        window.showDeleteConfirmationModal({
            title: "Delete Non-Teaching Staff?",
            initialMessage: `You are about to delete ${staffName}.`,
            confirmMessage: `Are you sure you want to permanently delete ${staffName} from non-teaching staff?`,
            countdownSeconds: 3,
            onConfirm: async () => {
                try {
                    await apiRequest("DELETE", `/non-teaching-staff/${encodeURIComponent(staffKey)}`);
                    alert("Staff member deleted successfully!");
                    goBackToStaff();
                } catch (error) {
                    console.error("Error deleting staff:", error);
                    alert(error.message || "Failed to delete staff member.");
                }
            }
        });
    }

    /* --------------------------------------------------------------------------
       API & RENDERING HELPERS
       -------------------------------------------------------------------------- */
    async function apiRequest(method, path, body) {
        if (typeof window.authenticatedFetch !== "function") {
            throw new Error("Authentication helper is unavailable. Check api.js.");
        }
        const options = { method };
        if (body !== undefined) {
            options.headers = { "Content-Type": "application/json" };
            options.body = JSON.stringify(body);
        }
        const response = await window.authenticatedFetch(`${getApiBase()}${path}`, options);
        let data = null;
        try {
            data = await response.json();
        } catch (_) {}

        if (!response.ok) {
            const detail = data && typeof data.detail === "string"
                ? data.detail
                : Array.isArray(data?.detail)
                    ? data.detail.map(err => err.msg || "Validation error").join(", ")
                    : `Request failed (HTTP ${response.status})`;
            const error = new Error(detail);
            error.status = response.status;
            throw error;
        }
        return data;
    }

    function setText(id, value) {
        const el = document.getElementById(id);
        if (el) {
            el.textContent = value === null || value === undefined || value === "" ? "-" : String(value);
        }
    }

    function formatCurrency(num) {
        const n = Number(num);
        if (!Number.isFinite(n)) return "₹0.00";
        return n.toLocaleString("en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 2
        });
    }

    function createSummaryCard(label, value) {
        const card = document.createElement("div");
        card.className = "summary-card";
        const span = document.createElement("span");
        span.textContent = label;
        const strong = document.createElement("strong");
        strong.textContent = String(value);
        card.append(span, strong);
        return card;
    }

    function asRows(payload) {
        if (Array.isArray(payload)) return payload;
        if (Array.isArray(payload?.records)) return payload.records;
        if (Array.isArray(payload?.attendance)) return payload.attendance;
        return [];
    }

    /* --------------------------------------------------------------------------
       TAB MANAGEMENT
       -------------------------------------------------------------------------- */
    const loadedTabs = new Set(["overview"]);
    const cache = {};
    const tabButtons = document.querySelectorAll(".profile-tab");
    const tabPanels = document.querySelectorAll(".profile-tab-panel");

    tabButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            const target = btn.dataset.tab;
            tabButtons.forEach(b => {
                b.classList.toggle("active", b === btn);
                b.setAttribute("aria-selected", b === btn ? "true" : "false");
            });
            tabPanels.forEach(panel => {
                panel.hidden = panel.id !== `panel-${target}`;
            });
            if (!loadedTabs.has(target)) {
                loadedTabs.add(target);
                loadTabData(target);
            }
        });
    });

    document.querySelectorAll(".refresh-records-btn[data-refresh]").forEach(btn => {
        btn.addEventListener("click", () => {
            const target = btn.dataset.refresh;
            delete cache[target];
            loadTabData(target, true);
        });
    });

    /* --------------------------------------------------------------------------
       TAB 1: OVERVIEW
       -------------------------------------------------------------------------- */
    async function loadStaffOverview() {
        if (!currentStaffKey) {
            setText("profileName", "Staff member not specified");
            setText("profileSubtitle", "Please return to the Non-Teaching Staff directory and select an employee.");
            return;
        }

        try {
            const staff = await apiRequest("GET", `/non-teaching-staff/${encodeURIComponent(currentStaffKey)}`);
            currentStaffData = staff;

            const initials = (staff.full_name || "NT")
                .split(/\s+/)
                .filter(Boolean)
                .slice(0, 2)
                .map(p => p[0])
                .join("")
                .toUpperCase();

            setText("staffAvatar", initials || "NT");
            setText("profileName", staff.full_name);
            setText("profileSubtitle", `${staff.post || "Staff"} | ID: ${staff.staff_id || "-"} | ${staff.department || "Support"}`);
            document.title = `${staff.full_name || "Staff"} - Non-Teaching Staff Profile`;

            // Basic Info
            setText("staffId", staff.staff_id);
            setText("dateOfBirth", staff.date_of_birth || "-");
            setText("gender", staff.gender);
            setText("category", staff.category);
            setText("bloodGroup", staff.blood_group);
            setText("phone", staff.phone);
            setText("email", staff.email);

            // Professional Details
            const prof = staff.professional || {};
            setText("post", staff.post);
            setText("department", staff.department);
            setText("qualification", staff.qualification);
            setText("dateOfJoining", staff.date_of_joining);
            setText("joiningNo", prof.joining_no || "-");
            setText("aadharNo", prof.aadhar_no || prof.license_number || "-");
            setText("cl", staff.cl_balance !== undefined ? `${staff.cl_balance} Days` : "-");
            setText("employmentStatus", prof.status || "Active");

            // Address Details
            const addr = staff.address || {};
            setText("houseNo", addr.house_no);
            setText("street", addr.street);
            setText("city", addr.city);
            setText("state", addr.state);
            setText("pincode", addr.pincode);
        } catch (error) {
            console.error("Error loading staff overview:", error);
            setText("profileName", "Unable to load staff profile");
            setText("profileSubtitle", error.message || "Please check your connection and try again.");
        }
    }

    /* --------------------------------------------------------------------------
       TAB 2: ATTENDANCE
       -------------------------------------------------------------------------- */
    function renderAttendance(rows, emptyMessage) {
        const summaryEl = document.getElementById("attendanceSummary");
        const headEl = document.getElementById("attendanceHead");
        const bodyEl = document.getElementById("attendanceBody");

        if (summaryEl) {
            summaryEl.replaceChildren();
            const total = rows.length;
            const present = rows.filter(r => String(r.status ?? "").toLowerCase() === "present").length;
            const absent = rows.filter(r => String(r.status ?? "").toLowerCase() === "absent").length;
            const rate = total > 0 ? `${((present / total) * 100).toFixed(1)}%` : "-";

            summaryEl.append(
                createSummaryCard("Total Recorded Days", total),
                createSummaryCard("Days Present", present),
                createSummaryCard("Days Absent", absent),
                createSummaryCard("Attendance Rate", rate)
            );
        }

        if (headEl) {
            headEl.replaceChildren();
            const tr = document.createElement("tr");
            ["Date", "Status", "Time In", "Time Out"].forEach(text => {
                const th = document.createElement("th");
                th.textContent = text;
                tr.appendChild(th);
            });
            headEl.appendChild(tr);
        }

        if (bodyEl) {
            bodyEl.replaceChildren();
            if (!rows.length) {
                const tr = document.createElement("tr");
                const td = document.createElement("td");
                td.colSpan = 4;
                td.className = "table-empty";
                td.textContent = emptyMessage || "No attendance records found for this staff member.";
                tr.appendChild(td);
                bodyEl.appendChild(tr);
                return;
            }

            rows.forEach(r => {
                const tr = document.createElement("tr");

                const tdDate = document.createElement("td");
                tdDate.textContent = r.date ?? "-";
                tr.appendChild(tdDate);

                const tdStatus = document.createElement("td");
                const statusStr = String(r.status ?? "-");
                const badge = document.createElement("span");
                badge.className = `record-status status-${statusStr.toLowerCase()}`;
                badge.textContent = statusStr;
                tdStatus.appendChild(badge);
                tr.appendChild(tdStatus);

                const tdIn = document.createElement("td");
                tdIn.textContent = r.time_in ?? "-";
                tr.appendChild(tdIn);

                const tdOut = document.createElement("td");
                tdOut.textContent = r.time_out ?? "-";
                tr.appendChild(tdOut);

                bodyEl.appendChild(tr);
            });
        }
    }

    /* --------------------------------------------------------------------------
       TAB 3: SALARY
       -------------------------------------------------------------------------- */
    function salaryAcademicYear() {
        const now = new Date();
        const fallbackStart = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1;
        const saved = localStorage.getItem("school_academic_year") || "";
        return /^\d{4}-\d{4}$/.test(saved) ? saved : `${fallbackStart}-${fallbackStart + 1}`;
    }

    function salaryPeriods(year) {
        const start = Number(year.slice(0, 4));
        const labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
        return Array.from({ length: 12 }, (_, index) => {
            const month = ((index + 3) % 12) + 1;
            const dateYear = index < 9 ? start : start + 1;
            return { period: `${dateYear}-${String(month).padStart(2, "0")}`, label: `${labels[month - 1]} ${dateYear}` };
        });
    }

    function renderSalarySchedule(netSalary, payslips) {
        const year = salaryAcademicYear();
        const now = new Date();
        const currentPeriod = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
        const net = Number(netSalary || 0);
        const paidPeriods = new Set(payslips.filter(item => item.status === "Paid").map(item => item.period));
        const pending = [];
        const upcoming = [];

        if (net > 0) {
            salaryPeriods(year).forEach(item => {
                if (paidPeriods.has(item.period)) return;
                (item.period <= currentPeriod ? pending : upcoming).push(item);
            });
        }

        const fill = (id, rows, emptyText) => {
            const list = document.getElementById(id);
            if (!list) return;
            list.replaceChildren();
            if (!rows.length) {
                const empty = document.createElement("p");
                empty.className = "teacher-salary-empty";
                empty.textContent = emptyText;
                list.appendChild(empty);
                return;
            }
            rows.forEach(row => {
                const item = document.createElement("div");
                item.className = "teacher-salary-row";
                const label = document.createElement("strong");
                const value = document.createElement("span");
                const badge = document.createElement("span");
                label.textContent = row.label;
                value.textContent = formatCurrency(net);
                badge.className = `teacher-salary-badge ${id === "salaryPendingList" ? "pending" : "upcoming"}`;
                badge.textContent = id === "salaryPendingList" ? "Pending" : "Upcoming";
                item.append(label, value, badge);
                list.appendChild(item);
            });
        };

        fill("salaryPendingList", pending, net > 0 ? "No pending salary for this academic year." : "No salary structure has been set.");
        fill("salaryUpcomingList", upcoming, net > 0 ? "No upcoming salary remains in this academic year." : "No salary structure has been set.");
        setText("salaryPendingNote", net > 0 ? `Unpaid salary for months that have started · Academic Year ${year}` : "Set a salary structure to calculate pending months.");
        setText("salaryUpcomingNote", net > 0 ? `Planned salary for future months · Academic Year ${year}` : "Set a salary structure to calculate future months.");
        return { pendingTotal: pending.length * net, upcomingTotal: upcoming.length * net };
    }

    function renderSalary(data) {
        const summaryEl = document.getElementById("salarySummary");
        const historyBodyEl = document.getElementById("salaryHistoryBody");

        const earnings = Array.isArray(data?.earnings) ? data.earnings : [];
        const deductions = Array.isArray(data?.deductions) ? data.deductions : [];
        const bank = data?.bank || {};
        const payslips = Array.isArray(data?.history) ? data.history : [];
        const basicEntry = earnings.find(e => /basic/i.test(e.name || "")) || earnings[0];
        const basicPay = basicEntry ? basicEntry.amount : 0;
        const gross = Number(data?.gross || 0);
        const totalDeductions = Number(data?.total_deductions || 0);
        const net = Number(data?.net || 0);
        const schedule = renderSalarySchedule(net, payslips);

        if (summaryEl) {
            summaryEl.replaceChildren();
            summaryEl.append(
                createSummaryCard("Monthly Basic Pay", formatCurrency(basicPay)),
                createSummaryCard("Gross Monthly Salary", formatCurrency(gross)),
                createSummaryCard("Total Deductions", formatCurrency(totalDeductions)),
                createSummaryCard("Net Take Home", formatCurrency(net)),
                createSummaryCard("Pending Salary", formatCurrency(schedule.pendingTotal)),
                createSummaryCard("Upcoming Salary", formatCurrency(schedule.upcomingTotal))
            );
        }

        const fillList = (listId, entries, emptyText, totals) => {
            const dl = document.getElementById(listId);
            if (!dl) return;
            dl.replaceChildren();
            if (!entries.length) {
                const empty = document.createElement("div");
                const note = document.createElement("dd");
                note.textContent = emptyText;
                empty.appendChild(note);
                dl.appendChild(empty);
            }
            [...entries.map(e => [e.name, e.amount, ""]), ...totals].forEach(([label, amount, style, isText]) => {
                const row = document.createElement("div");
                const dt = document.createElement("dt");
                const dd = document.createElement("dd");
                dt.textContent = label;
                dd.textContent = isText ? amount : formatCurrency(amount);
                if (style) dd.style.cssText = style;
                row.append(dt, dd);
                dl.appendChild(row);
            });
        };

        fillList(
            "salaryEarningsList",
            earnings,
            "No salary has been set yet. Add it in Salary > Salary Structure.",
            [["Gross Monthly Salary", gross, "font-weight: 700; color: #15803d;"]]
        );

        const clBalance = currentStaffData?.cl_balance ?? 12;
        fillList(
            "salaryDeductionsList",
            deductions,
            "No deductions.",
            [
                ["Casual Leave (CL) Balance", `${clBalance} Days`, "", true],
                ["Total Deductions", totalDeductions, "color: #b91c1c;"],
                ["Net Take Home Salary", net, "font-weight: 700; color: #1e40af;"]
            ]
        );

        setText("salaryBankName", bank.bank_name || "-");
        setText("salaryAccountNo", bank.account_number || "-");
        setText("salaryIfsc", bank.ifsc_code || "-");
        setText("salaryPan", bank.pan_number || "-");
        setText("salaryUpi", bank.upi_id || "-");
        setText("salaryPaymentMode", bank.payment_mode || "-");

        if (historyBodyEl) {
            historyBodyEl.replaceChildren();
            if (!payslips.length) {
                const tr = document.createElement("tr");
                const td = document.createElement("td");
                td.colSpan = 8;
                td.className = "table-empty";
                td.textContent = "No salary disbursement history recorded yet.";
                tr.appendChild(td);
                historyBodyEl.appendChild(tr);
                return;
            }

            payslips.forEach(p => {
                const tr = document.createElement("tr");
                const cells = [
                    p.month_label || p.period || "-",
                    p.payment_date || "-",
                    formatCurrency(p.gross_salary),
                    formatCurrency(p.deductions),
                    formatCurrency(p.net_pay),
                    p.payment_mode || "-",
                    p.reference_no || "-"
                ];
                cells.forEach((val, idx) => {
                    const td = document.createElement("td");
                    td.textContent = val;
                    if (idx === 0 || idx === 4) td.style.fontWeight = "600";
                    tr.appendChild(td);
                });

                const tdStatus = document.createElement("td");
                const badge = document.createElement("span");
                const statusStr = String(p.status || "Paid");
                badge.className = `record-status status-${statusStr.toLowerCase()}`;
                badge.textContent = statusStr;
                tdStatus.appendChild(badge);
                tr.appendChild(tdStatus);

                historyBodyEl.appendChild(tr);
            });
        }
    }

    async function loadTabData(type, force = false) {
        if (!currentStaffKey) return;
        if (cache[type] && !force) {
            if (type === "attendance") renderAttendance(cache.attendance);
            else if (type === "salary") renderSalary(cache.salary);
            return;
        }

        if (type === "attendance") {
            if (!currentStaffKey.startsWith("teacher_")) {
                renderAttendance([], "Attendance records are not tracked here for transport drivers.");
                return;
            }
            const tId = currentStaffKey.replace("teacher_", "");
            const bodyEl = document.getElementById("attendanceBody");
            if (bodyEl) {
                bodyEl.innerHTML = '<tr><td colspan="4" class="table-empty">Loading attendance records...</td></tr>';
            }
            try {
                const data = await apiRequest("GET", `/teacher-attendance?teacher_id=${encodeURIComponent(tId)}`);
                const rows = asRows(data);
                cache.attendance = rows;
                renderAttendance(rows);
            } catch (error) {
                console.error("Error loading attendance:", error);
                if (bodyEl) {
                    bodyEl.innerHTML = '<tr><td colspan="4" class="table-empty">Could not load attendance records.</td></tr>';
                }
            }
            return;
        }

        if (type === "salary") {
            const bodyEl = document.getElementById("salaryHistoryBody");
            if (bodyEl) {
                bodyEl.innerHTML = '<tr><td colspan="8" class="table-empty">Loading salary and compensation details...</td></tr>';
            }
            try {
                const data = await apiRequest("GET", `/salary/staff/${encodeURIComponent(currentStaffKey)}`);
                cache.salary = data;
                renderSalary(data);
            } catch (error) {
                console.error("Error loading salary:", error);
                if (bodyEl) {
                    bodyEl.innerHTML = '<tr><td colspan="8" class="table-empty">Could not load salary records.</td></tr>';
                }
            }
        }
    }

    loadStaffOverview();
});
