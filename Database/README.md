# School database setup

The distributable baseline is `Database/FInal.sql` (case sensitive). It contains only table definitions, ordered by foreign-key dependency. Keep populated exports and backups private and outside the repository. Never use a full dump to update this file.

## Initialize a new database

Use the backend Python environment with mysql-connector-python installed. On the intended local MySQL server, independently verify the socket identity and select an **unused** database name. The operator needs permission to create that database, its tables and foreign keys. From the repository root run:

    admin/backend/venv/bin/python Database/initialize.py --socket /absolute/path/to/mysql.sock --user setup_operator --ask-password --database school_new

The command creates the database exclusively, then installs the InnoDB tables in foreign-key order using their definitions in the consolidated file. It preserves declared column types, defaults, auto-increment column definitions, indexes, collation and constraints. No dump rows or accounts are imported. The application initializes protected fee-head configuration after creating the tables. Existing names are refused, including already-created empty databases. No API process calls the initializer. The current format supports MySQL SHOW CREATE TABLE definitions; review the loader before introducing views, routines, triggers, standalone ALTER statements or a different dump format.

MySQL commits DDL individually. If creation stops midway, retain the incomplete database for diagnosis, correct the source issue, and initialize under a new unused name. Point the backend at the new database only after checking its catalog. Configure the application's DB_NAME, host, port, restricted runtime user and TLS separately. Startup leaves accounts unchanged. For a new installation, run `admin/backend/venv/bin/python admin/backend/setup_first_admin.py` from the repository root in an interactive terminal. Confirm the displayed database host, port and schema, and enter the new password at the hidden prompts. Setup refuses when an administrator already exists, including a disabled administrator. Subsequent account creation uses the existing administrator-authorized API. Keep the setup account separate from the runtime user.

## Upgrade an existing database

1. Identify the exact server, engine version, schema and deployed application version. Record its tables and SHOW CREATE TABLE output. Compare with a newly initialized disposable database. Check that differences are required by the target release. Legacy data conversion is a separate decision.
2. Back up schema and records privately and rehearse restoration on a separate instance. Check row counts, duplicate keys, nulls and orphans relevant to each proposed change.
3. Prepare the exact ordered, incremental SQL delta for owner review, with preconditions, expected locks, compatibility with current code, validation queries, rollback steps and a maintenance window. Keep the consolidated file as the fresh-install baseline. Do not apply it to the existing schema.
4. Rehearse the approved delta on an isolated restored copy. Compare row counts and financial/history totals, check keys, exercise affected API routes and verify data survives. Stop on discrepancies. A DDL transaction cannot be relied upon to undo MySQL ALTER statements.
5. The owner applies the reviewed delta manually. Record its date, baseline revision/checksum, statements and verification results in the deployment record. If verification fails, stop writers and follow the rehearsed recovery procedure, preserving new writes since backup. No existing-database change is prescribed by this correction cycle.

## Fee ledger upgrade and operation

Back up the database and verify a restore. Stop fee writes and record a cutoff, cash totals, receipt count and existing student schedules. On a restored copy, compare the three new table definitions in FInal.sql with the target catalog. The exact incremental DDL and head-mapping queries are in the A01 implementation report. MySQL commits each CREATE TABLE separately. Never import the entire dump onto this database. Preserve partially installed tables for diagnosis. Before resuming the old application after any new financial writes, reconcile those writes first.

Startup and fresh initialization seed the two protected heads in year-specific school_settings JSON. Existing monthly heads need explicit identity mapping before startup. Review ambiguous heads individually. System defaults never supply class amounts. Set the monthly amount in Fee Structure. The existing fine deadline stays separate from settlement on the first of the month.

Run the following from admin/backend with the configured database and private output location. The inventory is read-only and contains financial information:

    python fee_cutover.py > /private/operator/location/receipt-inventory.json

Review original receipts, class history, fee terms and old schedules. Supply a private JSON array with student_id, payment_id, academic_year, head_id, class_key, receipt_amount (decimal string), evidence (review reference), verified_advance (decimal string), and opening_allocations (period, amount, effective_date). Record only evidenced effective dates. Future coverage remains credit. Unknown class, head, amount, year, entitlement or date stays unclassified. Do not invent historical processing times. Opening rows record their actual import timestamp. Reconcile each receipt and student before applying. Apply only after separate owner approval:

    python fee_cutover.py --apply-reviewed reviewed.json --database TARGET --cutoff YYYY-MM-DD

Restart triggers reconciliation. Manual catch-up uses admin POST /fees/reconcile. For an approved Render Cron Job choose the backend repository and deployed revision, root admin/backend, same Python environment and dependency build as the web service, start command python reconcile_fees.py, schedule 35 18 * * * (00:05 Asia/Kolkata daily). Configure DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME and the same verified TLS CA as the web service. Grant transactional DML access; no DDL privilege is needed. Verify a manual run on staging before enabling production. No Render resources were provisioned.

## Check the staged distribution

Enable the versioned pre-commit hook on each checkout with `git config --local core.hooksPath .githooks` (integrate it with any existing hook manager first). Run `python3 Database/check_distribution.py` directly after staging changes. CI repeats this index check for pushes and pull requests. It rejects environment files, backups, additional SQL dumps, populated example settings, and non-schema statements in the baseline. Keep historical dumps out of artifacts and release archives as well.
