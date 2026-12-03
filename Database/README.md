# School database setup

The current baseline is the local `Database/FInal.sql` (case sensitive). It is a MySQL dump with table definitions, data, session directives and destructive restore statements. Keep it private. Piping the raw file into a server can select a different schema and replace existing tables.

## Initialize a new database

Use the backend Python environment with mysql-connector-python installed. On the intended local MySQL server, independently verify the socket identity and select an **unused** database name. The operator needs permission to create that database, its tables and foreign keys. From the repository root run:

    admin/backend/venv/bin/python Database/initialize.py --socket /absolute/path/to/mysql.sock --user setup_operator --ask-password --database school_new

The command creates the database exclusively, then installs the InnoDB tables in foreign-key order using their definitions in the consolidated file. It preserves declared column types, defaults, generated sequences, indexes, collation and constraints. No dump rows or accounts are imported. Existing names are refused, including already-created empty databases. No API process calls the initializer. The current format supports mysqldump base tables; review the loader before introducing views, routines, triggers, standalone ALTER statements or a different dump format.

MySQL commits DDL individually. If creation stops midway, retain the incomplete database for diagnosis, correct the source issue, and initialize under a new unused name. Point the backend at the new database only after checking its catalog. Configure the application's DB_NAME, host, port, restricted runtime user and TLS separately. The normal backend lifespan provisions its configured bootstrap administrator. Keep the setup account separate from the runtime user.

## Upgrade an existing database

1. Identify the exact server, engine version, schema and deployed application version. Record its tables and SHOW CREATE TABLE output. Compare with a newly initialized disposable database. Check that differences are required by the target release. Legacy data conversion is a separate decision.
2. Back up schema and records privately and rehearse restoration on a separate instance. Check row counts, duplicate keys, nulls and orphans relevant to each proposed change.
3. Prepare the exact ordered, incremental SQL delta for owner review, with preconditions, expected locks, compatibility with current code, validation queries, rollback steps and a maintenance window. Keep the consolidated file as the fresh-install baseline. Do not apply it to the existing schema.
4. Rehearse the approved delta on an isolated restored copy. Compare row counts and financial/history totals, check keys, exercise affected API routes and verify data survives. Stop on discrepancies. A DDL transaction cannot be relied upon to undo MySQL ALTER statements.
5. The owner applies the reviewed delta manually. Record its date, baseline revision/checksum, statements and verification results in the deployment record. If verification fails, stop writers and follow the rehearsed recovery procedure, preserving new writes since backup. No existing-database change is prescribed by this correction cycle.
