/* ==========================================================================
   SETTINGS PAGE: CLASSES & SECTIONS CARD
   Save as js/settings_classes.js and load it AFTER settings.js.
   Changes here are saved instantly (they do not use the Save Changes button).
   Requires api.js and script.js.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    const listEl = document.getElementById("classList");
    const nameInput = document.getElementById("newClassName");
    const sectionsInput = document.getElementById("newClassSections");
    const addBtn = document.getElementById("addClassBtn");

    if (!listEl || !nameInput || !sectionsInput || !addBtn) return;

    const apiBase = () =>
        (window.API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

    function errorMessage(data, status) {
        if (typeof data?.detail === "string") return data.detail;
        if (Array.isArray(data?.detail) && data.detail[0]?.msg) return data.detail[0].msg;
        return `Request failed (HTTP ${status}).`;
    }

    async function request(method, path = "", body = null) {
        const response = await window.authenticatedFetch(
            `${apiBase()}/settings/classes${path}`,
            {
                method,
                headers: { "Content-Type": "application/json" },
                body: body ? JSON.stringify(body) : undefined
            }
        );

        let data = null;
        try {
            data = await response.json();
        } catch (_) {}

        if (!response.ok) {
            throw new Error(errorMessage(data, response.status));
        }

        // Other pages must reload the class list.
        if (typeof window.clearClassSettingsCache === "function") {
            window.clearClassSettingsCache();
        }
        return data;
    }

    function makeButton(label, className, onClick) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = className;
        button.textContent = label;
        button.addEventListener("click", onClick);
        return button;
    }

    function render(classes) {
        listEl.replaceChildren();

        if (!classes.length) {
            const empty = document.createElement("p");
            empty.className = "class-empty";
            empty.textContent = "No classes added yet.";
            listEl.append(empty);
            return;
        }

        classes.forEach((cls) => {
            const row = document.createElement("div");
            row.className = "class-row";

            const title = document.createElement("span");
            title.className = "class-name";
            title.textContent = cls.display_name || `Class ${cls.name}`;

            const chips = document.createElement("div");
            chips.className = "class-chips";

            cls.sections.forEach((section) => {
                const chip = document.createElement("span");
                chip.className = "class-chip";
                chip.textContent = section;

                const remove = makeButton("×", "chip-remove", () =>
                    removeSection(cls.name, section)
                );
                remove.title = `Delete section ${section}`;

                chip.append(remove);
                chips.append(chip);
            });

            row.append(
                title,
                chips,
                makeButton("+ Section", "class-action-btn", () => addSection(cls.name)),
                makeButton("Delete class", "class-action-btn danger", () => removeClass(cls.name))
            );
            listEl.append(row);
        });
    }

    // Runs a request, shows the new list, and shows any server message
    // (for example "Cannot delete Class 5: 32 linked record(s) use it.").
    async function run(action) {
        try {
            render(await action());
        } catch (error) {
            alert(error.message);
        }
    }

    function addSection(className) {
        const section = window.prompt(`New section for Class ${className} (for example A):`);
        if (!section || !section.trim()) return;

        run(() =>
            request("POST", `/${encodeURIComponent(className)}/sections`, {
                section: section.trim()
            })
        );
    }

    function removeSection(className, section) {
        if (!window.confirm(`Delete section ${section} of Class ${className}?`)) return;

        run(() =>
            request(
                "DELETE",
                `/${encodeURIComponent(className)}/sections/${encodeURIComponent(section)}`
            )
        );
    }

    function removeClass(className) {
        window.showDeleteConfirmationModal({
            title: `Delete Class ${className}?`,
            initialMessage: "Please wait a moment before confirming.",
            confirmMessage: `Delete Class ${className} and all its sections? This cannot be undone.`,
            countdownSeconds: 3,
            onConfirm: () =>
                run(() => request("DELETE", `/${encodeURIComponent(className)}`))
        });
    }

    addBtn.addEventListener("click", async () => {
        const name = nameInput.value.trim();
        if (!name) {
            alert("Enter a class name.");
            nameInput.focus();
            return;
        }

        const sections = sectionsInput.value
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean);

        const confirmed = window.confirm(
            `Create Class "${name.toUpperCase()}"?\n\n` +
            "Once a class is created it cannot be renamed. " +
            "If you make a mistake, you can delete it only while no data is linked to it."
        );
        if (!confirmed) return;

        addBtn.disabled = true;
        try {
            render(await request("POST", "", { name, sections }));
            nameInput.value = "";
            sectionsInput.value = "";
        } catch (error) {
            alert(error.message);
        } finally {
            addBtn.disabled = false;
        }
    });

    run(() => window.getClassSettings(true));
});
