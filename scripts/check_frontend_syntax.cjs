const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const root = path.resolve(__dirname, "..", "admin", "frontend");
const files = [];

function collect(directory) {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
        const full = path.join(directory, entry.name);
        if (entry.isDirectory()) collect(full);
        else if (entry.isFile() && full.endsWith(".js")) files.push(full);
    }
}

collect(path.join(root, "js"));
files.push(path.join(root, "worker.js"));

for (const file of files.sort()) {
    execFileSync(process.execPath, ["--check", file], { stdio: "inherit" });
}

console.log(`JavaScript syntax check passed for ${files.length} files.`);
