# Database Audit Report — ABC Public School Admin App

**Audit date:** 2026-12-02  
**Scope:** FastAPI backend, Pydantic request models, SQL files and migrations, database configuration, checked-in dump, router SQL and operational references.  
**Safety:** Read-only audit. No database DDL or DML was run. No application startup was run. A local `mysql` client was checked with a connection-only probe; no local server is listening. The live TiDB database could not be inspected.  
**Workspace note:** Numerous files had pre-existing uncommitted changes before this report was written. They were not modified.

## 1. Summary

**Overall health: 3/10 (provisional).** The source shows some sound foundations (parameterized values, verified remote TLS, resource cleanup, password hashing and transactional contexts). The schema and deployment story are not reliable enough to verify production health: code selects `shivaji_school`, the checked-in latest MySQL dump is `school_management`, and configured DB name is not available here; runtime DDL, incomplete migrations, missing foreign keys and sensitive dump data create material risks. This score is based on repository evidence only; the actual live database may differ.

## 2. Issues

| ID | Severity | Location | Problem | Recommended fix (not applied) |
|---|---|---|---|---|
| DB-01 | Critical | `admin/backend/database.py:144-152`; nearly all `admin/backend/routers/*.py` calls using `db_cursor(database="shivaji_school")`; `.env` | `get_connection_by_name` rejects any name except `DB_NAME`. Most routers pass literal `shivaji_school`. The tracked snapshot `FInal.sql:3-4` is `school_management`. If production `DB_NAME` is `school_management`, affected API calls raise `ValueError` before SQL; if it is `shivaji_school`, the dump is not representative. The local `.env` is present but ignored and its values were not disclosed. | Standardize all code and deployed configuration on one database name, remove name arguments or validate them at startup. Verify Render `DB_NAME` and TiDB database name against every deployment before rollout. |
| DB-02 | Critical | `admin/backend/routers/fees.py:435-476`; `database.py:156-177` | Fee requests can execute `ALTER TABLE` and `CREATE TABLE` at runtime. The fee-period column is conditionally added, and the waiver table is created on first use. This makes normal API access require schema privileges and makes behavior dependent on process-local flags and race timing across workers. | Move DDL into versioned, reviewed migrations. Use a least-privileged runtime account without DDL grants. |
| DB-03 | Critical | `admin/backend/routers/students.py:20-21,473-505`; `admin/backend/routers/teachers.py:17-18,474-508` | Trial-only constants enable student deletion despite fee history and teacher deletion despite salary history. The student endpoint explicitly deletes finance/history rows and attendance/results/transport rows. Teacher deletion removes payroll and attendance records. | Disable hard-delete paths in production. Prefer soft deletion/archive and immutable financial history; define an approved retention policy. |
| DB-04 | High | `FInal.sql:33-54,89-110` | The ignored SQL dump contains real-looking user password hashes and current session token hashes with future expiry (snapshot time 2026-12-02). Although tokens are hashed, publishing a live dump or restoring session rows can expose active authentication material; password hashes support offline guessing. | Restrict/remove the dump from distribution, rotate/revoke sessions represented in any shared copy, and scrub personal/authentication data from future exports. Review repository history and sharing locations. |
| DB-05 | High | `Database/fee_v2_tables.sql:3-107`; `Database/salary_v2_tables.sql:3-108`; `admin/backend/routers/fees.py`, `routers/salary.py` | Versioned v2 fee/salary SQL creates normalized tables (`fee_heads`, `student_fee_invoices`, `salary_heads`, etc.), but runtime routes primarily use `school_settings`, `fee_structure`, `fee_payments`, and `salary_*` structures, not the fee v2 schema. SQL targets `school_management`; backend refers to `shivaji_school`. No authoritative deployment manifest pins which schema is in use. | Select one fee/payroll design, document the canonical schema and migrate route access in a versioned rollout. Retire conflicting setup scripts only after inventorying actual deployments. |
| DB-06 | High | `Database/tidb_calendar_update.sql:18-44`; `Database/drop_notices_table.sql:10`; `Database/merge_notices_into_calendar_events.sql:13-27` | Production-targeted SQL files contain destructive DDL/DML and are not safely rerunnable as written. The calendar file says to drop `notices`; the merge file alters columns and updates rows. The auditor did not run them. The calendar migration comments say to skip/choose sections manually, but no migration ledger guards order. | Use a migration tool/ledger and tested, explicit preconditions. Separate schema-changing SQL from bootstrap files; take and verify backups before an approved production migration. |
| DB-07 | High | `Database/migrations/001_migrate_subjects_legacy_data.py:236-249`; `database.py:144-152` | Migration CLI defaults to `shivaji_school`, but database config enforces configured DB name. Passing a different name is rejected. This conflicts with SQL scripts targeting `school_management` and comments in migration guidance. | Make target schema explicit and consistent; fail closed unless it matches a configured migration target. Test against a disposable schema. |
| DB-08 | High | `admin/backend/routers/fees.py:982-1124` | Fee payment balance is read, computed, and inserted without locking the installment or using a unique/idempotency constraint. The four-second duplicate check and idempotency token stored in free-text `remarks` are race-prone; parallel payments can both observe the same balance and over-collect. | Add an indexed, unique idempotency key and an installment-level serialization strategy (transactional row lock or equivalent supported by TiDB); calculate/check balance under that lock. |
| DB-09 | High | `FInal.sql:465-525`; `Database/migrate_to_school_management.sql:179-227`; `admin/backend/routers/fees.py:182-243` | `fee_payments.student_id` and `fee_structure` business key `(class_name, fee_type, academic_year)` have no FK/unique constraints in the snapshot/legacy DDL. Duplicate fee rows are possible; payments can outlive/mismatch students and the structure. Fee `amount_paid` is `DECIMAL`, which is good, but Pydantic accepts float and fee totals convert to binary float in several calculations (`fees.py:214,303-335,1003-1088`). | Add verified constraints after data cleanup; preserve payment snapshots/history deliberately. Use Decimal throughout monetary calculation and input validation. |
| DB-10 | High | `FInal.sql:120-131,527-542,995-1017,1156-1180`; `Database/migrate_to_school_management.sql:150-227` | Missing FKs include `attendance.student_id`, `teacher_attendance.teacher_id`, `results.student_id`, legacy exam results to students, and transport student enrollment to students. Several existing foreign keys are present, but their deletion/update rules vary and there is no consistent policy. | Inventory references and orphans first. Add foreign keys with explicit `ON DELETE`/`ON UPDATE` behavior only after product retention rules are decided; consider `RESTRICT` for records/history. |
| DB-11 | High | `FInal.sql:665-695,625-645`; `Database/salary_v2_tables.sql:22-63` | `salary_staff_components.staff_key` and `salary_payments.staff_key` are polymorphic strings (`teacher_N`/`driver_N`) without staff FKs. The period has a unique constraint, but month/year range and nonnegative gross/deductions/net invariants are not enforced. | Normalize staff identity to a staff entity or use explicit subtype references. Add validated checks where supported and application-level safeguards for unsupported TiDB versions. |
| DB-12 | High | `admin/backend/routers/non_teaching_staff.py:348-405,429-510` | Multi-step staff create/update operations use `db_cursor(..., autocommit=True)`, so each statement may commit independently. A failure after inserting teacher details can leave partial teacher/address/personal/settings rows. | Use `autocommit=False`, validate first, and commit all related writes once; rollback on any failure. |
| DB-13 | High | `admin/backend/routers/auth.py:70,169-176` | Login attempt rate limiting is process-local memory. It resets on restart and does not coordinate across Render instances, so it does not provide a dependable deployment-wide limit. | Move rate-limit state to a shared store or enforce at a trusted gateway, with account/IP controls. |
| DB-14 | High | `FInal.sql:436-463,527-542,665-695,1124-1186`; `Database/fee_v2_tables.sql:35-96` | Several relationships to students/staff are intentionally or accidentally unenforced. v2 fee invoice/transaction/credit tables also omit student/transaction/invoice FKs in parts of the SQL. This allows orphan records and breaks referential deletion guarantees. | Add parent constraints for stable entity identifiers; for audit/financial history prefer `RESTRICT`/archive rather than cascading deletes. |
| DB-15 | Medium | `FInal.sql:841-875`; `Database/migrate_to_school_management.sql:45-60`; `Database/migrations/001_refactor_subjects_two_table_up.sql:31-38` | Snapshot `student_personal_details.class` and `section` are strings while the legacy creation file uses ENUMs; current class entities use `classes`/`class_sections`, but student placement remains denormalized text without FKs. `student_personal_details_backup` is an extra legacy table. | Plan a data-validated migration to class/section IDs; decide whether backup table is retained, archived, or removed under a separate approved change. |
| DB-16 | Medium | `admin/backend/routers/attendance.py:47-55,118-124`; `routers/teachers.py:142-157`; `routers/non_teaching_staff.py:118-181`; `routers/fees.py:199-214,260-317` | Multiple list endpoints fetch all matching rows without pagination. Attendance has `SELECT *`; several staff/fee queries load whole populations and Python aggregates. This increases memory and latency as data grows. | Add bounded pagination and explicit projections; use aggregate SQL where safe and inspect with `EXPLAIN` on the live TiDB schema. |
| DB-17 | Medium | `admin/backend/routers/fees.py:1051-1053,541-565`; `routers/dashboard.py:43-90`; `routers/exams.py:177,446` | Idempotency searches `remarks LIKE '%...%'` cannot use a normal index and may scan the entire payment table. Dashboard uses multiple independent connections/round trips; exam routes use `SELECT *`. | Put idempotency in its own indexed column/table; consolidate related dashboard reads where practical; select only required columns. |
| DB-18 | Medium | `admin/backend/database.py:92-134` | Pool is fixed at 10 per process (therefore scales as 10 × worker count), sets `pool_reset_session=True`, but has no configured recycle/pre-ping option; each borrowed connection calls `ping(reconnect=True)`. There is no observed TiDB/Render connection limit or idle-time evidence. | Confirm TiDB limits and Render worker count; size pool accordingly and test idle reconnect behavior. Add a supported recycle/health-check policy if the connector/TiDB behavior requires it. |
| DB-19 | Medium | `Database/migrate_to_school_management.sql:23-27,514-553`; `Database/tidb_calendar_update.sql:23-33`; `FInal.sql` | MySQL SQL uses `utf8mb4_0900_ai_ci` and MySQL-specific ENUM/DDL constructs. TiDB compatibility and exact collation behavior are not verified; no separate production schema dump exists. | Compare `SHOW CREATE TABLE`, collations, constraints and indexes from TiDB to the snapshot using read-only queries; test all migrations on matching TiDB version. |
| DB-20 | Medium | `Database/migrations/001_refactor_subjects_two_table_up.sql:42-83`; `002_refactor_exams_three_table_up.sql:6-56`; `003_refactor_results_table_up.sql:6-23` | Migration scripts have no migration ledger or runner. Up/down scripts include table renames and destructive rollback; rerun safety is partial (`IF NOT EXISTS` does not protect `RENAME`/`ALTER`). | Adopt Alembic or a migration ledger/runner with checksums, ordering, and tested rollback/forward recovery. |
| DB-21 | Medium | `FInal.sql:3-4,151-166,938-964`; SQL setup files | The dump includes both current and legacy tables (`exams_legacy`, `exam_results_legacy`, `subjects_legacy`, student backup) and duplicate calendar fields (`category` plus `event_type`). This leaves unclear which columns/tables are authoritative and creates schema drift risk. | Document compatibility/read paths and sunset plan; keep legacy tables only with owner, retention and migration status. |
| DB-22 | Medium | `admin/backend/routers/fees.py:1003-1088`; `FInal.sql:465-496` | Partial fee payments are accumulated per student/type/period, but there is no database constraint preventing total active payments above due. The API also permits `Partial` amount without an explicit upper bound and uses float balance math. | Enforce maximum due under a serialized transaction and add reconciliation queries/alerts. Define advance credit policy explicitly; current v2 credits model is not used by this route. |
| DB-23 | Low | `admin/backend/models/fee.py:10-74`; `admin/backend/models/salary.py:10-72`; associated tables | Pydantic models are request validation models, not SQLAlchemy ORM models; there is no SQLAlchemy metadata/automatic schema reconciliation. Money request fields use `float`; dates are strings in some payloads and are only regex-checked. | Use `Decimal` for money and typed `date` fields with semantic date validation; document schema ownership in SQL migrations. |
| DB-24 | Low | `admin/backend/database.py:98-114`; `admin/backend/requirements.txt` | Remote TLS is configured with CA, certificate and identity verification (good). Runtime dependency pin `certifi` appears concatenated to `uvicorn==0.54.0` as `certifi` with no version in `requirements.txt`, suggesting malformed/unpinned dependency entry. | Put `certifi` on its own pinned line and verify clean deployment dependency installation. |
| DB-25 | Low | `FInal.sql:3,34,90,120,...`; `Database/migrate_to_school_management.sql:34-327` | Snapshot DDL has explicit UTF-8 collation, but initial and later setup scripts differ in charset/collation declarations and field definitions. This can cause comparison/uniqueness behavior differences for names and identifiers. | Standardize charset/collation per database/table and compare actual production metadata before applying any change. |
| DB-26 | Medium | `admin/backend/routers/non_teaching_staff.py:348-405` | Creating non-teaching staff as a row in `teacher_details` and `teacher_personal_details` couples two domains; payroll identity is separately encoded in string keys and classification is kept in JSON `school_settings`. This risks inconsistent person type and makes teacher deletion/queries affect staff. | Introduce a canonical staff/person entity and explicit subtype/type tables in a planned migration. |
| DB-27 | Medium | `admin/backend/routers/fees.py:541-565`; `admin/backend/routers/salary.py` audit helper; `FInal.sql:727-750` | Fee audit records are stored as a JSON array in one `school_settings` TEXT row, read-modify-written without locking. Concurrent changes can overwrite audit entries; size and queryability are limited. | Store append-only audit rows in a dedicated indexed table and serialize/transactionally append. |
| DB-28 | Low | `admin/backend/routers/students.py:45-47`; `routers/teachers.py:487`; `routers/exams.py:47-48,381-383` | Dynamic SQL values use placeholders correctly, but dynamic identifiers/table names are interpolated. Current table names come from fixed constants/controlled lists and exam `IN` placeholders are generated from integer lists, so no direct user-controlled injection was found. Keep these allowlisted and never interpolate request strings as identifiers. | Preserve current allowlist pattern and add a small static helper if table choices grow. |

## 3. Schema inventory

### 3.1 Checked-in schema snapshot

`FInal.sql` identifies itself at lines 3–9 as a MySQL 9.6 dump of database `school_management`, generated on 2026-12-02. It contains 35 tables. This is a **file snapshot only**, not verified live schema. All columns below use the types declared in that dump; PK, FK and index details are stated in the table-level notes. `AUTO_INCREMENT` is omitted below where it is implied by the PK description.

| Table | Columns and types | Keys / constraints in snapshot |
|---|---|---|
| `app_sessions` | `session_id INT`, `user_id INT`, `token_hash CHAR(64)`, `expires_at DATETIME`, `created_at TIMESTAMP`, `last_seen_at TIMESTAMP` | PK session_id; UNIQUE token_hash; INDEX expires_at and user_id; FK user_id → app_users.user_id ON DELETE CASCADE |
| `app_settings` | `setting_key VARCHAR(100)`, `setting_value JSON`, `updated_at TIMESTAMP` | PK setting_key |
| `app_users` | `user_id INT`, `username VARCHAR(255)`, `password_hash VARCHAR(255)`, `role ENUM(admin,teacher,staff)`, `display_name VARCHAR(100)`, `is_active TINYINT(1)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK user_id; UNIQUE username |
| `attendance` | `attendance_id INT`, `student_id INT`, `student_name VARCHAR(60)`, `class_name VARCHAR(20)`, `section VARCHAR(5)`, `date DATE`, `status ENUM(Present,Absent,Late)`, `created_at TIMESTAMP` | PK attendance_id; UNIQUE(student_id,date); no FK to student |
| `calendar_events` | `event_id INT`, `title VARCHAR(200)`, `description TEXT`, `start_date DATE`, `end_date DATE`, `category ENUM(general,academic,event,holiday,meeting,urgent)`, `is_urgent TINYINT(1)`, `is_pinned TINYINT(1)`, `published_at TIMESTAMP`, `show_on_calendar TINYINT(1)`, `audience ENUM(all,students,teachers,staff,parents)`, `event_type ENUM(Holiday,Exam,Event,Meeting,Other)`, `created_at TIMESTAMP` | PK event_id |
| `class_sections` | `id INT`, `class_id INT`, `section VARCHAR(10)` | PK id; UNIQUE(class_id,section); FK class_id → classes.id ON DELETE CASCADE |
| `class_subjects` | `id INT`, `class_id INT`, `subject_id INT`, `teacher_id INT NULL`, `periods_per_week INT NULL`, `notes VARCHAR(255)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK id; UNIQUE(class_id,subject_id); indexes subject_id, teacher_id; FKs class → classes RESTRICT, subject → subjects RESTRICT, teacher → teacher_details SET NULL |
| `classes` | `id INT`, `name VARCHAR(20)`, `display_name VARCHAR(40)`, `sort_order INT`, `created_at TIMESTAMP` | PK id; UNIQUE name |
| `exam_class_subjects` | `id INT`, `exam_id INT`, `class_subject_id INT`, `max_marks INT NULL`, `is_active TINYINT(1)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK id; UNIQUE(exam_id,class_subject_id); index class_subject_id; FKs exam → exams CASCADE, class_subject → class_subjects RESTRICT |
| `exam_classes` | `id INT`, `exam_id INT`, `class_id INT`, `created_at TIMESTAMP` | PK id; UNIQUE(exam_id,class_id); index class_id; FKs exam → exams CASCADE, class → classes RESTRICT |
| `exam_results_legacy` | `result_id INT`, `exam_id INT`, `exam_class_subject_id INT NULL`, `student_id INT`, `student_name VARCHAR(60)`, `marks_obtained INT`, `grade VARCHAR(5)`, `created_at TIMESTAMP` | PK result_id; indexes exam_id, exam_class_subject_id; FK exam_class_subject → exam_class_subjects SET NULL and exam_id → exams_legacy CASCADE; no student FK |
| `exams` | `id INT`, `name VARCHAR(120)`, `academic_year VARCHAR(20)`, `term VARCHAR(60)`, `start_date DATE`, `end_date DATE`, `default_max_marks INT`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK id |
| `exams_legacy` | `exam_id INT`, `exam_name VARCHAR(100)`, `class_name VARCHAR(20)`, `subject VARCHAR(100)`, `class_subject_id INT NULL`, `exam_date DATE`, `max_marks INT`, `created_at TIMESTAMP` | PK exam_id; index class_subject_id; FK class_subject_id → class_subjects SET NULL |
| `fee_fine_waivers` | `waiver_id INT`, `student_id INT`, `academic_year VARCHAR(20)`, `fee_type VARCHAR(50)`, `fee_period VARCHAR(20)`, `reason VARCHAR(255)`, `created_at TIMESTAMP` | PK waiver_id; UNIQUE(student_id,academic_year,fee_type,fee_period); no student FK |
| `fee_payments` | `payment_id INT`, `student_id INT`, `student_name VARCHAR(60)`, `class_name VARCHAR(20)`, `fee_type VARCHAR(50)`, `fee_period VARCHAR(20)`, `amount_paid DECIMAL(10,2)`, `payment_date DATE`, `payment_mode ENUM(Cash,Online,Cheque,UPI)`, `status ENUM(Paid,Pending,Partial)`, `remarks VARCHAR(255)`, `created_at TIMESTAMP` | PK payment_id; no student FK or payment lookup indexes in snapshot |
| `fee_structure` | `fee_id INT`, `class_name VARCHAR(20)`, `fee_type VARCHAR(50)`, `amount DECIMAL(10,2)`, `academic_year VARCHAR(20)`, `due_date DATE`, `created_at TIMESTAMP` | PK fee_id; no business-key UNIQUE/index |
| `results` | `id INT`, `exam_id INT`, `student_id INT`, `class_subject_id INT`, `marks_obtained INT`, `max_marks INT`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK id; UNIQUE(exam_id,student_id,class_subject_id); indexes student_id/class_subject_id; FKs exam → exams CASCADE, class_subject → class_subjects RESTRICT; no student FK |
| `salary_audit_logs` | `log_id INT`, `actor VARCHAR(100)`, `action VARCHAR(50)`, `entity_type VARCHAR(50)`, `entity_key VARCHAR(100)`, `details JSON`, `created_at TIMESTAMP` | PK log_id; indexes created_at and (entity_type,entity_key) |
| `salary_heads` | `head_id INT`, `code VARCHAR(40)`, `name VARCHAR(80)`, `component_type ENUM(earning,deduction)`, `description VARCHAR(255)`, `is_active TINYINT(1)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK head_id; UNIQUE code and name |
| `salary_payments` | `payment_id INT`, `staff_key VARCHAR(50)`, `payroll_month TINYINT`, `payroll_year SMALLINT`, `gross_salary DECIMAL(12,2)`, `total_deductions DECIMAL(12,2)`, `net_salary DECIMAL(12,2)`, `payment_date DATE`, `payment_mode VARCHAR(50)`, `reference_no VARCHAR(50)`, `remarks VARCHAR(255)`, `breakdown JSON`, `status ENUM(Paid,Pending)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK payment_id; UNIQUE(staff_key,payroll_month,payroll_year); indexes (payroll_year,payroll_month), status; no staff FK |
| `salary_staff_components` | `component_id INT`, `staff_key VARCHAR(50)`, `head_id INT`, `amount DECIMAL(12,2)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK component_id; UNIQUE(staff_key,head_id); index staff_key; FK head_id → salary_heads CASCADE; no staff FK |
| `salary_staff_payment_profiles` | `staff_key VARCHAR(50)`, `bank_name VARCHAR(100)`, `account_number VARCHAR(30)`, `ifsc_code VARCHAR(20)`, `pan_number VARCHAR(20)`, `upi_id VARCHAR(100)`, `payment_mode VARCHAR(50)`, `updated_at TIMESTAMP` | PK staff_key; no staff FK |
| `school_settings` | `setting_id INT`, `setting_key VARCHAR(50)`, `setting_value TEXT` | PK setting_id; UNIQUE setting_key |
| `student_address` | `address_id INT`, `student_id INT`, `house_no VARCHAR(10)`, `pincode CHAR(6)`, `street VARCHAR(200)`, `city VARCHAR(50)`, `state VARCHAR(50)` | PK address_id; index student_id; FK student_id → student_details CASCADE |
| `student_details` | `student_id INT`, `full_name VARCHAR(60)`, `date_of_birth DATE`, `gender ENUM(Male,Female,Other)`, `category ENUM(General,EWS,OBC,SC,ST,Others)`, `blood_group ENUM(A+,A-,B+,B-,AB+,AB-,O+,O-)` | PK student_id |
| `student_parent_details` | `student_id INT`, `father_name VARCHAR(60)`, `father_aadhar_last_four CHAR(4)`, `father_phone VARCHAR(10)`, `mother_name VARCHAR(60)`, `mother_aadhar_last_four CHAR(4)`, `mother_phone VARCHAR(10)` | PK student_id; UNIQUE father and mother Aadhaar last-four; FK student_id → student_details CASCADE |
| `student_personal_details` | `student_id INT`, `admission_date DATE`, `admission_no VARCHAR(20)`, `aadhar_no_last_four CHAR(4)`, `apaar_no CHAR(12)`, `pen_no VARCHAR(20)`, `bpl ENUM(YES,NO)`, `class VARCHAR(20)`, `section VARCHAR(10)` | PK student_id; UNIQUE admission_no, Aadhaar last-four, apaar_no, pen_no; FK student_id → student_details CASCADE |
| `student_personal_details_backup` | Same columns as `student_personal_details`, but `class`/`section` are ENUMs in the dump | PK student_id; no declared FK/indexes beyond PK |
| `subjects` | `id INT`, `name VARCHAR(100)`, `normalized_name VARCHAR(100)`, `code VARCHAR(20)`, `description VARCHAR(255)`, `is_active TINYINT(1)`, `created_at TIMESTAMP`, `updated_at TIMESTAMP` | PK id; UNIQUE normalized_name/code |
| `subjects_legacy` | `subject_id INT`, `subject_name VARCHAR(100)`, `subject_code VARCHAR(20)`, `class_name VARCHAR(20)`, `description VARCHAR(255)`, `created_at TIMESTAMP` | PK subject_id; no unique/index beyond PK |
| `teacher_address` | `teacher_id INT`, `house_no VARCHAR(10)`, `street VARCHAR(200)`, `city VARCHAR(50)`, `state VARCHAR(50)`, `pincode CHAR(6)` | PK teacher_id; FK → teacher_details CASCADE |
| `teacher_attendance` | `id INT`, `teacher_id INT`, `teacher_name VARCHAR(100)`, `post VARCHAR(100)`, `date DATE`, `status ENUM(Present,Absent)`, `time_in VARCHAR(20)`, `time_out VARCHAR(20)`, `created_at TIMESTAMP` | PK id; UNIQUE(teacher_id,date); no teacher FK |
| `teacher_details` | `teacher_id INT`, `full_name VARCHAR(60)`, `date_of_birth DATE`, `gender ENUM(Male,Female,Other)`, `category ENUM(General,EWS,OBC,SC,ST,Others)`, `blood_group ENUM(A+,A-,B+,B-,AB+,AB-,O+,O-)`, `phone VARCHAR(10)`, `email VARCHAR(100)` | PK teacher_id; UNIQUE phone/email |
| `teacher_personal_details` | `teacher_id INT`, `date_of_joining DATE`, `joining_no VARCHAR(20)`, `aadhar_no CHAR(12)`, `qualification VARCHAR(30)`, `post VARCHAR(50)`, `cl INT` | PK teacher_id; UNIQUE Aadhaar/joining_no; FK → teacher_details CASCADE |
| `timetable` | `timetable_id INT`, `class_name VARCHAR(20)`, `section VARCHAR(5)`, `day_of_week ENUM(Monday..Saturday)`, `period_number INT`, `subject VARCHAR(100)`, `teacher_name VARCHAR(60)`, `start_time TIME`, `end_time TIME`, `created_at TIMESTAMP` | PK timetable_id; UNIQUE(class_name,section,day_of_week,period_number); no class/teacher/subject FKs |
| `transport_drivers` | `driver_id INT`, `full_name VARCHAR(100)`, `phone VARCHAR(20)`, `license_number VARCHAR(50)`, `vehicle_id INT`, `status ENUM(Active,On Route,On Leave)`, `created_at TIMESTAMP` | PK driver_id; UNIQUE license; index vehicle_id; FK vehicle_id → transport_vehicles SET NULL |
| `transport_students` | `enrollment_id INT`, `student_id INT`, `route_name VARCHAR(100)`, `pickup_drop_stop VARCHAR(150)`, `vehicle_id INT`, `emergency_contact VARCHAR(20)`, `created_at TIMESTAMP` | PK enrollment_id; UNIQUE student_id; index vehicle_id; FK vehicle_id → transport_vehicles SET NULL; no student FK |
| `transport_vehicles` | `vehicle_id INT`, `vehicle_number VARCHAR(30)`, `vehicle_type ENUM(Bus,Mini Bus,Van)`, `model_name VARCHAR(100)`, `capacity INT`, `route_name VARCHAR(100)`, `fitness_expiry DATE`, `status ENUM(Active,Maintenance,Inactive)`, `created_at TIMESTAMP` | PK vehicle_id; UNIQUE vehicle_number |

### 3.2 Other schema definitions found

- `Database/migrate_to_school_management.sql` creates the legacy 22-table layout in `shivaji_school` (student/teacher details, legacy subjects/exams/results, attendance, fees, notices, timetable, calendar, transport and settings). Its FKs are added late at lines 514–553 and omit student/teacher FKs for attendance, results, fee and transport enrollment. Several definitions differ from `FInal.sql`.
- `Database/migrations/001_refactor_subjects_two_table_up.sql` adds `classes`, normalized `subjects`, `class_subjects`, and optional exam link. `002_refactor_exams_three_table_up.sql` adds `exams`, `exam_classes`, `exam_class_subjects`; `003_refactor_results_table_up.sql` adds `results`. They target whichever schema is selected by the SQL session and have no ledger.
- `Database/fee_v2_tables.sql` adds seven unused-by-current-routes v2 tables: `fee_heads`, `fee_structures`, `student_fee_invoices`, `fee_transactions`, `fee_allocations`, `student_fee_credits`, `fee_audit_logs`. Their exact columns, types, keys and FKs are in lines 9–107. Notably, invoice/transaction/student references largely lack FKs; allocation has transaction/invoice CASCADE FKs.
- `Database/salary_v2_tables.sql` defines `salary_heads`, `salary_staff_components`, `salary_staff_payment_profiles`, `salary_payments` (lines 9–63), then seeds salary heads/components. `FInal.sql` adds `breakdown JSON` to salary_payments and has an additional salary_audit_logs table; this is schema drift.
- `Database/add_rbac_accounts.sql` defines `app_users` and `app_sessions`; the latter cascades to app_users. `FInal.sql` also contains a separate `app_settings` JSON table not used by the settings routers.
- `Database/student_details.sql`, `teacher_details.sql`, `school_admin.sql`, `tidb_calendar_update.sql`, and `merge_notices_into_calendar_events.sql` each define overlapping historical shapes. Their exact DDL and migration steps are in those files; treat them as sources/provenance, not proof of live schema.

### 3.3 Text ER diagram (relationships declared in `FInal.sql`)

```text
student_details (student_id PK)
  ├── student_personal_details (student_id PK/FK, 1:1, CASCADE)
  ├── student_parent_details (student_id PK/FK, 1:1, CASCADE)
  └── student_address (student_id FK, 1:many by schema; CASCADE)

teacher_details (teacher_id PK)
  ├── teacher_personal_details (teacher_id PK/FK, 1:1, CASCADE)
  ├── teacher_address (teacher_id PK/FK, 1:1, CASCADE)
  └── class_subjects.teacher_id (nullable FK, SET NULL)

classes (id PK)
  ├── class_sections (class_id FK, CASCADE)
  ├── class_subjects (class_id FK, RESTRICT)
  └── exam_classes (class_id FK, RESTRICT)

subjects (id PK) ── class_subjects.subject_id (FK, RESTRICT)
class_subjects (id PK)
  ├── exam_class_subjects.class_subject_id (FK, RESTRICT)
  └── results.class_subject_id (FK, RESTRICT)
exams (id PK)
  ├── exam_classes.exam_id (FK, CASCADE)
  ├── exam_class_subjects.exam_id (FK, CASCADE)
  └── results.exam_id (FK, CASCADE)

app_users (user_id PK) ── app_sessions.user_id (FK, CASCADE)
salary_heads (head_id PK) ── salary_staff_components.head_id (FK, CASCADE)
transport_vehicles (vehicle_id PK)
  ├── transport_drivers.vehicle_id (FK, SET NULL)
  └── transport_students.vehicle_id (FK, SET NULL)

No declared FK in snapshot for:
attendance.student_id; teacher_attendance.teacher_id; results.student_id;
exam_results_legacy.student_id; transport_students.student_id;
fee_payments.student_id; fee_fine_waivers.student_id;
salary_payments/salary_staff_components/payment_profiles.staff_key.
Timetable uses class/section/subject/teacher display text without FKs.
```

## 4. Query, transaction and performance review

- SQL value parameters are generally passed as `%s` parameters. I found no clear user-controlled SQL injection in the reviewed router queries. Dynamic identifiers in `students.py:484` and `teachers.py:487` are fixed module constants; `IN (...)` placeholders are generated from integer IDs.
- `db_cursor` closes cursor and connection in `finally` and rolls back on exceptions (`database.py:156-200`). Many critical create/update routes explicitly choose `autocommit=False` and commit once. The non-teaching staff mutations are a concrete exception (DB-12).
- Fee payment concurrency is not safe under parallel calls (DB-08/22). Salary unique period constraint offers duplicate-period protection, but its staff key lacks referential integrity.
- No SQLAlchemy models exist; `admin/backend/models/` are Pydantic validation models. Schema compatibility therefore depends on manually maintained SQL and runtime queries.
- `SELECT *` appears in attendance list and individual exam reads. List endpoints identified above lack pagination. Potential N+1 patterns include per-record follow-up queries in routes; exact load impact is UNVERIFIED without query tracing and representative data.
- No safe `EXPLAIN` was run because no DB connection was available. Run `EXPLAIN`/`EXPLAIN ANALYZE` only after connecting to the intended database, and prefer plain `EXPLAIN` first on production.
- Auth handles DB outages explicitly as HTTP 503 (`routers/auth.py:106-120,148-158`). Many other routers log the DB exception and return generic HTTP 500 (e.g. students, fees, calendar); API availability behavior is inconsistent.
- Verify endpoints perform multiple database operations: login reads user and creates session; verify hashes token and performs a join. `main.py` lifespan calls `provision_configured_admin` before serving requests, adding a DB dependency/startup operation. Runtime performance was not measured.

## 5. Security/configuration

- `database.py` loads credentials from env / backend `.env`, with no code defaults (lines 21–51); `.env` is ignored by `.gitignore`. No credential values are included in this report. The local `.env` has actual-looking non-placeholder required DB/admin settings; docs credentials are placeholders. Whether the local `.env` has ever entered Git history is **UNVERIFIED** (it is currently ignored/untracked).
- Remote TLS is required when host is non-local and uses CA, certificate and identity checks (`database.py:53-86,108-113`). Render guard rejects a localhost DB. **UNVERIFIED:** production Render env/CA and TiDB TLS negotiation.
- `auth.py` uses salted scrypt (`routers/auth.py:90-100`) and SHA-256 for opaque session-token storage. Password hashes in the dump are not plaintext; session token hashes still should not be distributed.
- The API stores full teacher/non-teaching Aadhaar, address, bank account, IFSC, PAN, UPI and student/parent information (`teacher_personal_details`, `salary_staff_payment_profiles`, student detail tables). These are sensitive; authorization and log redaction need a production review. The report did not inspect external Render/TiDB IAM permissions.
- DB account grants, root usage, backups, restore drills, audit retention, and secret-manager setup are UNVERIFIED.

## 6. Good findings

- Remote database TLS verifies CA, certificate and host identity; local plaintext is explicitly limited and Render guard rejects it.
- DB credentials have no source-code fallback and are environment-based; local `.env` is ignored by Git.
- Passwords use salted scrypt, session tokens are hashed, and login/session DB outages return 503.
- Monetary columns in the checked schema are DECIMAL, not FLOAT. Salary arithmetic uses Python `Decimal` internally (`services/salary_calc.py`).
- IDs are primary keys across the 35-table snapshot. Unique constraints exist for usernames, teacher phone/email, student admission identifiers, attendance per student/date, timetable slot, assignment pairs, results and salary periods.
- Parameterized SQL is consistently used for data values; no confirmed exploitable SQL injection was found in reviewed routes.
- `db_cursor` ensures rollback on exception and closes cursor/connection reliably.
- Several high-risk relationships have deliberate delete semantics (student profile children CASCADE, timetable-independent class constraints RESTRICT, vehicle references SET NULL, auth sessions CASCADE).

## 7. Prioritized fix plan (proposals only; no fixes applied)

1. **Confirm target schema and stop runtime DDL.** Verify Render `DB_NAME`/TiDB database; inspect `SHOW CREATE TABLE` read-only. Choose one DB name. Prepare a versioned migration for the fee-period and waiver structures; remove request-time DDL only after successful migration. Grant runtime DB user only required DML.
2. **Protect retained data.** Change trial deletion policy in a reviewed code release; prefer deactivate/archive. Do not execute cleanup SQL before examining dependencies and retention requirements.
3. **Protect payment integrity.** Use `Decimal`; introduce unique idempotency storage; serialize installment updates; reconcile active payment totals and enforce due caps.
4. **Enforce referential integrity.** First run read-only orphan/duplicate/NULL checks (queries below); decide retention semantics; then propose `ALTER TABLE ... ADD CONSTRAINT` only after owner approval and validation. No such SQL has been executed.
5. **Unify migrations and schemas.** Pick the v1/v2 fee and payroll schemas, adopt migration tracking, reconcile MySQL/TiDB differences and backup/restore procedure.
6. **Bound query cost.** Add pagination/projections and use `EXPLAIN` on verified production tables; size pool against Render replicas and TiDB limits.
7. **Review secrets and sensitive exports.** Revoke any session tokens represented in any distributed dump, review Git history and restrict personal-data exports; confirm least-privilege DB user, Render secret handling and backups.

### Safe verification SQL (read-only; run only after connecting to the confirmed target)

```sql
SELECT DATABASE(), VERSION();
SHOW TABLES;
SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY, EXTRA
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, ORDINAL_POSITION;
SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = DATABASE()
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;
SELECT TABLE_NAME, CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME,
       REFERENCED_COLUMN_NAME, DELETE_RULE, UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE k
LEFT JOIN information_schema.REFERENTIAL_CONSTRAINTS r
  ON r.CONSTRAINT_SCHEMA=k.CONSTRAINT_SCHEMA AND r.CONSTRAINT_NAME=k.CONSTRAINT_NAME
WHERE k.TABLE_SCHEMA=DATABASE() AND k.REFERENCED_TABLE_NAME IS NOT NULL;

-- Example orphan checks; repeat for each reviewed relationship.
SELECT COUNT(*) AS orphan_attendance
FROM attendance a LEFT JOIN student_details s ON s.student_id=a.student_id
WHERE s.student_id IS NULL;
SELECT COUNT(*) AS orphan_transport_students
FROM transport_students t LEFT JOIN student_details s ON s.student_id=t.student_id
WHERE s.student_id IS NULL;
SELECT student_id, date, COUNT(*) AS n FROM attendance
GROUP BY student_id, date HAVING COUNT(*) > 1;
SELECT student_id, fee_type, fee_period, SUM(amount_paid) AS active_paid
FROM fee_payments WHERE status IN ('Paid','Partial')
GROUP BY student_id, fee_type, fee_period;
```

The verification SQL above is read-only. Do not run DDL changes until separately approved and preceded by backups and data-quality checks.

## 8. UNVERIFIED items and how to check

1. **Live local MySQL:** No server was listening on the local socket. Start/connect to the intended local instance, then run the read-only schema and data-quality queries above. Do not use this report as a live-schema claim.
2. **Production TiDB schema/data and TiDB-vs-MySQL drift:** Not accessed. From a read-only TiDB account on the Render-linked cluster, capture `SELECT DATABASE(), VERSION()`, `SHOW CREATE TABLE` for each application table, and the `information_schema` queries above; compare to `FInal.sql` and the chosen migration set.
3. **Runtime `DB_NAME` and Render environment:** Secret values were deliberately not read into output. Verify in Render dashboard or secure shell without sharing values. Confirm all routers point to the same schema and the migration target is that schema.
4. **Orphans, duplicate business keys, NULL/empty values, negative values, paid-over-due totals and future dates:** No live row queries ran. Use read-only grouped checks for each table. Example: `SELECT COUNT(*) FROM student_details WHERE TRIM(full_name)=''`; `SELECT fee_id,class_name,fee_type,academic_year,COUNT(*) FROM fee_structure GROUP BY class_name,fee_type,academic_year HAVING COUNT(*)>1`; derive fee balances using the same frequency/fine/waiver logic before declaring discrepancies.
5. **Production query plans and N+1 behavior:** No DB connection/query logs. Run `EXPLAIN` for frequent filters/joins, enable safe query tracing in staging, and profile login/verify/dashboard and class fee views with representative volume.
6. **TiDB connection/pool limits, Render process count and idle drops:** Check TiDB connection limits/metrics and Render worker/instance count; test connection recovery after idle period in staging.
7. **Database grants / root use:** Query `SHOW GRANTS FOR CURRENT_USER()` on each environment and compare against required DML; confirm migration account is separate from runtime account.
8. **Backup/restore:** Repository has a local SQL dump and backup SQL comments but no verified automated schedule or restore drill. Confirm provider snapshots, retention, encryption, RPO/RTO, and execute a restore drill to an isolated environment.
9. **Secret history / dump distribution:** `.env` is currently ignored and no tracked `.env` was found; history/remote sharing was not inspected. Run an authorized secret scanner/history review and revoke any credentials or sessions found in shared artifacts.
10. **Pydantic-to-live schema compatibility:** No ORM metadata exists, so compare all route SQL columns and writes against production `SHOW CREATE TABLE`; snapshot-only alignment is insufficient.

