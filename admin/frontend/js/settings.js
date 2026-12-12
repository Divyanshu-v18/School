
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const form = document.getElementById("schoolSettingsForm");
    const saveBtn = document.getElementById("saveAllSettingsBtn");

    const elSchoolName = document.getElementById("setSchoolName");
    const elPrincipal = document.getElementById("setPrincipal");
    const elAcademicYear = document.getElementById("setAcademicYear");
    const elAffiliation = document.getElementById("setAffiliation");
    const elEmail = document.getElementById("setEmail");
    const elPhone = document.getElementById("setPhone");
    const elAddress = document.getElementById("setAddress");
    const elCurrency = document.getElementById("setCurrency");
    const elCutoff = document.getElementById("setCutoff");

    const DEFAULTS = {
        school_name: "Sunrise International Academy",
        principal_name: "Dr. Rajesh Sharma",
        school_email: "admin@sunriseacademy.edu",
        school_phone: "+91 98765 43210",
        school_address: "123 Education Lane, Knowledge Park, City",
        affiliation: "",
        currency: "₹ (INR)",
        cutoff_time: "09:00"
    };

    function getErrorMessage(data, fallback) {
        if (typeof data?.detail === "string") return data.detail;
        if (typeof data?.message === "string") return data.message;
        return fallback;
    }

    async function readResponse(res, fallback) {
        let data = {};

        try {
            data = await res.json();
        } catch {
            // Some responses may not contain JSON.
        }

        if (!res.ok) {
            throw new Error(getErrorMessage(data, fallback));
        }

        return data;
    }

    let initialFields = {};
    let loadedYear = "", revision;
    async function loadYear() {
        revision = undefined;
        try {
            const value = await window.schoolSession.fetchSession();
            loadedYear = value.academic_year;
            revision = value.session_revision;
            elAcademicYear.value = loadedYear;
        } catch (error) {
            if (error.name !== "AcademicSessionUnconfigured") throw error;
            const settings = await readResponse(await authenticatedFetch("/settings"), "Could not verify session configuration.");
            loadedYear = settings.academic_year ?? "";
            revision = settings.academic_session_revision ?? "0";
            elAcademicYear.value = loadedYear;
            window.schoolSession.notice("Choose an academic session explicitly, then save Settings.");
        }
    }
    async function loadSettings() {
        saveBtn.disabled = true;
        try {
            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/settings`
            );

            const data = await readResponse(
                res,
                "Failed to load settings."
            );

            if (elSchoolName) {
                elSchoolName.value = data.school_name ?? DEFAULTS.school_name;
            }
            if (elPrincipal) {
                elPrincipal.value = data.principal_name ?? DEFAULTS.principal_name;
            }
            if (elEmail) {
                elEmail.value = data.school_email ?? DEFAULTS.school_email;
            }
            if (elPhone) {
                elPhone.value = data.school_phone ?? DEFAULTS.school_phone;
            }
            if (elAddress) {
                elAddress.value = data.school_address ?? DEFAULTS.school_address;
            }
            if (elAffiliation) {
                elAffiliation.value = data.affiliation ?? DEFAULTS.affiliation;
            }
            if (elCurrency) {
                elCurrency.value = data.currency ?? DEFAULTS.currency;
            }
            if (elCutoff) {
                elCutoff.value = data.cutoff_time ?? DEFAULTS.cutoff_time;
            }
            await loadYear();
            initialFields = formValues();
            saveBtn.disabled = false;
        } catch (err) {
            console.error("Error loading settings:", err);
            alert(
                "Could not load school settings. Check your connection and try again."
            );
        }
    }

    function formValues() {
        return {
            school_name: elSchoolName?.value.trim() || "",
            principal_name: elPrincipal?.value.trim() || "",
            academic_year: elAcademicYear?.value.trim() || "",
            school_email: elEmail?.value.trim() || "",
            school_phone: elPhone?.value.trim() || "",
            school_address: elAddress?.value.trim() || "",
            affiliation: elAffiliation?.value.trim() || "",
            currency: elCurrency?.value.trim() || DEFAULTS.currency,
            cutoff_time: elCutoff?.value || DEFAULTS.cutoff_time
        };
    }

    async function saveSettings(event) {
        event.preventDefault();

        if (saveBtn?.disabled) return;

        const payload = formValues();

        if (!payload.school_name || !payload.principal_name ||
            !payload.school_address) {
            alert("Please complete the school name, principal, academic year, and address.");
            return;
        }

        if (payload.school_email &&
            !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.school_email)) {
            alert("Please enter a valid school email address.");
            elEmail?.focus();
            return;
        }

        if (payload.cutoff_time &&
            !/^([01]\d|2[0-3]):[0-5]\d$/.test(payload.cutoff_time)) {
            alert("Please enter a valid cutoff time.");
            elCutoff?.focus();
            return;
        }

        const previousText = saveBtn?.textContent || "Save Changes";
        const submittedFields = {...payload};
        const changing = payload.academic_year !== loadedYear;
        if (!changing) delete payload.academic_year;
        else if (!/^\d{4}-\d{4}$/.test(payload.academic_year) ||
            Number(payload.academic_year.slice(5)) !== Number(payload.academic_year.slice(0,4))+1) {
            alert("Enter consecutive academic years, for example 2026-2027.");
            return;
        }

        if (changing) {
            for (const key of Object.keys(payload)) {
                if (key !== "academic_year" && payload[key] === initialFields[key]) delete payload[key];
            }
        }

        try {
            if (saveBtn) {
                saveBtn.disabled = true;
                saveBtn.textContent = "Saving...";
            }

            const res = await authenticatedFetch(
                `${window.API_BASE_URL}/settings`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json", ...(changing ? {"X-Academic-Session-Revision":revision} : {}) },
                    body: JSON.stringify(payload)
                }
            );

            if (res.status === 409 && (await res.clone().json()).detail?.code === "academic_session_conflict") {
                await loadYear();
                alert("Another administrator changed the session. Review its refreshed value. Your other entries are still in the form.");
                return;
            }
            await readResponse(res, "Failed to save settings.");
            initialFields = submittedFields;
            if (changing) {
                window.schoolSession.announce();
                await loadYear();
                document.getElementById("academicSessionNotice")?.remove();
            }
            alert("School and system settings updated successfully!");
        } catch (err) {
            console.error("Error saving settings:", err);
            alert("Could not save settings: " + err.message);
        } finally {
            if (saveBtn) {
                saveBtn.disabled = revision === undefined;
                saveBtn.textContent = previousText;
            }
        }
    }

    if (form) {
        form.addEventListener("submit", saveSettings);
    }

    if (saveBtn && !form) {
        saveBtn.addEventListener("click", saveSettings);
    }

    loadSettings();
});
