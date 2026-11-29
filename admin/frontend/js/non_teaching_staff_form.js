
document.addEventListener("DOMContentLoaded", function () {

    const staffForm = document.getElementById("staffForm");

    const designation = document.getElementById("designation");
    const otherRoleGroup = document.getElementById("otherRoleGroup");
    const otherDesignation = document.getElementById("otherDesignation");


    // =====================================
    // DATE FORMAT: DD-MM-YYYY
    // =====================================

    function setupDateInput(input) {

        input.addEventListener("input", function () {

            let digits = this.value.replace(/\D/g, "").slice(0, 8);

            let formatted = digits;

            if (digits.length > 4) {
                formatted =
                    digits.slice(0, 2) + "-" +
                    digits.slice(2, 4) + "-" +
                    digits.slice(4);

            } else if (digits.length > 2) {
                formatted =
                    digits.slice(0, 2) + "-" +
                    digits.slice(2);
            }

            this.value = formatted;
            this.setCustomValidity("");

        });


        input.addEventListener("blur", function () {

            if (!this.value.trim()) {
                this.setCustomValidity("");
                return;
            }

            const match = this.value.match(
                /^(\d{2})-(\d{2})-(\d{4})$/
            );

            if (!match) {
                this.setCustomValidity(
                    "Enter date in DD-MM-YYYY format."
                );
                return;
            }

            const day = Number(match[1]);
            const month = Number(match[2]);
            const year = Number(match[3]);

            const date = new Date(year, month - 1, day);

            const isValid =
                date.getFullYear() === year &&
                date.getMonth() === month - 1 &&
                date.getDate() === day;

            if (!isValid) {
                this.setCustomValidity(
                    "Please enter a valid date."
                );
                return;
            }

            const today = new Date();
            today.setHours(0, 0, 0, 0);

            if (date > today) {
                this.setCustomValidity(
                    "Future dates are not allowed."
                );
                return;
            }

            this.setCustomValidity("");

        });

    }


    // Apply date formatting to both date fields

    document.querySelectorAll(".date-input").forEach(function (input) {
        setupDateInput(input);
    });


    // =====================================
    // OTHER JOB ROLE
    // =====================================

    designation.addEventListener("change", function () {

        const isOther = this.value === "Other";

        otherRoleGroup.hidden = !isOther;

        otherDesignation.required = isOther;

        if (!isOther) {
            otherDesignation.value = "";
        }

    });


    // =====================================
    // RESET FORM
    // =====================================

    staffForm.addEventListener("reset", function () {

        setTimeout(function () {

            otherRoleGroup.hidden = true;
            otherDesignation.required = false;

            document.querySelectorAll(".date-input").forEach(function (input) {
                input.setCustomValidity("");
            });

        }, 0);

    });


    // =====================================
    // FORM SUBMISSION
    // =====================================

    function convertDate(dateString) {
        if (!dateString) return null;
        const match = dateString.trim().match(/^(\d{2})-(\d{2})-(\d{4})$/);
        if (!match) return null;
        return `${match[3]}-${match[2]}-${match[1]}`;
    }

    staffForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        if (!staffForm.checkValidity()) {
            staffForm.reportValidity();
            return;
        }

        if (!window.api || typeof window.api.post !== "function") {
            alert("API client is unavailable. Please reload the page.");
            return;
        }

        const formData = new FormData(staffForm);
        const staffData = Object.fromEntries(formData.entries());

        const post = staffData.designation === "Other"
            ? (staffData.other_designation || "").trim()
            : (staffData.designation || "").trim();

        const dateOfBirth = convertDate(staffData.dob);
        const dateOfJoining = convertDate(staffData.joining_date);

        if (staffData.dob && !dateOfBirth) {
            alert("Please enter Date of Birth in DD-MM-YYYY format.");
            return;
        }

        if (!dateOfJoining) {
            alert("Please enter Joining Date in DD-MM-YYYY format.");
            return;
        }

        const payload = {
            full_name: (staffData.full_name || "").trim(),
            post,
            department: (staffData.department || "").trim() || null,
            gender: (staffData.gender || "").trim() || "Male",
            phone: (staffData.phone || "").trim(),
            email: (staffData.email || "").trim(),
            blood_group: (staffData.blood_group || "").trim() || null,
            street: (staffData.address || "").trim() || null,
            city: null,
            state: null,
            pincode: null,
            category: null,
            qualification: null,
            cl: null,
            date_of_birth: dateOfBirth,
            date_of_joining: dateOfJoining
        };

        const submitBtn = staffForm.querySelector('button[type="submit"]');
        const originalText = submitBtn ? submitBtn.textContent : "";
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = "Registering...";
        }

        try {
            const response = await window.api.post("/non-teaching-staff", payload);
            let res = null;
            try {
                res = await response.json();
            } catch {
                res = null;
            }

            if (!response.ok) {
                const detail = res && typeof res.detail === "string"
                    ? res.detail
                    : Array.isArray(res?.detail)
                        ? res.detail.map(err => err.msg || "Validation error").join(", ")
                        : `Failed to register non-teaching staff (HTTP ${response.status}).`;
                throw new Error(detail);
            }

            alert((res && res.message) || "Non-teaching staff member added successfully!");
            window.location.href = "non_teaching_staff.html";
        } catch (error) {
            console.error("Non-teaching staff registration error:", error);
            alert((error && error.message) || "Failed to register non-teaching staff.");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        }

    });

});
