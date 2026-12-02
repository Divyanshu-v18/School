/* ==========================================================================
   CLASSES PAGE
   Rows come from Settings > Classes & Sections (no hard-coded classes).
   Requires api.js and script.js.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", async () => {
    const tbody = document.querySelector(".class-table tbody");
    if (!tbody) return;

    function messageRow(text) {
        const row = tbody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 4;
        cell.textContent = text;
    }

    function valueCell(row, build) {
        const span = document.createElement("span");
        span.className = "table-value";
        build(span);
        row.insertCell().append(span);
    }

    function countText(span, count, singular, plural) {
        if (count > 0) {
            const strong = document.createElement("strong");
            strong.textContent = String(count);
            span.append(strong, document.createTextNode(` ${count === 1 ? singular : plural}`));
        } else {
            span.textContent = `0 ${plural}`;
        }
    }

    try {
        const [resStudents, resClasses, settingsClasses] = await Promise.all([
            window.authenticatedFetch(`${window.API_BASE_URL}/students`),
            window.authenticatedFetch(`${window.API_BASE_URL}/classes`),
            window.getClassSettings(true)
        ]);

        if (!resStudents.ok || !resClasses.ok) {
            throw new Error("Failed to load class statistics.");
        }

        const [students, classes] = await Promise.all([resStudents.json(), resClasses.json()]);
        if (!Array.isArray(students) || !Array.isArray(classes)) {
            throw new Error("Invalid API response.");
        }

        const studentCounts = Object.create(null);
        students.forEach((student) => {
            const key = String(student.class ?? "").trim().toUpperCase();
            if (key) studentCounts[key] = (studentCounts[key] || 0) + 1;
        });

        const subjectCounts = Object.create(null);
        classes.forEach((item) => {
            subjectCounts[String(item.name ?? "").trim().toUpperCase()] = Number(item.subject_count ?? 0);
        });

        tbody.replaceChildren();

        if (!settingsClasses.length) {
            messageRow("No classes yet. Add them in Settings > Classes & Sections.");
            return;
        }

        settingsClasses.forEach((cls) => {
            const key = String(cls.name).toUpperCase();
            const label = cls.display_name || cls.name;
            const row = tbody.insertRow();

            // Class cell
            const link = document.createElement("a");
            link.className = "class-name-link";
            link.href = `class_details.html?class=${encodeURIComponent(label)}`;

            const icon = document.createElement("span");
            icon.className = "class-icon";
            const digits = String(cls.name).match(/^\d+/);
            icon.textContent = digits ? digits[0] : label.charAt(0).toUpperCase();

            const info = document.createElement("span");
            info.className = "class-info";
            const strong = document.createElement("strong");
            strong.textContent = label;
            const small = document.createElement("small");
            small.textContent = window.classCategoryLabel(cls);
            info.append(strong, small);

            link.append(icon, info);
            row.insertCell().append(link);

            // Sections set up in Settings
            valueCell(row, (span) => {
                span.textContent = cls.sections.length
                    ? `${cls.sections.length} (${cls.sections.join(", ")})`
                    : "—";
            });

            valueCell(row, (span) => countText(span, studentCounts[key] || 0, "student", "students"));
            valueCell(row, (span) => countText(span, subjectCounts[key] || 0, "subject", "subjects"));
        });
    } catch (error) {
        console.warn("Could not load classes:", error);
        tbody.replaceChildren();
        messageRow("Could not load classes. Check your session and backend connection.");
    }
});
