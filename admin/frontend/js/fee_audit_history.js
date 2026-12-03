// Use the API's IST representation directly to preserve all six fractional digits.
window.appendFeeAuditHistory = function (row, events) {
    const cell = row.insertCell();
    if (!events?.length) {
        cell.textContent = "No recorded audit time";
        return;
    }
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    const creation = events.find(event => event.action === "RECORD_PAYMENT");
    summary.textContent = (creation || events[0]).ist || "Historical time unknown";
    details.append(summary);
    for (const event of events) {
        const line = document.createElement("p");
        line.textContent = event.action + " · " + (event.ist || "Historical time unknown");
        details.append(line);
        for (const [label, values] of [["Before", event.previous_values], ["After", event.updated_values]]) {
            if (values == null) continue;
            const value = document.createElement("small");
            value.textContent = label + ": " + JSON.stringify(values);
            details.append(value, document.createElement("br"));
        }
    }
    cell.append(details);
};
