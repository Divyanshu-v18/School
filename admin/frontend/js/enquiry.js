
document.addEventListener("DOMContentLoaded", () => {

    const form = document.getElementById("enquiryForm");
    const status = document.getElementById("formStatus");
    const year = document.getElementById("year");
    const dob = document.getElementById("dob");

    if (year) {
        year.textContent = new Date().getFullYear();
    }

    // Prevent selecting a future date of birth.
    if (dob) {
        dob.max = new Date().toISOString().split("T")[0];
    }

    form?.addEventListener("submit", event => {
        event.preventDefault();

        if (!form.reportValidity()) return;

        const phone = document.getElementById("phone").value.trim();

        if (!/^[6-9]\d{9}$/.test(phone)) {
            status.textContent = "Please enter a valid 10-digit Indian mobile number.";
            status.style.color = "#ff9999";
            return;
        }

        status.textContent =
            "The form is ready. Enquiry submission will be enabled when the school backend is connected.";

        status.style.color = "#e6c98c";
    });

});
