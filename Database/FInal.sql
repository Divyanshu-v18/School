CREATE TABLE `app_settings` (
  `setting_key` varchar(100) NOT NULL,
  `setting_value` json NOT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`setting_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `app_users` (
  `user_id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(255) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` enum('admin','teacher','staff') NOT NULL,
  `display_name` varchar(100) NOT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uq_app_users_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `login_attempt_logs` (
  `log_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `user_id` int DEFAULT NULL,
  `attempted_username` varchar(255) NOT NULL,
  `attempted_at` datetime(6) NOT NULL,
  `ip_address` varchar(45) DEFAULT NULL,
  `operating_system` varchar(20) NOT NULL,
  `browser` varchar(20) NOT NULL,
  `device` varchar(20) NOT NULL,
  `status` enum('SUCCESS','FAILED','BLOCKED','UNKNOWN_USER','DISABLED_ACCOUNT') NOT NULL,
  `failed_attempts` int unsigned NOT NULL,
  `lock_seconds` int unsigned NOT NULL,
  `locked_until` datetime(6) DEFAULT NULL,
  PRIMARY KEY (`log_id`),
  KEY `ix_login_user_time` (`user_id`,`attempted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `app_login_attempts` (
  `user_id` int NOT NULL,
  `failed_attempts` int unsigned NOT NULL DEFAULT '0',
  `locked_until` datetime(6) DEFAULT NULL,
  `last_failed_at` datetime(6) DEFAULT NULL,
  PRIMARY KEY (`user_id`),
  CONSTRAINT `fk_login_attempts_user` FOREIGN KEY (`user_id`) REFERENCES `app_users` (`user_id`) ON DELETE CASCADE ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `calendar_events` (
  `event_id` int NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `description` text,
  `start_date` date NOT NULL,
  `end_date` date DEFAULT NULL,
  `category` enum('general','academic','event','holiday','meeting','urgent') NOT NULL DEFAULT 'event',
  `is_urgent` tinyint(1) NOT NULL DEFAULT '0',
  `is_pinned` tinyint(1) NOT NULL DEFAULT '0',
  `published_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `show_on_calendar` tinyint(1) NOT NULL DEFAULT '1',
  `audience` enum('all','students','teachers','staff','parents') NOT NULL DEFAULT 'all',
  `event_type` enum('Holiday','Exam','Event','Meeting','Other') NOT NULL DEFAULT 'Event',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `classes` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(20) NOT NULL,
  `display_name` varchar(40) NOT NULL,
  `sort_order` int NOT NULL DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classes_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `exams` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(120) NOT NULL,
  `academic_year` varchar(20) DEFAULT NULL,
  `term` varchar(60) DEFAULT NULL,
  `start_date` date DEFAULT NULL,
  `end_date` date DEFAULT NULL,
  `default_max_marks` int NOT NULL DEFAULT '100',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_audit_logs` (
  `audit_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `event_utc` datetime(6) DEFAULT NULL,
  `action` varchar(80) NOT NULL,
  `actor_id` bigint DEFAULT NULL,
  `actor_name` varchar(255) DEFAULT NULL,
  `actor_role` varchar(40) DEFAULT NULL,
  `entity_id` bigint DEFAULT NULL,
  `student_id` bigint DEFAULT NULL,
  `payment_id` bigint DEFAULT NULL,
  `academic_year` char(9) DEFAULT NULL,
  `previous_values` json DEFAULT NULL,
  `updated_values` json DEFAULT NULL,
  `reason` text,
  `legacy_key` char(64) DEFAULT NULL,
  `legacy_record` json DEFAULT NULL,
  PRIMARY KEY (`audit_id`),
  UNIQUE KEY `uq_fee_audit_legacy` (`legacy_key`),
  KEY `idx_fee_audit_payment` (`payment_id`,`audit_id`),
  KEY `idx_fee_audit_student` (`student_id`,`academic_year`,`audit_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_structure` (
  `fee_id` int NOT NULL AUTO_INCREMENT,
  `class_name` varchar(20) NOT NULL,
  `fee_type` varchar(50) NOT NULL,
  `amount` decimal(10,2) NOT NULL,
  `academic_year` varchar(20) NOT NULL,
  `due_date` date DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`fee_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `salary_audit_logs` (
  `log_id` int NOT NULL AUTO_INCREMENT,
  `actor` varchar(100) DEFAULT NULL,
  `action` varchar(50) NOT NULL,
  `entity_type` varchar(50) NOT NULL,
  `entity_key` varchar(100) DEFAULT NULL,
  `details` json DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`log_id`),
  KEY `idx_salary_audit_created` (`created_at`),
  KEY `idx_salary_audit_entity` (`entity_type`,`entity_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `salary_heads` (
  `head_id` int NOT NULL AUTO_INCREMENT,
  `code` varchar(40) NOT NULL,
  `name` varchar(80) NOT NULL,
  `component_type` enum('earning','deduction') NOT NULL,
  `description` varchar(255) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`head_id`),
  UNIQUE KEY `uq_salary_heads_code` (`code`),
  UNIQUE KEY `uq_salary_heads_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `school_settings` (
  `setting_id` int NOT NULL AUTO_INCREMENT,
  `setting_key` varchar(50) NOT NULL,
  `setting_value` text NOT NULL,
  PRIMARY KEY (`setting_id`),
  UNIQUE KEY `uq_setting_key` (`setting_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_details` (
  `student_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(60) NOT NULL,
  `date_of_birth` date NOT NULL,
  `gender` enum('Male','Female','Other') NOT NULL,
  `category` enum('General','EWS','OBC','SC','ST','Others') NOT NULL,
  `blood_group` enum('A+','A-','B+','B-','AB+','AB-','O+','O-') NOT NULL,
  PRIMARY KEY (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_parent_details` (
  `student_id` int NOT NULL,
  `father_name` varchar(60) NOT NULL,
  `father_aadhar_last_four` char(4) NOT NULL,
  `father_phone` varchar(10) DEFAULT NULL,
  `mother_name` varchar(60) NOT NULL,
  `mother_aadhar_last_four` char(4) NOT NULL,
  `mother_phone` varchar(10) DEFAULT NULL,
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `uq_father_aadhar` (`father_aadhar_last_four`),
  UNIQUE KEY `uq_mother_aadhar` (`mother_aadhar_last_four`),
  CONSTRAINT `fk_parent_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_personal_details` (
  `student_id` int NOT NULL,
  `admission_date` date NOT NULL,
  `admission_no` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `aadhar_no_last_four` char(4) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `apaar_no` char(12) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `pen_no` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `bpl` enum('YES','NO') CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL,
  `class` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  `section` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci DEFAULT NULL,
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `uq_admission_no` (`admission_no`),
  UNIQUE KEY `uq_aadhar_no_last_four` (`aadhar_no_last_four`),
  UNIQUE KEY `uq_apaar_no` (`apaar_no`),
  UNIQUE KEY `uq_pen_no` (`pen_no`),
  CONSTRAINT `fk_personal_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_personal_details_backup` (
  `student_id` int NOT NULL,
  `admission_date` date NOT NULL,
  `admission_no` varchar(20) NOT NULL,
  `aadhar_no_last_four` char(4) NOT NULL,
  `apaar_no` char(12) NOT NULL,
  `pen_no` varchar(20) NOT NULL,
  `bpl` enum('YES','NO') NOT NULL,
  `class` enum('KIDSCARE','NUR','LKG','UKG','1','2','3','4','5','6','7','8','9','10','11','12') DEFAULT NULL,
  `section` enum('A','B','C','D') DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `subjects` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `normalized_name` varchar(100) NOT NULL,
  `code` varchar(20) NOT NULL,
  `description` varchar(255) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_subjects_normalized_name` (`normalized_name`),
  UNIQUE KEY `uq_subjects_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `subjects_legacy` (
  `subject_id` int NOT NULL AUTO_INCREMENT,
  `subject_name` varchar(100) NOT NULL,
  `subject_code` varchar(20) NOT NULL,
  `class_name` varchar(20) NOT NULL,
  `description` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`subject_id`),
  UNIQUE KEY `uq_subject_code` (`subject_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `teacher_details` (
  `teacher_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(60) NOT NULL,
  `date_of_birth` date NOT NULL,
  `gender` enum('Male','Female','Other') NOT NULL,
  `category` enum('General','EWS','OBC','SC','ST','Others') NOT NULL,
  `blood_group` enum('A+','A-','B+','B-','AB+','AB-','O+','O-') NOT NULL,
  `phone` varchar(10) NOT NULL,
  `email` varchar(100) NOT NULL,
  PRIMARY KEY (`teacher_id`),
  UNIQUE KEY `uq_teacher_phone` (`phone`),
  UNIQUE KEY `uq_teacher_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `teacher_personal_details` (
  `teacher_id` int NOT NULL,
  `date_of_joining` date NOT NULL,
  `joining_no` varchar(20) DEFAULT NULL,
  `aadhar_no` char(12) NOT NULL,
  `qualification` varchar(30) NOT NULL,
  `post` varchar(50) NOT NULL,
  `cl` int NOT NULL,
  PRIMARY KEY (`teacher_id`),
  UNIQUE KEY `uq_teacher_aadhar` (`aadhar_no`),
  UNIQUE KEY `uq_teacher_joining_no` (`joining_no`),
  CONSTRAINT `fk_personal_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `timetable` (
  `timetable_id` int NOT NULL AUTO_INCREMENT,
  `class_name` varchar(20) NOT NULL,
  `section` varchar(5) NOT NULL,
  `day_of_week` enum('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday') NOT NULL,
  `period_number` int NOT NULL,
  `subject` varchar(100) NOT NULL,
  `teacher_name` varchar(60) DEFAULT NULL,
  `start_time` time NOT NULL,
  `end_time` time NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`timetable_id`),
  UNIQUE KEY `uq_timetable_slot` (`class_name`,`section`,`day_of_week`,`period_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `transport_vehicles` (
  `vehicle_id` int NOT NULL AUTO_INCREMENT,
  `vehicle_number` varchar(30) NOT NULL,
  `vehicle_type` enum('Bus','Mini Bus','Van') NOT NULL DEFAULT 'Bus',
  `model_name` varchar(100) NOT NULL,
  `capacity` int NOT NULL,
  `route_name` varchar(100) NOT NULL,
  `fitness_expiry` date DEFAULT NULL,
  `status` enum('Active','Maintenance','Inactive') NOT NULL DEFAULT 'Active',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`vehicle_id`),
  UNIQUE KEY `uq_vehicle_number` (`vehicle_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `app_sessions` (
  `session_id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `token_hash` char(64) NOT NULL,
  `expires_at` datetime NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_seen_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`session_id`),
  UNIQUE KEY `uq_app_sessions_token_hash` (`token_hash`),
  KEY `idx_app_sessions_expiry` (`expires_at`),
  KEY `fk_app_sessions_user` (`user_id`),
  CONSTRAINT `fk_app_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `app_users` (`user_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `attendance` (
  `attendance_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `student_name` varchar(60) NOT NULL,
  `class_name` varchar(20) NOT NULL,
  `section` varchar(5) NOT NULL,
  `date` date NOT NULL,
  `status` enum('Present','Absent','Late') NOT NULL DEFAULT 'Present',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`attendance_id`),
  UNIQUE KEY `uq_attendance_student_date` (`student_id`,`date`),
  CONSTRAINT `fk_attendance_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `class_sections` (
  `id` int NOT NULL AUTO_INCREMENT,
  `class_id` int NOT NULL,
  `section` varchar(10) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_class_section` (`class_id`,`section`),
  CONSTRAINT `fk_class_sections_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `class_subjects` (
  `id` int NOT NULL AUTO_INCREMENT,
  `class_id` int NOT NULL,
  `subject_id` int NOT NULL,
  `teacher_id` int DEFAULT NULL,
  `periods_per_week` int DEFAULT NULL,
  `notes` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_class_subject` (`class_id`,`subject_id`),
  KEY `idx_cs_subject_id` (`subject_id`),
  KEY `idx_cs_teacher_id` (`teacher_id`),
  CONSTRAINT `fk_cs_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_cs_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_cs_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `exam_class_subjects` (
  `id` int NOT NULL AUTO_INCREMENT,
  `exam_id` int NOT NULL,
  `class_subject_id` int NOT NULL,
  `max_marks` int DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_exam_class_subject` (`exam_id`,`class_subject_id`),
  KEY `idx_ecs_class_subject_id` (`class_subject_id`),
  CONSTRAINT `fk_ecs_class_subject` FOREIGN KEY (`class_subject_id`) REFERENCES `class_subjects` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ecs_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `exam_classes` (
  `id` int NOT NULL AUTO_INCREMENT,
  `exam_id` int NOT NULL,
  `class_id` int NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_exam_class` (`exam_id`,`class_id`),
  KEY `idx_ec_class_id` (`class_id`),
  CONSTRAINT `fk_ec_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_ec_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `exams_legacy` (
  `exam_id` int NOT NULL AUTO_INCREMENT,
  `exam_name` varchar(100) NOT NULL,
  `class_name` varchar(20) NOT NULL,
  `subject` varchar(100) NOT NULL,
  `class_subject_id` int DEFAULT NULL,
  `exam_date` date NOT NULL,
  `max_marks` int NOT NULL DEFAULT '100',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`exam_id`),
  KEY `idx_exams_class_subject_id` (`class_subject_id`),
  CONSTRAINT `fk_exams_class_subject` FOREIGN KEY (`class_subject_id`) REFERENCES `class_subjects` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_fine_waivers` (
  `waiver_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `academic_year` varchar(20) NOT NULL,
  `fee_type` varchar(50) NOT NULL,
  `fee_period` varchar(20) NOT NULL DEFAULT 'ALL',
  `reason` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`waiver_id`),
  UNIQUE KEY `uq_fine_waiver` (`student_id`,`academic_year`,`fee_type`,`fee_period`),
  CONSTRAINT `fk_fee_fine_waivers_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_obligations` (
  `obligation_id` bigint NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `academic_year` char(9) NOT NULL,
  `head_id` int NOT NULL,
  `period_key` varchar(20) NOT NULL,
  `class_key` varchar(40) NOT NULL,
  `effective_date` date NOT NULL,
  `deadline` date DEFAULT NULL,
  `principal` decimal(12,2) NOT NULL,
  `late_fee` decimal(12,2) NOT NULL,
  PRIMARY KEY (`obligation_id`),
  UNIQUE KEY `uq_fee_obligation` (`student_id`,`academic_year`,`head_id`,`period_key`),
  CONSTRAINT `fk_fee_obligation_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_payments` (
  `payment_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `student_name` varchar(60) NOT NULL,
  `class_name` varchar(20) NOT NULL,
  `fee_type` varchar(50) NOT NULL,
  `fee_period` varchar(20) DEFAULT NULL,
  `amount_paid` decimal(10,2) NOT NULL,
  `payment_date` date NOT NULL,
  `payment_mode` enum('Cash','Online','Cheque','UPI') NOT NULL DEFAULT 'Cash',
  `status` enum('Paid','Pending','Partial') NOT NULL DEFAULT 'Paid',
  `remarks` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`payment_id`),
  UNIQUE KEY `uq_payment_owner` (`payment_id`,`student_id`),
  KEY `idx_fee_payments_student` (`student_id`),
  CONSTRAINT `fk_fee_payments_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_receipt_sources` (
  `payment_id` int NOT NULL,
  `student_id` int NOT NULL,
  `academic_year` char(9) NOT NULL,
  `head_id` int NOT NULL,
  `request_key` varchar(64) DEFAULT NULL,
  `request_fingerprint` char(64) DEFAULT NULL,
  PRIMARY KEY (`payment_id`),
  UNIQUE KEY `uq_fee_collection_retry` (`request_key`),
  KEY `idx_fee_credit_owner` (`student_id`,`academic_year`,`head_id`),
  KEY `idx_receipt_owner` (`payment_id`,`student_id`),
  CONSTRAINT `fk_fee_receipt_source` FOREIGN KEY (`payment_id`) REFERENCES `fee_payments` (`payment_id`),
  CONSTRAINT `fk_fee_source_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`),
  CONSTRAINT `fk_receipt_owner` FOREIGN KEY (`payment_id`, `student_id`) REFERENCES `fee_payments` (`payment_id`, `student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `results` (
  `id` int NOT NULL AUTO_INCREMENT,
  `exam_id` int NOT NULL,
  `student_id` int NOT NULL,
  `class_subject_id` int NOT NULL,
  `marks_obtained` int NOT NULL,
  `max_marks` int NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_result_exam_student_cs` (`exam_id`,`student_id`,`class_subject_id`),
  KEY `idx_res_student_id` (`student_id`),
  KEY `idx_res_class_subject_id` (`class_subject_id`),
  CONSTRAINT `fk_res_class_subject` FOREIGN KEY (`class_subject_id`) REFERENCES `class_subjects` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_res_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_results_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `student_address` (
  `address_id` int NOT NULL,
  `student_id` int NOT NULL,
  `house_no` varchar(10) DEFAULT NULL,
  `pincode` char(6) NOT NULL,
  `street` varchar(200) NOT NULL,
  `city` varchar(50) NOT NULL,
  `state` varchar(50) NOT NULL,
  PRIMARY KEY (`address_id`),
  KEY `idx_student_address_student_id` (`student_id`),
  CONSTRAINT `fk_address_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `teacher_address` (
  `teacher_id` int NOT NULL,
  `house_no` varchar(10) DEFAULT NULL,
  `street` varchar(200) NOT NULL,
  `city` varchar(50) NOT NULL,
  `state` varchar(50) NOT NULL,
  `pincode` char(6) NOT NULL,
  PRIMARY KEY (`teacher_id`),
  CONSTRAINT `fk_address_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `teacher_attendance` (
  `id` int NOT NULL AUTO_INCREMENT,
  `teacher_id` int NOT NULL,
  `teacher_name` varchar(100) NOT NULL,
  `post` varchar(100) DEFAULT NULL,
  `date` date NOT NULL,
  `status` enum('Present','Absent') DEFAULT 'Present',
  `time_in` varchar(20) DEFAULT '09:00',
  `time_out` varchar(20) DEFAULT '16:00',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_teacher_attendance_date` (`teacher_id`,`date`),
  CONSTRAINT `fk_teacher_attendance_teacher_id` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `transport_drivers` (
  `driver_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(100) NOT NULL,
  `phone` varchar(20) NOT NULL,
  `license_number` varchar(50) NOT NULL,
  `vehicle_id` int DEFAULT NULL,
  `status` enum('Active','On Route','On Leave') NOT NULL DEFAULT 'Active',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`driver_id`),
  UNIQUE KEY `uq_license_number` (`license_number`),
  KEY `idx_transport_drivers_vehicle_id` (`vehicle_id`),
  CONSTRAINT `fk_driver_vehicle` FOREIGN KEY (`vehicle_id`) REFERENCES `transport_vehicles` (`vehicle_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `transport_students` (
  `enrollment_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `route_name` varchar(100) NOT NULL,
  `pickup_drop_stop` varchar(150) NOT NULL,
  `vehicle_id` int DEFAULT NULL,
  `emergency_contact` varchar(20) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`enrollment_id`),
  UNIQUE KEY `uq_transport_student_id` (`student_id`),
  KEY `idx_transport_students_vehicle_id` (`vehicle_id`),
  CONSTRAINT `fk_student_transport_vehicle` FOREIGN KEY (`vehicle_id`) REFERENCES `transport_vehicles` (`vehicle_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_transport_students_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `exam_results_legacy` (
  `result_id` int NOT NULL AUTO_INCREMENT,
  `exam_id` int NOT NULL,
  `exam_class_subject_id` int DEFAULT NULL,
  `student_id` int NOT NULL,
  `student_name` varchar(60) NOT NULL,
  `marks_obtained` int NOT NULL,
  `grade` varchar(5) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`result_id`),
  KEY `fk_result_exam` (`exam_id`),
  KEY `idx_er_exam_class_subject_id` (`exam_class_subject_id`),
  KEY `idx_exam_results_legacy_student` (`student_id`),
  CONSTRAINT `fk_er_exam_class_subject` FOREIGN KEY (`exam_class_subject_id`) REFERENCES `exam_class_subjects` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_exam_results_legacy_student_id` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_result_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams_legacy` (`exam_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `fee_allocations` (
  `allocation_id` bigint NOT NULL AUTO_INCREMENT,
  `payment_id` int NOT NULL,
  `obligation_id` bigint NOT NULL,
  `amount` decimal(12,2) NOT NULL,
  `kind` enum('direct','advance','adjustment','opening') NOT NULL,
  `effective_date` date NOT NULL,
  `processed_at` timestamp(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `actor` varchar(255) NOT NULL,
  `reason` varchar(255) DEFAULT NULL,
  `request_key` varchar(64) NOT NULL,
  `before_credit` decimal(12,2) NOT NULL,
  `before_due` decimal(12,2) NOT NULL,
  PRIMARY KEY (`allocation_id`),
  UNIQUE KEY `uq_fee_allocation_event` (`payment_id`,`obligation_id`,`request_key`),
  KEY `fk_fee_allocation_obligation` (`obligation_id`),
  CONSTRAINT `fk_fee_allocation_obligation` FOREIGN KEY (`obligation_id`) REFERENCES `fee_obligations` (`obligation_id`),
  CONSTRAINT `fk_fee_allocation_source` FOREIGN KEY (`payment_id`) REFERENCES `fee_receipt_sources` (`payment_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `staff_employees` (
  `staff_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `staff_key` varchar(50) NOT NULL,
  `category` enum('teaching','non_teaching') NOT NULL,
  `teacher_id` int DEFAULT NULL,
  `driver_id` int DEFAULT NULL,
  `profile` json DEFAULT NULL,
  PRIMARY KEY (`staff_id`),
  UNIQUE KEY `uq_staff_key` (`staff_key`),
  UNIQUE KEY `uq_staff_teacher` (`teacher_id`),
  UNIQUE KEY `uq_staff_driver` (`driver_id`),
  CONSTRAINT `fk_staff_driver` FOREIGN KEY (`driver_id`) REFERENCES `transport_drivers` (`driver_id`) ON DELETE CASCADE,
  CONSTRAINT `fk_staff_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE CASCADE,
  CONSTRAINT `ck_staff_source` CHECK ((((`teacher_id` is null) or (`driver_id` is null)) and ((`driver_id` is null) or (`category` = _utf8mb4'non_teaching'))))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `salary_payments` (
  `payment_id` int NOT NULL AUTO_INCREMENT,
  `staff_key` varchar(50) NOT NULL,
  `payroll_month` tinyint NOT NULL,
  `payroll_year` smallint NOT NULL,
  `gross_salary` decimal(12,2) NOT NULL DEFAULT '0.00',
  `total_deductions` decimal(12,2) NOT NULL DEFAULT '0.00',
  `net_salary` decimal(12,2) NOT NULL DEFAULT '0.00',
  `payment_date` date DEFAULT NULL,
  `payment_mode` varchar(50) DEFAULT NULL,
  `reference_no` varchar(50) DEFAULT NULL,
  `remarks` varchar(255) DEFAULT NULL,
  `breakdown` json DEFAULT NULL,
  `status` enum('Paid','Pending') NOT NULL DEFAULT 'Pending',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`payment_id`),
  UNIQUE KEY `uq_salary_payment_period` (`staff_key`,`payroll_month`,`payroll_year`),
  KEY `idx_salary_payment_period` (`payroll_year`,`payroll_month`),
  KEY `idx_salary_payment_status` (`status`),
  CONSTRAINT `fk_salary_payment_employee` FOREIGN KEY (`staff_key`) REFERENCES `staff_employees` (`staff_key`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `salary_staff_components` (
  `component_id` int NOT NULL AUTO_INCREMENT,
  `staff_key` varchar(50) NOT NULL,
  `head_id` int NOT NULL,
  `amount` decimal(12,2) NOT NULL DEFAULT '0.00',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`component_id`),
  UNIQUE KEY `uq_salary_staff_head` (`staff_key`,`head_id`),
  KEY `idx_salary_components_staff` (`staff_key`),
  KEY `fk_salary_component_head` (`head_id`),
  CONSTRAINT `fk_salary_component_employee` FOREIGN KEY (`staff_key`) REFERENCES `staff_employees` (`staff_key`) ON DELETE RESTRICT,
  CONSTRAINT `fk_salary_component_head` FOREIGN KEY (`head_id`) REFERENCES `salary_heads` (`head_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `salary_staff_payment_profiles` (
  `staff_key` varchar(50) NOT NULL,
  `bank_name` varchar(100) DEFAULT NULL,
  `account_number` varchar(30) DEFAULT NULL,
  `ifsc_code` varchar(20) DEFAULT NULL,
  `pan_number` varchar(20) DEFAULT NULL,
  `upi_id` varchar(100) DEFAULT NULL,
  `payment_mode` varchar(50) DEFAULT NULL,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`staff_key`),
  CONSTRAINT `fk_salary_profile_employee` FOREIGN KEY (`staff_key`) REFERENCES `staff_employees` (`staff_key`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `staff_attendance` (
  `staff_id` bigint unsigned NOT NULL,
  `date` date NOT NULL,
  `status` enum('Present','Absent') NOT NULL,
  `time_in` varchar(20) DEFAULT '09:00',
  `time_out` varchar(20) DEFAULT '16:00',
  PRIMARY KEY (`staff_id`,`date`),
  CONSTRAINT `fk_staff_attendance_employee` FOREIGN KEY (`staff_id`) REFERENCES `staff_employees` (`staff_id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;


CREATE TABLE `assignments` (
  `id` int NOT NULL AUTO_INCREMENT,
  `title` varchar(200) NOT NULL,
  `class_id` int NOT NULL,
  `section` varchar(10) DEFAULT NULL,
  `class_subject_id` int NOT NULL,
  `due_date` date NOT NULL,
  `instructions` text,
  `status` enum('Draft','Published') NOT NULL DEFAULT 'Draft',
  `published_at` datetime(6) DEFAULT NULL,
  `published_by_user_id` int DEFAULT NULL,
  `request_key` varchar(64) NOT NULL,
  `created_by_user_id` int DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_assignments_request_key` (`request_key`),
  KEY `idx_assignments_class_due` (`class_id`,`due_date`),
  KEY `idx_assignments_class_subject` (`class_subject_id`),
  KEY `idx_assignments_creator` (`created_by_user_id`),
  KEY `idx_assignments_status_class_due` (`status`,`class_id`,`due_date`),
  KEY `fk_assignments_publisher` (`published_by_user_id`),
  CONSTRAINT `fk_assignments_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_assignments_class_subject` FOREIGN KEY (`class_subject_id`) REFERENCES `class_subjects` (`id`) ON DELETE RESTRICT,
  CONSTRAINT `fk_assignments_creator` FOREIGN KEY (`created_by_user_id`) REFERENCES `app_users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_assignments_publisher` FOREIGN KEY (`published_by_user_id`) REFERENCES `app_users` (`user_id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `assignment_publication_events` (
  `event_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `assignment_id` int NOT NULL,
  `event_type` enum('PUBLISH','UNPUBLISH') NOT NULL,
  `previous_status` enum('Draft','Published') NOT NULL,
  `new_status` enum('Draft','Published') NOT NULL,
  `performed_by_user_id` int DEFAULT NULL,
  `performed_by_name` varchar(100) DEFAULT NULL,
  `performed_at` datetime(6) NOT NULL,
  `request_key` varchar(64) DEFAULT NULL,
  PRIMARY KEY (`event_id`),
  UNIQUE KEY `uq_asg_pub_event_request_key` (`request_key`),
  KEY `idx_asg_pub_events_asg_time` (`assignment_id`,`performed_at`,`event_id`),
  KEY `idx_asg_pub_events_actor` (`performed_by_user_id`),
  CONSTRAINT `fk_asg_pub_events_actor` FOREIGN KEY (`performed_by_user_id`) REFERENCES `app_users` (`user_id`) ON DELETE SET NULL,
  CONSTRAINT `fk_asg_pub_events_assignment` FOREIGN KEY (`assignment_id`) REFERENCES `assignments` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE student_personal_details
ADD COLUMN transport_required TINYINT(1) NOT NULL DEFAULT 0
AFTER section;