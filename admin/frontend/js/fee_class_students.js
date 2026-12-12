/* Student list (with fee totals) and per-student payment history,
   opened from Fees > Payment Records > View Students. */
(async () => {
    "use strict";
    let session;
    try { session = await window.schoolSession.check(); } catch { return; }
    const params = new URLSearchParams(window.location.search);
    const classKey = String(params.get("class") || "").trim().toUpperCase();
    const academicYear = session.academic_year;
    const yearQuery = academicYear ? `&academic_year=${encodeURIComponent(academicYear)}` : "";
    const openStudentId = String(params.get("student_id") || "").trim();
    const fromStudentsTab = params.get("from") === "students";
    const fromProfile = params.get("from") === "profile";   // opened from a student's profile (Fees tab)
    const profileReturnUrl = params.get("return_url");

    const classLabel = key => window.getClassLabel(key);
    const normalize = value => String(value || "").trim().replace(/^class\s+/i, "").toUpperCase();
    const money = value => `₹${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
    const formatDate = iso => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });

    const listView = document.getElementById("studentListView");
    const detailView = document.getElementById("studentDetailView");
    const body = document.getElementById("classStudentsBody");
    const historyBody = document.getElementById("studentHistoryBody");
    const scheduleBody = document.getElementById("studentScheduleBody");
    const otherFeesBody = document.getElementById("studentOtherFeesBody");
    const frequencyLabels = { monthly: "Monthly", quarterly: "Quarterly", half_yearly: "Half-yearly", yearly: "Yearly", one_time: "One time" };
    const errorBox = document.getElementById("classStudentsError");
    const dialog = document.getElementById("paymentDialog");
    const form = document.getElementById("paymentForm");
    const dialogError = document.getElementById("paymentDialogError");
    const field = id => document.getElementById(id);
    let currentStudent = null, currentRoll = null, currentYear = academicYear;
    let editing = null, listDirty = false;

    document.getElementById("classStudentsTitle").textContent = `${classLabel(classKey)} Students`;
    document.getElementById("classStudentsYear").textContent = academicYear ? `Academic Year ${academicYear}` : "";
    document.getElementById("backToPaymentRecords").addEventListener("click", () => {
        window.location.href = academicYear ? `fees.html?tab=payments&academic_year=${encodeURIComponent(academicYear)}` : "fees.html?tab=payments";
    });
    if (fromProfile) document.getElementById("backToStudents").textContent = "← Back to Student Profile";

    // Tell other open pages (e.g. the student profile) that fee data changed.
    function notifyFeesUpdated() {
        try { localStorage.setItem("school_fees_updated", String(Date.now())); } catch (_) {}
        try {
            if ("BroadcastChannel" in window) {
                const channel = new BroadcastChannel("school-fees");
                channel.postMessage({ type: "fees-updated", studentId: openStudentId || (currentStudent && currentStudent.student_id) });
                channel.close();
            }
        } catch (_) {}
    }

    // Fees tabs: jump to the matching tab on the main Fees page, keeping the academic year.
    const activeTab = fromStudentsTab || fromProfile ? "students" : "payments";
    document.querySelectorAll(".fee-tabs .tab-btn").forEach(button => {
        const isActive = button.dataset.tab === activeTab;
        button.classList.toggle("active", isActive);
        if (isActive) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
        button.addEventListener("click", () => {
            window.location.href = `fees.html?tab=${encodeURIComponent(button.dataset.tab)}`;
        });
    });
    document.getElementById("backToStudents").addEventListener("click", () => {
        if (fromProfile) {  // opened from the student profile: go back to its Fees tab
            const back = new URLSearchParams({ student_id: openStudentId, tab: "fees" });
            if (profileReturnUrl) back.set("return_url", profileReturnUrl);
            window.location.href = `student_details.html?${back.toString()}`;
            return;
        }
        if (fromStudentsTab) {  // opened from Fees > Students: go back to that tab
            window.location.href = "fees.html?tab=students";
            return;
        }
        detailView.hidden = true; listView.hidden = false; errorBox.hidden = true;
        if (listDirty) { listDirty = false; loadStudents(); }
    });

    async function getJson(url) {
        const response = await window.authenticatedFetch(url);
        const data = await response.json();
        if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
        return data;
    }

    function showError(message) { errorBox.textContent = message; errorBox.hidden = false; }

    function messageRow(target, columns, message) {
        target.replaceChildren();
        const row = document.createElement("tr"); const cell = document.createElement("td");
        cell.colSpan = columns; cell.textContent = message; row.appendChild(cell); target.appendChild(row);
    }

    function statusBadge(status) {
        const badge = document.createElement("span");
        badge.className = `status-badge ${String(status || "").toLowerCase()}`;
        badge.textContent = status || "—";
        return badge;
    }

    /* ---------- View 2: payment history ---------- */
    async function openStudent(student, roll) {
        currentStudent = student; currentRoll = roll;
        errorBox.hidden = true;
        document.getElementById("studentDetailName").textContent = student.full_name || `Student ${student.student_id}`;
        document.getElementById("studentDetailMeta").textContent = `Roll No. ${roll} · ${classLabel(classKey)}${student.section ? ` · Section ${student.section}` : ""}`;
        document.getElementById("studentDetailYear").textContent = academicYear ? `Academic Year ${academicYear}` : "";
        ["studentTotalFee", "studentPaidFee", "studentPendingFee"].forEach(id => { document.getElementById(id).textContent = "…"; });
        messageRow(scheduleBody, 9, "Loading fee schedule…");
        messageRow(otherFeesBody, 9, "Loading other fees…");
        messageRow(historyBody, 9, "Loading payment history…");
        listView.hidden = true; detailView.hidden = false;
        await loadStudentDetail();
    }

    let latestPaymentData = null;

    async function loadStudentDetail() {
        try {
            const data = await getJson(`/fees/student-payments?student_id=${encodeURIComponent(currentStudent.student_id)}${yearQuery}`);
            latestPaymentData = data;
            currentYear = data.academic_year;
            document.getElementById("studentTotalFee").textContent = money(data.summary.total_fee);
            document.getElementById("studentPaidFee").textContent = money(data.summary.paid_amount);
            document.getElementById("studentPendingFee").textContent = money(data.summary.pending_amount);

            // Fine policy banner
            const policyBar = document.getElementById("studentFinePolicyBar");
            const policyText = document.getElementById("studentFinePolicyText");
            const policyBtn = document.getElementById("toggleAnnualExemptionBtn");
            if (policyBar && data.fine_policy && data.fine_policy.enabled) {
                policyBar.hidden = false;
                if (data.fine_policy.exempt_all) {
                    policyText.innerHTML = `<strong>Annual Fine Exemption Active</strong> · All late fines for ${currentYear} are waived for this student.`;
                    policyBtn.textContent = "Revoke Annual Exemption";
                    policyBtn.onclick = async () => {
                        if (!confirm("Revoke annual fine exemption for this student?")) return;
                        try {
                            const res = await window.authenticatedFetch("/fees/student-fine-waiver", {
                                method: "PUT",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({
                                    academic_year: currentYear,
                                    student_id: Number(currentStudent.student_id),
                                    fee_type: "*",
                                    period: "ALL",
                                    waived: false
                                })
                            });
                            if (!res.ok) {
                                const err = await res.json();
                                throw new Error(err.detail || "Unable to revoke exemption.");
                            }
                            listDirty = true;
                            notifyFeesUpdated();
                            await loadStudentDetail();
                        } catch (e) {
                            alert(e.message);
                        }
                    };
                } else {
                    policyText.innerHTML = `<strong>Late Fine Policy Active</strong> · Late fines charged after due date.`;
                    policyBtn.textContent = "Exempt All Fines for Year";
                    policyBtn.onclick = async () => {
                        const reason = prompt("Enter reason for annual late fine exemption:");
                        if (!reason || !reason.trim()) return;
                        try {
                            const res = await window.authenticatedFetch("/fees/student-fine-waiver", {
                                method: "PUT",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({
                                    academic_year: currentYear,
                                    student_id: Number(currentStudent.student_id),
                                    fee_type: "*",
                                    period: "ALL",
                                    waived: true,
                                    reason: reason.trim()
                                })
                            });
                            if (!res.ok) {
                                const err = await res.json();
                                throw new Error(err.detail || "Unable to exempt fines.");
                            }
                            listDirty = true;
                            notifyFeesUpdated();
                            await loadStudentDetail();
                        } catch (e) {
                            alert(e.message);
                        }
                    };
                }
            } else if (policyBar) {
                policyBar.hidden = true;
            }

            renderSchedule(data.schedule || []);
            renderOtherFees(data.other_fees || []);
            renderHistory(data.payments || []);
        } catch (error) {
            console.error("Unable to load payment history:", error);
            showError(`Unable to load payment history: ${error.message}`);
            messageRow(scheduleBody, 10, "Fee schedule could not be loaded.");
            messageRow(otherFeesBody, 9, "Other fees could not be loaded.");
            messageRow(historyBody, 9, "Payment history could not be loaded.");
        }
    }

    /* ---------- Update payment dialog ---------- */
    const todayIso = () => { const now = new Date(); return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };

    function syncDialogFields() {
        const status = field("paymentStatus").value;
        field("paymentAmountRow").hidden = status !== "Partial";
        field("paymentDetailRows").hidden = status === "Pending";
        field("paymentAmount").required = status === "Partial";
    }

    let collecting = false;
    function storageKey() {
        const user = window.getAdminSession()?.user;
        if (!user?.username) throw new Error("Sign in again to recover your payment draft.");
        return "fee-collection-pending:" + user.username;
    }

    function pendingCollection() {
        return JSON.parse(sessionStorage.getItem(storageKey()) || "null");
    }

    function renderPending(message) {
        const pending = pendingCollection();
        field("pendingCollection").hidden = !pending;
        if (pending) {
            field("pendingCollectionMessage").textContent = message ||
                `Verify or retry the payment for student #${pending.student_id}, ${pending.fee_type}, ${pending.period} (${pending.academic_year}).`;
        }
    }

    function openPaymentDialog(info) {
        if (collecting) return;
        try {
            if (pendingCollection()) {
                renderPending();
                field("retryCollection").focus();
                return;
            }
        } catch (error) { showError(error.message); return; }
        editing = info;
        editing.idempotencyKey = crypto.randomUUID();
        dialogError.hidden = true;
        field("paymentDialogTitle").textContent = `Record payment · ${info.label}`;
        field("paymentDialogInfo").textContent = `${info.feeType} (${info.label})`;

        const isMonthly = Boolean(info.period && info.period !== "ALL" && !info.period.startsWith("ALL"));
        const baseAmount = Number(info.baseAmount !== undefined ? info.baseAmount : (info.due || 0));
        const lateFee = Number(info.lateFee || 0);
        const previouslyPaid = Number(info.paid || 0);
        const advance = Number(info.advanceApplied || 0);

        const waiverSection = field("dialogWaiverSection");
        const waiveCheckbox = field("dialogWaiveFine");
        if (isMonthly && (lateFee > 0 || info.fine > 0)) {
            waiverSection.hidden = window.getAdminSession()?.user?.role !== "admin";
            waiveCheckbox.checked = Boolean(info.fineWaived);
        } else {
            waiverSection.hidden = true;
            waiveCheckbox.checked = false;
        }

        function syncBreakdown() {
            const isWaived = isMonthly && waiveCheckbox.checked;
            const waivedAmount = isWaived ? Number(info.fine > 0 ? info.fine : lateFee) : 0;
            const curTotalDue = isWaived ? baseAmount : info.due;
            const curRemaining = Number(isWaived ? info.collectibleIfWaived : info.collectible);

            field("dialogBaseFee").textContent = money(baseAmount);

            const lateFineRow = field("dialogLateFineRow");
            if (lateFee > 0 || info.fine > 0) {
                lateFineRow.hidden = false;
                field("dialogLateFine").textContent = money(info.fine > 0 ? info.fine : lateFee);
            } else {
                lateFineRow.hidden = true;
            }

            const fineWaivedRow = field("dialogFineWaivedRow");
            if (waivedAmount > 0) {
                fineWaivedRow.hidden = false;
                field("dialogFineWaived").textContent = `-${money(waivedAmount)}`;
            } else {
                fineWaivedRow.hidden = true;
            }

            field("dialogTotalDue").textContent = money(curTotalDue);
            field("dialogPreviouslyPaid").textContent = money(previouslyPaid);
            field("dialogRemainingBalance").textContent = money(curRemaining);

            const advanceRow = field("dialogAdvanceRow");
            if (advance > 0) {
                advanceRow.hidden = false;
                field("dialogAdvanceCredit").textContent = money(advance);
            } else {
                advanceRow.hidden = true;
            }

            if (field("paymentStatus").value === "Partial") {
                field("paymentAmount").value = curRemaining > 0 ? curRemaining : "";
            }
            field("paymentAmount").removeAttribute("max");
        }

        waiveCheckbox.onchange = syncBreakdown;
        syncBreakdown();

        const txnsBox = field("dialogPreviousTxns");
        const txnsList = field("dialogTxnList");
        txnsList.replaceChildren();
        const periodPayments = (latestPaymentData?.payments || []).filter(
            p => (p.fee_period === info.period || p.month === info.label) && (p.head_id ? p.head_id === info.headId : p.fee_type === info.feeType)
        );
        if (periodPayments.length > 0) {
            txnsBox.hidden = false;
            periodPayments.forEach(p => {
                const li = document.createElement("li");
                li.style.padding = "3px 0";
                li.style.borderBottom = "1px solid #f0f0f0";
                li.style.display = "flex";
                li.style.justifyContent = "space-between";
                const isRev = p.status === "Reversed" || p.is_reversed;
                li.textContent = `${formatDate(p.payment_date)} · ${p.payment_mode || "Cash"}: ${money(p.amount_paid)}${isRev ? " (Reversed)" : ""}`;
                txnsList.appendChild(li);
            });
        } else {
            txnsBox.hidden = true;
        }

        const initialRemaining = Number(info.collectible);
        if (initialRemaining <= 0 && previouslyPaid > 0) {
            field("paymentStatus").value = "Paid";
        } else if (previouslyPaid > 0) {
            field("paymentStatus").value = "Partial";
        } else {
            field("paymentStatus").value = "Paid";
        }

        field("paymentAmount").value = initialRemaining > 0 ? initialRemaining : "";
        field("paymentDate").value = todayIso();
        field("paymentMode").value = "Cash";
        field("paymentRemarks").value = "";
        syncDialogFields();
        dialog.showModal();
    }

    field("paymentStatus").addEventListener("change", syncDialogFields);
    field("paymentCancel").addEventListener("click", () => dialog.close());
    field("paymentDialogClose").addEventListener("click", () => dialog.close());

    async function sendCollection(buildRequest) {
        if (collecting) return;
        collecting = true;
        const saveButton = field("paymentSave");
        saveButton.disabled = true;
        saveButton.textContent = "Processing…";
        field("retryCollection").disabled = true;
        field("retryCollection").textContent = "Processing…";
        field("resolveCollection").disabled = true;
        let saved = false;
        try {
            const key = storageKey();
            const draft = pendingCollection();
            if (draft && draft.draft_revision !== session.session_revision) {
                field("resolveCollection").hidden = false;
                throw new Error("This payment draft belongs to an earlier session. Check its receipt history before clearing it.");
            }
            const {draft_revision, ...body} = draft || {...buildRequest(), draft_revision:session.session_revision};
            sessionStorage.setItem(key, JSON.stringify({...body,draft_revision}));
            saved = true;
            const response = await window.authenticatedFetch("/fees/student-payments", {
                method: "PUT", headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body), signal: AbortSignal.timeout(30000),
            });
            const data = await response.json();
            if (!response.ok) {
                if ([400, 404, 422].includes(response.status)) {
                    sessionStorage.removeItem(key);
                    saved = false;
                    renderPending();
                }
                if (response.status === 409) field("resolveCollection").hidden = false;
                throw new Error(typeof data.detail === "string" ? data.detail : "Check the payment details.");
            }
            if (!data.payment_id) throw new Error("Receipt confirmation was incomplete.");
            sessionStorage.removeItem(key);
            saved = false;
            renderPending();
            field("resolveCollection").hidden = true;
            dialog.close();
            listDirty = true;
            notifyFeesUpdated();
            if (currentStudent) await loadStudentDetail(); else await loadStudents();
        } catch (error) {
            if (saved) {
                dialog.close();
                if (!window.getAdminSession()) return;
                renderPending("Payment outcome requires confirmation. " + error.message + " Retry the saved payment.");
            } else if (dialog.open) {
                dialogError.textContent = error.message; dialogError.hidden = false;
            } else showError(error.message);
        } finally {
            collecting = false;
            saveButton.disabled = false;
            saveButton.textContent = "Save";
            field("retryCollection").disabled = false;
            field("retryCollection").textContent = "Retry same payment";
            field("resolveCollection").disabled = false;
        }
    }

    field("retryCollection").onclick = () => sendCollection(() => { throw new Error("No saved payment."); });
    field("resolveCollection").onclick = () => {
        if (collecting || !confirm("Have you checked payment history and confirmed the outcome of this collection?")) return;
        sessionStorage.removeItem(storageKey());
        field("resolveCollection").hidden = true;
        renderPending();
    };

    form.addEventListener("submit", event => {
        event.preventDefault();
        if (!dialog.open || !editing || !currentStudent) return;
        sendCollection(() => {
            const status = field("paymentStatus").value;
            const isMonthly = Boolean(editing.period && editing.period !== "ALL" && !editing.period.startsWith("ALL"));
            const body = {
                academic_year: currentYear,
                student_id: Number(currentStudent.student_id),
                student_name: currentStudent.full_name || null,
                fee_type: editing.feeType,
                period: editing.period,
                status,
                amount_paid: status === "Partial" ? field("paymentAmount").value : null,
                payment_date: status === "Pending" ? null : field("paymentDate").value || null,
                payment_mode: status === "Pending" ? null : field("paymentMode").value,
                remarks: status === "Pending" ? null : field("paymentRemarks").value.trim() || null,
                idempotency_key: editing.idempotencyKey,
                waive_fine: (isMonthly && !field("dialogWaiverSection").hidden) ? field("dialogWaiveFine").checked : null,
            };
            return body;
        });
    });

    function updateButton(info) {
        const cell = document.createElement("td"); const button = document.createElement("button");
        button.type = "button"; button.className = "view-students-btn"; button.textContent = "Update";
        button.addEventListener("click", () => openPaymentDialog(info));
        cell.appendChild(button);
        return cell;
    }

    function displayRemarks(value) {
        // Older receipts may contain actor and idempotency markers. They are
        // internal metadata, not an administrator-entered receipt remark.
        // Preserve the stored value and any meaningful text (including a
        // reversal annotation), but do not expose those markers in the UI.
        const visible = String(value || "")
            .replace(/\s*\[by:[^\]]*\]/gi, "")
            .replace(/\s*\[idemp:[^\]]*\]/gi, "")
            .replace(/\s+\|\s*$/, "")
            .trim();
        return visible || "—";
    }

    function renderSchedule(schedule) {
        scheduleBody.replaceChildren();
        if (!schedule.length) { messageRow(scheduleBody, 10, "No monthly fee is set in Fee Structure for this class."); return; }
        schedule.forEach(item => {
            const row = document.createElement("tr");
            
            // Month, Fee Head, Base Fee
            [item.period, item.fee_type, money(item.amount)].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });

            // Late fine cell with interactive Waive / Charge controls
            const fineCell = document.createElement("td");
            if (item.late_fee <= 0) {
                fineCell.textContent = "—";
            } else if (item.fine_waived) {
                const badge = document.createElement("span");
                badge.className = "status-badge";
                badge.style.background = "#e8f0e6";
                badge.style.color = "#2e6a38";
                badge.style.fontSize = "11px";
                badge.textContent = "Waived";
                fineCell.appendChild(badge);

                if (item.waived_month) {
                    const unwaiveBtn = document.createElement("button");
                    unwaiveBtn.type = "button";
                    unwaiveBtn.className = "head-action-btn";
                    unwaiveBtn.style.fontSize = "11px";
                    unwaiveBtn.style.padding = "1px 5px";
                    unwaiveBtn.style.marginLeft = "4px";
                    unwaiveBtn.textContent = "Charge";
                    unwaiveBtn.title = "Remove waiver and charge late fine";
                    unwaiveBtn.addEventListener("click", async () => {
                        if (!confirm(`Remove fine waiver for ${item.period}?`)) return;
                        try {
                            const res = await window.authenticatedFetch("/fees/student-fine-waiver", {
                                method: "PUT",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({
                                    academic_year: currentYear,
                                    student_id: Number(currentStudent.student_id),
                                    fee_type: item.fee_type,
                                    period: item.period_key,
                                    waived: false
                                })
                            });
                            if (!res.ok) {
                                const err = await res.json();
                                throw new Error(err.detail || "Unable to remove waiver.");
                            }
                            listDirty = true;
                            notifyFeesUpdated();
                            await loadStudentDetail();
                        } catch (e) {
                            alert(e.message);
                        }
                    });
                    fineCell.appendChild(unwaiveBtn);
                }
            } else if (item.fine > 0) {
                const fineVal = document.createElement("span");
                fineVal.style.color = "#a83232";
                fineVal.style.fontWeight = "600";
                fineVal.textContent = money(item.fine);
                fineCell.appendChild(fineVal);

                const waiveBtn = document.createElement("button");
                waiveBtn.type = "button";
                waiveBtn.className = "head-action-btn";
                waiveBtn.style.fontSize = "11px";
                waiveBtn.style.padding = "1px 5px";
                waiveBtn.style.marginLeft = "4px";
                waiveBtn.textContent = "Waive";
                waiveBtn.title = "Waive late fine for this month";
                waiveBtn.addEventListener("click", async () => {
                    const reason = prompt(`Enter reason for waiving fine of ${money(item.fine)} for ${item.period}:`);
                    if (!reason || !reason.trim()) return;
                    try {
                        const res = await window.authenticatedFetch("/fees/student-fine-waiver", {
                            method: "PUT",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                academic_year: currentYear,
                                student_id: Number(currentStudent.student_id),
                                fee_type: item.fee_type,
                                period: item.period_key,
                                waived: true,
                                reason: reason.trim()
                            })
                        });
                        if (!res.ok) {
                            const err = await res.json();
                            throw new Error(err.detail || "Unable to waive fine.");
                        }
                        listDirty = true;
                        notifyFeesUpdated();
                        await loadStudentDetail();
                    } catch (e) {
                        alert(e.message);
                    }
                });
                fineCell.appendChild(waiveBtn);
            } else {
                fineCell.textContent = "—";
            }
            row.appendChild(fineCell);

            // Paid, Due Date
            [money(item.paid_amount), item.due_date ? formatDate(item.due_date) : "—"].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            const statusCell = document.createElement("td"); statusCell.appendChild(statusBadge(item.status)); row.appendChild(statusCell);
            [item.payment_date ? formatDate(item.payment_date) : "—", item.payment_mode || "—"].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            row.appendChild(updateButton({
                label: item.period,
                feeType: item.fee_type, headId: item.head_id,
                period: item.period_key,
                baseAmount: item.amount,
                lateFee: item.late_fee,
                fine: item.fine,
                fineWaived: item.fine_waived,
                due: item.total_due,
                status: item.status,
                paid: item.paid_amount,
                collectible: item.collectible,
                collectibleIfWaived: item.collectible_if_waived,
                advanceApplied: item.advance_applied,
                paymentDate: item.payment_date,
                mode: item.payment_mode,
                remarks: item.remarks
            }));
            scheduleBody.appendChild(row);
        });
    }

    function renderOtherFees(fees) {
        otherFeesBody.replaceChildren();
        if (!fees.length) { messageRow(otherFeesBody, 9, "No other fees are set in Fee Structure for this class."); return; }
        fees.forEach(fee => {
            const row = document.createElement("tr");
            const frequency = `${frequencyLabels[fee.frequency] || fee.frequency}${fee.installments > 1 ? ` · ${money(fee.unit_amount)} × ${fee.installments}` : ""}`;
            
            const nameCell = document.createElement("td");
            nameCell.textContent = fee.is_historical ? `${fee.fee_type} (Archived)` : fee.fee_type;
            row.appendChild(nameCell);

            [frequency, money(fee.total_amount), money(fee.paid_amount),
             fee.due_date ? formatDate(fee.due_date) : "—"].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            const statusCell = document.createElement("td"); statusCell.appendChild(statusBadge(fee.status)); row.appendChild(statusCell);
            [fee.payment_date ? formatDate(fee.payment_date) : "—", fee.payment_mode || "—"].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            row.appendChild(updateButton({
                label: fee.fee_type,
                feeType: fee.fee_type, headId: fee.head_id,
                period: "ALL",
                baseAmount: fee.total_amount,
                due: fee.total_due,
                status: fee.status,
                paid: fee.paid_amount,
                collectible: fee.collectible,
                collectibleIfWaived: fee.collectible_if_waived,
                paymentDate: fee.payment_date,
                mode: fee.payment_mode,
                remarks: fee.remarks
            }));
            otherFeesBody.appendChild(row);
        });
    }

    function renderHistory(payments) {
        historyBody.replaceChildren();
        if (!payments.length) { messageRow(historyBody, 9, "No payments recorded yet for the fees currently set in Fee Structure."); return; }
        payments.forEach(payment => {
            const row = document.createElement("tr");
            const isRev = payment.status === "Reversed" || payment.is_reversed;
            if (isRev) {
                row.style.opacity = "0.75";
                row.style.backgroundColor = "#faf8f7";
            }
            [payment.month, payment.fee_type, money(payment.amount_paid), formatDate(payment.payment_date), payment.payment_mode || "—"].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            window.appendFeeAuditHistory(row, payment.audit_history);
            const statusCell = document.createElement("td");
            if (isRev) {
                const badge = document.createElement("span");
                badge.className = "status-badge status-pending";
                badge.style.background = "#e5d0cf";
                badge.style.color = "#7a2720";
                badge.textContent = "Reversed";
                statusCell.appendChild(badge);
            } else {
                statusCell.appendChild(statusBadge(payment.status));
            }
            row.appendChild(statusCell);

            const remarks = document.createElement("td");
            remarks.textContent = displayRemarks(payment.remarks);
            if (isRev) {
                remarks.style.color = "#7a2720";
                remarks.style.fontSize = "12px";
            }
            row.appendChild(remarks);

            const actionCell = document.createElement("td");
            if (!isRev && payment.payment_id) {
                const revBtn = document.createElement("button");
                revBtn.type = "button";
                revBtn.className = "view-students-btn";
                revBtn.style.padding = "4px 8px";
                revBtn.style.fontSize = "12px";
                revBtn.style.background = "#f4f1ee";
                revBtn.style.color = "#8b3a32";
                revBtn.style.borderColor = "#dfc8c4";
                revBtn.textContent = "Reverse";
                revBtn.addEventListener("click", async () => {
                    const reason = window.prompt(`Enter reason for reversing payment of ${money(payment.amount_paid)}:`);
                    if (!reason || !reason.trim()) return;
                    revBtn.disabled = true;
                    try {
                        const res = await window.authenticatedFetch(`/fees/student-payments/${payment.payment_id}/reverse`, {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ reason: reason.trim() }),
                        });
                        const data = await res.json();
                        if (!res.ok) throw new Error(data.detail || "Unable to reverse payment.");
                        listDirty = true;
                        notifyFeesUpdated();
                        await loadStudentDetail();
                    } catch (err) {
                        alert(err.message || "Failed to reverse payment.");
                    } finally {
                        revBtn.disabled = false;
                    }
                });
                actionCell.appendChild(revBtn);
            } else {
                actionCell.textContent = "—";
            }
            row.appendChild(actionCell);

            historyBody.appendChild(row);
        });
    }

    /* ---------- View 1: students of the class ---------- */
    const rollOf = student => student.roll_no || student.roll_number || student.student_id;

    function renderStudents(students, feeByStudent) {
        body.replaceChildren();
        if (!students.length) { messageRow(body, 8, "No students are enrolled in this class."); return; }
        students.forEach(student => {
            const fee = feeByStudent.get(Number(student.student_id)) || { total_fee: 0, paid_amount: 0, pending_amount: 0 };
            const roll = rollOf(student);
            const row = document.createElement("tr");
            [roll, student.full_name, classLabel(normalize(student.class)), student.section || "—",
             money(fee.total_fee), money(fee.due_to_date), money(fee.received_amount), money(fee.paid_amount), money(fee.advance_balance), money(fee.outstanding), money(fee.overdue_amount), money(fee.pending_amount)].forEach(value => {
                const cell = document.createElement("td"); cell.textContent = value; row.appendChild(cell);
            });
            const action = document.createElement("td"); const button = document.createElement("button");
            button.type = "button"; button.className = "view-students-btn"; button.textContent = "View More";
            button.addEventListener("click", () => openStudent(student, roll));
            action.appendChild(button); row.appendChild(action); body.appendChild(row);
        });
        document.getElementById("classStudentsSubtitle").textContent = `${students.length} student${students.length === 1 ? "" : "s"} enrolled in ${classLabel(classKey)}.`;
    }

    async function loadStudents() {
        if (!classKey) { messageRow(body, 8, "A class was not selected."); return; }
        try {
            const [students, fees] = await Promise.all([
                getJson("/students"),
                getJson(`/fees/class-students?class_key=${encodeURIComponent(classKey)}${yearQuery}`),
            ]);
            if (!Array.isArray(students)) throw new Error("Unable to load students.");
            const feeByStudent = new Map((fees.students || []).map(item => [Number(item.student_id), item]));
            const classStudents = students.filter(student => normalize(student.class) === classKey);
            renderStudents(classStudents, feeByStudent);
            if (openStudentId) {  // arrived from Fees > Students: open that student's payments directly
                const match = classStudents.find(student => String(student.student_id) === openStudentId);
                if (match) openStudent(match, rollOf(match)); else showError("That student was not found in this class.");
            }
        } catch (error) {
            console.error("Unable to load class students:", error);
            showError(`Unable to load students: ${error.message}`);
            messageRow(body, 8, "Student records could not be loaded.");
        }
    }

    loadStudents();
    if (window.getAdminSession()) {
        try { renderPending(); } catch (error) { showError(error.message); }
    }
})();
