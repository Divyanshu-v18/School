const globals = require("globals");

module.exports = [
  {
    ignores: [
      "admin/frontend/js.zip",
      "admin/frontend/**/*.min.js",
      "node_modules/**"
    ]
  },
  {
    files: ["admin/frontend/js/**/*.js"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "script",
      globals: {
        ...globals.browser,
        ...globals.es2021,
        API_BASE_URL: "writable",
        authenticatedFetch: "readonly",
        getAdminSession: "readonly",
        updateUrgentNotifications: "readonly",
        updateUrgentBellBadge: "readonly",
        performAppLogout: "readonly",
        confirmAndLogout: "readonly",
        showDeleteConfirmationModal: "readonly"
      }
    },
    rules: {
      "no-undef": "error",
      "no-dupe-args": "error",
      "no-dupe-else-if": "error",
      "no-duplicate-case": "error",
      "no-func-assign": "error",
      "no-unreachable": "error",
      "no-unreachable-loop": "error",
      "no-constant-condition": ["error", { "checkLoops": false }],
      "no-self-assign": "error",
      "no-redeclare": "warn",
      "no-unused-vars": "off",
      "no-console": "off"
    }
  },
  {
    files: ["admin/frontend/worker.js"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: { ...globals.es2021, ...globals.serviceworker }
    },
    rules: {
      "no-undef": "error",
      "no-unreachable": "error",
      "no-unused-vars": "off"
    }
  },
  {
    files: ["scripts/**/*.cjs", "tests/**/*.cjs"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "commonjs",
      globals: { ...globals.node, ...globals.es2021 }
    },
    rules: {
      "no-undef": "error",
      "no-unreachable": "error",
      "no-unused-vars": "off"
    }
  }
];
