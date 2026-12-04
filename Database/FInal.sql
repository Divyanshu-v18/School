-- Merged: schema.sql + Dump20261202.sql
-- Dump20261202.sql is a strict superset of schema.sql (all 35 tables + 3 newer ones + data), so it is used as the base.
CREATE DATABASE  IF NOT EXISTS `school_management` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `school_management`;
-- MySQL dump 10.13  Distrib 9.6.0, for macos26.4 (arm64)
--
-- Host: 127.0.0.1    Database: school_management
-- ------------------------------------------------------
-- Server version	9.6.0

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- GTID state at the beginning of the backup 
--

--
-- Table structure for table `app_sessions`
--

DROP TABLE IF EXISTS `app_sessions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=125 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `app_sessions`
--

LOCK TABLES `app_sessions` WRITE;
/*!40000 ALTER TABLE `app_sessions` DISABLE KEYS */;
INSERT INTO `app_sessions` VALUES (123,1,'cbbe580aae0d0fa259727063b8b8791d8946a436ce2c764eafc525b1de0edeb0','2026-12-02 10:09:36','2026-12-02 02:09:35','2026-12-02 02:09:35'),(124,1,'28ea2a435b46adf329490287ebc7c1c0ef97b68229e2b62497f4c09c6c5e510e','2026-12-02 17:25:15','2026-12-02 09:25:15','2026-12-02 09:25:15');
/*!40000 ALTER TABLE `app_sessions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `app_settings`
--

DROP TABLE IF EXISTS `app_settings`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `app_settings` (
  `setting_key` varchar(100) NOT NULL,
  `setting_value` json NOT NULL,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`setting_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `app_settings`
--

LOCK TABLES `app_settings` WRITE;
/*!40000 ALTER TABLE `app_settings` DISABLE KEYS */;
/*!40000 ALTER TABLE `app_settings` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `app_users`
--

DROP TABLE IF EXISTS `app_users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `app_users`
--

LOCK TABLES `app_users` WRITE;
/*!40000 ALTER TABLE `app_users` DISABLE KEYS */;
INSERT INTO `app_users` VALUES (1,'admin@abcpublic.edu','scrypt$dQ9GwBTtR1WqW/pUa6wChUIGQ11GD97Gfv72pGJQKgytb3ueASkvqqKld/ava6/aOsDUyIVslpcuoNXnwRqK1wUfrbtf44d3wkmjNr3jR50=','admin','Administrator',1,'2026-10-18 00:26:21','2026-10-18 00:26:21'),(2,'rbac_test_teacher','scrypt$NHi2rqzEatm8Vya4a49eS0YscB5elqo9lRCKK/hVpa52eoQX2qZETQeXVcrqo9GilvDfajiePpwea9ToJBUv81rpw3SWtOQ54LEcok5WbxE=','teacher','RBAC Test',1,'2026-10-18 00:41:46','2026-10-18 00:41:46');
/*!40000 ALTER TABLE `app_users` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `attendance`
--

DROP TABLE IF EXISTS `attendance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  UNIQUE KEY `uq_attendance_student_date` (`student_id`,`date`)
) ENGINE=InnoDB AUTO_INCREMENT=696 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `attendance`
--

LOCK TABLES `attendance` WRITE;
/*!40000 ALTER TABLE `attendance` DISABLE KEYS */;
INSERT INTO `attendance` VALUES (16,10097,'Demo UKG D','UKG','D','2026-10-15','Present','2026-10-15 11:13:38'),(17,10098,'Demo 1 A','1','A','2026-10-15','Present','2026-10-15 11:13:38'),(18,10099,'Demo 1 B','1','B','2026-10-15','Present','2026-10-15 11:13:38'),(41,10016,'Sample Student B','—','—','2026-10-17','Present','2026-10-17 09:08:35'),(42,10017,'Sample Student C','—','—','2026-10-17','Present','2026-10-17 09:08:35'),(43,10018,'Sample Student D','—','—','2026-10-17','Present','2026-10-17 09:08:35'),(364,10016,'Sample Student B','—','—','2026-10-18','Present','2026-10-17 18:41:53'),(365,10017,'Sample Student C','—','—','2026-10-18','Absent','2026-10-17 18:41:53'),(366,10018,'Sample Student D','—','—','2026-10-18','Present','2026-10-17 18:41:53'),(499,10211,'Rk','LKG','D','2026-11-14','Present','2026-11-14 11:34:11'),(561,10211,'Rk','LKG','D','2026-11-15','Present','2026-11-14 21:42:09'),(562,10212,'Vinu','7','B','2026-11-15','Present','2026-11-14 21:42:09'),(626,10211,'Rk','LKG','D','2026-11-17','Present','2026-11-17 04:17:34'),(627,10212,'Vinu','7','B','2026-11-17','Present','2026-11-17 04:17:34'),(628,10214,'jhe','','','2026-11-17','Present','2026-11-17 04:17:34'),(690,10212,'Vinu','7','B','2026-11-30','Absent','2026-11-30 16:01:18'),(691,10214,'jhe','','','2026-11-30','Absent','2026-11-30 16:01:18');
/*!40000 ALTER TABLE `attendance` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `calendar_events`
--

DROP TABLE IF EXISTS `calendar_events`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=28 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `calendar_events`
--

LOCK TABLES `calendar_events` WRITE;
/*!40000 ALTER TABLE `calendar_events` DISABLE KEYS */;
INSERT INTO `calendar_events` VALUES (1,'Parent-Teacher Meeting','Parent-Teacher interaction for Term 1 progress','2026-10-18','2026-10-18','meeting',0,0,'2026-10-15 11:13:20',1,'all','Meeting','2026-10-15 11:13:20'),(2,'Annual Sports Day','Inter-house athletic track & field events','2026-10-25','2026-10-25','event',0,0,'2026-10-15 11:13:20',1,'all','Event','2026-10-15 11:13:20'),(5,'Children Day Celebration','Cultural program and carnival','2026-11-14','2026-11-14','event',0,0,'2026-10-15 11:13:20',1,'all','Event','2026-10-15 11:13:20'),(10,'New year',NULL,'2027-01-01','2027-01-01','holiday',0,0,'2026-11-29 05:34:50',1,'all','Holiday','2026-11-29 05:34:50'),(11,'Annual Sports Meet 2026','The Annual Sports Meet will be held on October 25th at the main sports complex. All participants must report at 8:00 AM in proper sports kit.','2026-10-15',NULL,'event',0,0,'2026-10-15 11:13:20',0,'all','Event','2026-10-15 11:13:20'),(12,'Parent-Teacher Meeting (PTM)','Quarterly PTM for Classes 8 to 12 will take place this Saturday, October 18th, from 9:00 AM to 1:00 PM. Parents are cordially invited.','2026-10-15',NULL,'academic',0,0,'2026-10-15 11:13:20',0,'all','Other','2026-10-15 11:13:20'),(13,'Mid-Term Examination Schedule Announced','The date sheet for the Mid-Term Exams has been uploaded to the Exams portal. Exams will commence from November 3rd, 2026.','2026-10-15',NULL,'academic',0,0,'2026-10-15 11:13:20',1,'all','Exam','2026-10-15 11:13:20'),(14,'Diwali Break Notification','School will remain closed for Diwali festivities from October 31st to November 4th, 2026. Normal classes resume on November 5th.','2026-10-15',NULL,'holiday',0,0,'2026-10-15 11:13:20',0,'all','Holiday','2026-10-15 11:13:20'),(17,'Sports day','khgasidf wioeu ro9w','2026-10-23',NULL,'event',0,0,'2026-10-23 18:18:09',0,'all','Event','2026-10-23 18:18:09'),(18,'Diwali Holiday','There will be 10 days holiday for Diwali and Chhath puja \nWissing you a very happy Diwali','2026-11-15',NULL,'holiday',0,0,'2026-11-14 21:48:07',0,'all','Holiday','2026-11-14 21:48:07'),(19,'New Year','New year holiday','2026-11-29',NULL,'holiday',0,0,'2026-11-29 05:33:58',0,'all','Holiday','2026-11-29 05:33:58'),(26,'Winter vacation',NULL,'2026-11-29','2027-01-08','holiday',0,0,'2026-11-29 17:44:11',1,'all','Holiday','2026-11-29 17:44:11');
/*!40000 ALTER TABLE `calendar_events` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `class_sections`
--

DROP TABLE IF EXISTS `class_sections`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `class_sections` (
  `id` int NOT NULL AUTO_INCREMENT,
  `class_id` int NOT NULL,
  `section` varchar(10) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_class_section` (`class_id`,`section`),
  CONSTRAINT `fk_class_sections_class` FOREIGN KEY (`class_id`) REFERENCES `classes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=134 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `class_sections`
--

LOCK TABLES `class_sections` WRITE;
/*!40000 ALTER TABLE `class_sections` DISABLE KEYS */;
INSERT INTO `class_sections` VALUES (52,1,'A'),(51,1,'B'),(50,1,'C'),(49,1,'D'),(60,2,'A'),(59,2,'B'),(58,2,'C'),(57,2,'D'),(56,3,'A'),(55,3,'B'),(54,3,'C'),(53,3,'D'),(64,4,'A'),(63,4,'B'),(62,4,'C'),(61,4,'D'),(4,5,'A'),(3,5,'B'),(2,5,'C'),(1,5,'D'),(20,6,'A'),(19,6,'B'),(18,6,'C'),(17,6,'D'),(24,7,'A'),(23,7,'B'),(22,7,'C'),(21,7,'D'),(28,8,'A'),(27,8,'B'),(26,8,'C'),(25,8,'D'),(32,9,'A'),(31,9,'B'),(30,9,'C'),(29,9,'D'),(36,10,'A'),(35,10,'B'),(34,10,'C'),(33,10,'D'),(40,11,'A'),(39,11,'B'),(38,11,'C'),(37,11,'D'),(44,12,'A'),(43,12,'B'),(42,12,'C'),(41,12,'D'),(48,13,'A'),(47,13,'B'),(46,13,'C'),(45,13,'D'),(8,14,'A'),(7,14,'B'),(6,14,'C'),(5,14,'D'),(12,15,'A'),(11,15,'B'),(10,15,'C'),(9,15,'D'),(16,16,'A'),(15,16,'B'),(14,16,'C'),(13,16,'D');
/*!40000 ALTER TABLE `class_sections` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `class_subjects`
--

DROP TABLE IF EXISTS `class_subjects`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `class_subjects`
--

LOCK TABLES `class_subjects` WRITE;
/*!40000 ALTER TABLE `class_subjects` DISABLE KEYS */;
INSERT INTO `class_subjects` VALUES (1,1,1,5,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:57:32'),(2,2,1,10,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:57:32'),(3,3,1,12,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:57:32'),(4,4,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(5,5,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(6,6,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(7,7,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(8,8,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(9,9,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(10,10,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(11,11,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(12,12,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(13,13,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(14,14,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(15,15,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(16,16,1,NULL,NULL,NULL,'2026-11-30 15:34:30','2026-11-30 15:34:30'),(17,1,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(18,2,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(19,3,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(20,4,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(21,5,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(22,6,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(23,7,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(24,8,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(25,9,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(26,10,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(27,11,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(28,12,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(29,13,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(30,14,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(31,15,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43'),(32,16,2,NULL,NULL,NULL,'2026-11-30 15:56:43','2026-11-30 15:56:43');
/*!40000 ALTER TABLE `class_subjects` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `classes`
--

DROP TABLE IF EXISTS `classes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `classes` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(20) NOT NULL,
  `display_name` varchar(40) NOT NULL,
  `sort_order` int NOT NULL DEFAULT '0',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_classes_name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=115 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `classes`
--

LOCK TABLES `classes` WRITE;
/*!40000 ALTER TABLE `classes` DISABLE KEYS */;
INSERT INTO `classes` VALUES (1,'KIDSCARE','Kids Care',1,'2026-11-30 14:04:41'),(2,'NUR','Nursery',2,'2026-11-30 14:04:41'),(3,'LKG','LKG',3,'2026-11-30 14:04:41'),(4,'UKG','UKG',4,'2026-11-30 14:04:41'),(5,'1','Class 1',5,'2026-11-30 14:04:41'),(6,'2','Class 2',6,'2026-11-30 14:04:41'),(7,'3','Class 3',7,'2026-11-30 14:04:41'),(8,'4','Class 4',8,'2026-11-30 14:04:41'),(9,'5','Class 5',9,'2026-11-30 14:04:41'),(10,'6','Class 6',10,'2026-11-30 14:04:41'),(11,'7','Class 7',11,'2026-11-30 14:04:41'),(12,'8','Class 8',12,'2026-11-30 14:04:41'),(13,'9','Class 9',13,'2026-11-30 14:04:41'),(14,'10','Class 10',14,'2026-11-30 14:04:41'),(15,'11','Class 11',15,'2026-11-30 14:04:41'),(16,'12','Class 12',16,'2026-11-30 14:04:41');
/*!40000 ALTER TABLE `classes` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `exam_class_subjects`
--

DROP TABLE IF EXISTS `exam_class_subjects`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=37 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `exam_class_subjects`
--

LOCK TABLES `exam_class_subjects` WRITE;
/*!40000 ALTER TABLE `exam_class_subjects` DISABLE KEYS */;
INSERT INTO `exam_class_subjects` VALUES (1,1,2,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(2,1,18,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(3,1,3,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(4,1,19,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(5,1,4,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(6,1,20,NULL,1,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(7,2,2,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(8,2,3,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(9,2,4,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(10,2,18,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(11,2,19,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(12,2,20,NULL,1,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(13,3,5,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(14,3,21,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(15,3,6,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(16,3,22,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(17,3,7,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(18,3,23,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(19,3,8,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(20,3,24,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(21,3,9,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(22,3,25,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(23,3,10,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(24,3,26,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(25,3,11,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(26,3,27,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(27,3,12,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(28,3,28,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(29,3,13,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(30,3,29,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(31,3,14,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(32,3,30,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(33,3,15,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(34,3,31,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(35,3,16,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48'),(36,3,32,NULL,1,'2026-12-01 03:27:48','2026-12-01 03:27:48');
/*!40000 ALTER TABLE `exam_class_subjects` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `exam_classes`
--

DROP TABLE IF EXISTS `exam_classes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=19 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `exam_classes`
--

LOCK TABLES `exam_classes` WRITE;
/*!40000 ALTER TABLE `exam_classes` DISABLE KEYS */;
INSERT INTO `exam_classes` VALUES (1,1,2,'2026-12-01 03:20:41'),(2,1,3,'2026-12-01 03:20:41'),(3,1,4,'2026-12-01 03:20:41'),(4,2,2,'2026-12-01 03:22:22'),(5,2,3,'2026-12-01 03:22:22'),(6,2,4,'2026-12-01 03:22:22'),(7,3,5,'2026-12-01 03:27:48'),(8,3,6,'2026-12-01 03:27:48'),(9,3,7,'2026-12-01 03:27:48'),(10,3,8,'2026-12-01 03:27:48'),(11,3,9,'2026-12-01 03:27:48'),(12,3,10,'2026-12-01 03:27:48'),(13,3,11,'2026-12-01 03:27:48'),(14,3,12,'2026-12-01 03:27:48'),(15,3,13,'2026-12-01 03:27:48'),(16,3,14,'2026-12-01 03:27:48'),(17,3,15,'2026-12-01 03:27:48'),(18,3,16,'2026-12-01 03:27:48');
/*!40000 ALTER TABLE `exam_classes` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `exam_results_legacy`
--

DROP TABLE IF EXISTS `exam_results_legacy`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  CONSTRAINT `fk_er_exam_class_subject` FOREIGN KEY (`exam_class_subject_id`) REFERENCES `exam_class_subjects` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_result_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams_legacy` (`exam_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `exam_results_legacy`
--

LOCK TABLES `exam_results_legacy` WRITE;
/*!40000 ALTER TABLE `exam_results_legacy` DISABLE KEYS */;
/*!40000 ALTER TABLE `exam_results_legacy` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `exams`
--

DROP TABLE IF EXISTS `exams`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `exams`
--

LOCK TABLES `exams` WRITE;
/*!40000 ALTER TABLE `exams` DISABLE KEYS */;
INSERT INTO `exams` VALUES (1,'Mid term',NULL,NULL,'2026-12-01','2026-12-15',100,'2026-12-01 03:20:41','2026-12-01 03:20:41'),(2,'end term',NULL,NULL,'2026-12-01','2026-12-15',100,'2026-12-01 03:22:22','2026-12-01 03:22:22'),(3,'Mid term',NULL,NULL,'2026-12-01','2026-12-29',100,'2026-12-01 03:27:48','2026-12-01 03:27:48');
/*!40000 ALTER TABLE `exams` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `exams_legacy`
--

DROP TABLE IF EXISTS `exams_legacy`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=12 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `exams_legacy`
--

LOCK TABLES `exams_legacy` WRITE;
/*!40000 ALTER TABLE `exams_legacy` DISABLE KEYS */;
INSERT INTO `exams_legacy` VALUES (11,'kin','UKG','Mathematics',4,'2026-11-30',100,'2026-11-30 16:02:35');
/*!40000 ALTER TABLE `exams_legacy` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fee_fine_waivers`
--

DROP TABLE IF EXISTS `fee_fine_waivers`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fee_fine_waivers` (
  `waiver_id` int NOT NULL AUTO_INCREMENT,
  `student_id` int NOT NULL,
  `academic_year` varchar(20) NOT NULL,
  `fee_type` varchar(50) NOT NULL,
  `fee_period` varchar(20) NOT NULL DEFAULT 'ALL',
  `reason` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`waiver_id`),
  UNIQUE KEY `uq_fine_waiver` (`student_id`,`academic_year`,`fee_type`,`fee_period`)
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fee_fine_waivers`
--

LOCK TABLES `fee_fine_waivers` WRITE;
/*!40000 ALTER TABLE `fee_fine_waivers` DISABLE KEYS */;
/*!40000 ALTER TABLE `fee_fine_waivers` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fee_payments`
--

DROP TABLE IF EXISTS `fee_payments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  PRIMARY KEY (`payment_id`)
) ENGINE=InnoDB AUTO_INCREMENT=118 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fee_payments`
--

LOCK TABLES `fee_payments` WRITE;
/*!40000 ALTER TABLE `fee_payments` DISABLE KEYS */;
/*!40000 ALTER TABLE `fee_payments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fee_structure`
--

DROP TABLE IF EXISTS `fee_structure`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fee_structure` (
  `fee_id` int NOT NULL AUTO_INCREMENT,
  `class_name` varchar(20) NOT NULL,
  `fee_type` varchar(50) NOT NULL,
  `amount` decimal(10,2) NOT NULL,
  `academic_year` varchar(20) NOT NULL,
  `due_date` date DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`fee_id`)
) ENGINE=InnoDB AUTO_INCREMENT=1776 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fee_structure`
--

LOCK TABLES `fee_structure` WRITE;
/*!40000 ALTER TABLE `fee_structure` DISABLE KEYS */;
INSERT INTO `fee_structure` VALUES (13,'10','Computer Lab & IT Fee',450.00,'2026-2027',NULL,'2026-11-12 16:24:56'),(14,'9','Computer Lab & IT Fee',400.00,'2026-2027',NULL,'2026-11-12 16:24:56'),(37,'KIDSCARE','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(38,'NUR','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(39,'LKG','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(40,'UKG','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(41,'1','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(42,'2','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(43,'3','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(44,'4','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(45,'5','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(46,'6','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(47,'7','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(48,'8','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(49,'9','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(50,'10','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(51,'11','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(52,'12','Sports Fee',0.00,'2026-2027',NULL,'2026-11-13 01:57:50'),(1728,'KIDSCARE','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1729,'KIDSCARE','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1730,'KIDSCARE','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1731,'NUR','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1732,'NUR','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1733,'NUR','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1734,'LKG','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1735,'LKG','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1736,'LKG','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1737,'UKG','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1738,'UKG','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1739,'UKG','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1740,'1','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1741,'1','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1742,'1','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1743,'2','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1744,'2','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1745,'2','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1746,'3','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1747,'3','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1748,'3','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1749,'4','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1750,'4','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1751,'4','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1752,'5','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1753,'5','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1754,'5','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1755,'6','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1756,'6','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1757,'6','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1758,'7','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1759,'7','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1760,'7','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1761,'8','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1762,'8','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1763,'8','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1764,'9','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1765,'9','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1766,'9','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1767,'10','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1768,'10','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1769,'10','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1770,'11','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1771,'11','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1772,'11','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1773,'12','Monthly',500.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1774,'12','1st Term',0.00,'2026-2027',NULL,'2026-11-21 11:22:20'),(1775,'12','Term fee',100.00,'2026-2027',NULL,'2026-11-21 11:22:20');
/*!40000 ALTER TABLE `fee_structure` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `results`
--

DROP TABLE IF EXISTS `results`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  CONSTRAINT `fk_res_exam` FOREIGN KEY (`exam_id`) REFERENCES `exams` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `results`
--

LOCK TABLES `results` WRITE;
/*!40000 ALTER TABLE `results` DISABLE KEYS */;
INSERT INTO `results` VALUES (1,1,10086,2,90,100,'2026-12-01 03:21:31','2026-12-01 03:21:31'),(2,3,10231,5,90,100,'2026-12-01 03:28:28','2026-12-01 03:28:28'),(3,3,10232,5,23,100,'2026-12-01 03:28:28','2026-12-01 03:28:28'),(4,3,10100,5,45,100,'2026-12-01 03:28:28','2026-12-01 03:28:28'),(5,3,10101,5,67,100,'2026-12-01 03:28:28','2026-12-01 03:28:28');
/*!40000 ALTER TABLE `results` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_audit_logs`
--

DROP TABLE IF EXISTS `salary_audit_logs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=51 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_audit_logs`
--

LOCK TABLES `salary_audit_logs` WRITE;
/*!40000 ALTER TABLE `salary_audit_logs` DISABLE KEYS */;
INSERT INTO `salary_audit_logs` VALUES (1,'admin@abcpublic.edu','type_created','salary_type','2','{\"name\": \"Bonus\", \"component_type\": \"earning\"}','2026-11-19 16:58:27'),(2,'admin@abcpublic.edu','structure_saved','salary_structure',NULL,'{\"changed\": 56, \"changes\": [{\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_10\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_20\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_15\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_24\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_28\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_25\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_18\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_21\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_26\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_23\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_13\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_29\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_19\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_11\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_1\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_12\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_27\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_16\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_22\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_17\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_14\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_6\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_5\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_32\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_3\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_4\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_1\"}, {\"new\": \"100.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_2\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_10\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_20\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_15\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_24\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_28\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_25\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_18\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_21\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_26\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_23\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_13\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_29\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_19\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_11\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_1\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_12\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_27\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_16\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_22\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_17\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_14\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_6\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_5\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"teacher_32\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"driver_3\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"driver_4\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"driver_1\"}, {\"new\": \"0.00\", \"old\": null, \"type\": \"Bonus\", \"staff\": \"driver_2\"}]}','2026-11-19 17:01:27'),(3,'admin@abcpublic.edu','bank_updated','staff','teacher_10',NULL,'2026-11-19 17:01:50'),(4,'admin@abcpublic.edu','bank_updated','staff','teacher_10',NULL,'2026-11-19 17:02:35'),(5,'admin@abcpublic.edu','bank_updated','staff','teacher_10',NULL,'2026-11-19 17:22:10'),(6,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-11\", \"reference\": \"SAL202611-0001\"}','2026-11-20 04:27:46'),(7,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"SAL202604-0002\"}','2026-11-20 04:28:00'),(8,'admin@abcpublic.edu','bank_updated','staff','teacher_10',NULL,'2026-11-20 04:33:48'),(9,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"100.00\", \"mode\": \"Cash\", \"period\": \"2026-10\", \"reference\": \"SAL202610-0003\"}','2026-11-20 04:33:55'),(10,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"100.00\", \"mode\": \"Cheque\", \"period\": \"2026-07\", \"reference\": \"SAL202607-0004\"}','2026-11-20 05:22:32'),(11,'admin@abcpublic.edu','type_created','salary_type','3','{\"name\": \"Leave\", \"component_type\": \"deduction\"}','2026-11-20 05:41:37'),(12,'admin@abcpublic.edu','structure_saved','salary_structure',NULL,'{\"changed\": 4, \"changes\": [{\"new\": \"20.00\", \"old\": null, \"type\": \"Leave\", \"staff\": \"teacher_10\"}, {\"new\": \"10.00\", \"old\": null, \"type\": \"Leave\", \"staff\": \"teacher_22\"}, {\"new\": \"5.00\", \"old\": null, \"type\": \"Leave\", \"staff\": \"teacher_12\"}, {\"new\": \"7.00\", \"old\": null, \"type\": \"Leave\", \"staff\": \"driver_4\"}]}','2026-11-20 05:43:18'),(13,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_20','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"SAL202604-0005\"}','2026-11-20 05:43:52'),(14,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_15','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"SAL202604-0006\"}','2026-11-20 05:43:55'),(15,'admin@abcpublic.edu','bulk_disbursed','salary_payment','2026-04','{\"mode\": \"Bank Transfer\", \"paid\": 25, \"total\": \"2478.00\", \"section\": null, \"skipped\": 0}','2026-11-20 05:44:01'),(16,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_15','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-05\", \"reference\": \"SAL202605-0032\"}','2026-11-20 05:47:35'),(17,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_18','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-08\", \"reference\": \"SAL202608-0033\"}','2026-11-20 09:58:30'),(18,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_20','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-05\", \"reference\": \"SAL202605-0034\"}','2026-11-20 10:03:41'),(19,'admin@abcpublic.edu','bank_updated','staff','teacher_10',NULL,'2026-11-20 10:43:56'),(20,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_28','{\"net\": \"100.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-06\", \"reference\": \"SAL202606-0035\"}','2026-11-20 11:14:49'),(21,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"25000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:37:43'),(22,'sec_admin','payment_recorded','salary_payment','teacher_9933','{\"net\": \"25000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"TXN-P6-SAL-01\"}','2026-11-21 09:37:43'),(23,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"15000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_9944\"}]}','2026-11-21 09:37:43'),(24,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"25000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:11'),(25,'sec_admin','payment_recorded','salary_payment','teacher_9933','{\"net\": \"25000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"TXN-P6-SAL-01\"}','2026-11-21 09:38:11'),(26,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"15000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_9944\"}]}','2026-11-21 09:38:11'),(27,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"32000.00\", \"old\": \"25000.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:11'),(28,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"25000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:31'),(29,'sec_admin','payment_recorded','salary_payment','teacher_9933','{\"net\": \"25000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"TXN-P6-SAL-01\"}','2026-11-21 09:38:31'),(30,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"15000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_9944\"}]}','2026-11-21 09:38:31'),(31,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"32000.00\", \"old\": \"25000.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:31'),(32,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"25000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:51'),(33,'sec_admin','payment_recorded','salary_payment','teacher_9933','{\"net\": \"25000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-04\", \"reference\": \"TXN-P6-SAL-01\"}','2026-11-21 09:38:51'),(34,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"15000.00\", \"old\": null, \"type\": \"Basic Pay\", \"staff\": \"driver_9944\"}]}','2026-11-21 09:38:51'),(35,'sec_admin','structure_saved','salary_structure',NULL,'{\"changed\": 1, \"changes\": [{\"new\": \"32000.00\", \"old\": \"25000.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_9933\"}]}','2026-11-21 09:38:51'),(36,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"80.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-05\", \"reference\": \"SAL202605-0040\"}','2026-11-21 10:42:33'),(37,'admin@abcpublic.edu','structure_saved','salary_structure',NULL,'{\"changed\": 28, \"changes\": [{\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_10\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_20\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_15\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_24\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_28\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_25\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_18\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_21\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_26\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_23\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_13\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_29\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_19\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_11\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_1\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_12\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_27\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_16\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_22\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_17\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_14\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_6\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_5\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"teacher_32\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"driver_3\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"driver_4\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"driver_1\"}, {\"new\": \"5000.00\", \"old\": \"100.00\", \"type\": \"Basic Pay\", \"staff\": \"driver_2\"}]}','2026-11-21 11:14:20'),(38,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"4980.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-06\", \"reference\": \"SAL202606-0041\"}','2026-11-21 11:15:06'),(39,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_10','{\"net\": \"4980.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-08\", \"reference\": \"SAL202608-0042\"}','2026-11-21 11:15:19'),(40,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_23','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-11\", \"reference\": \"SAL202611-0043\"}','2026-11-21 11:16:33'),(41,'admin@abcpublic.edu','payment_reverted','salary_payment','teacher_10','{\"net\": \"100.00\", \"period\": \"2026-04\"}','2026-11-27 17:53:26'),(42,'admin@abcpublic.edu','type_deleted','salary_type','3','{\"name\": \"Leave\"}','2026-11-27 18:11:32'),(43,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-05\", \"reference\": \"SAL202605-0044\"}','2026-11-29 12:36:33'),(44,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-06\", \"reference\": \"SAL202606-0045\"}','2026-11-29 12:36:38'),(45,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-07\", \"reference\": \"SAL202607-0046\"}','2026-11-29 12:36:42'),(46,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-08\", \"reference\": \"SAL202608-0047\"}','2026-11-29 12:36:47'),(47,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-09\", \"reference\": \"SAL202609-0048\"}','2026-11-29 12:36:52'),(48,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-10\", \"reference\": \"SAL202610-0049\"}','2026-11-29 12:36:57'),(49,'admin@abcpublic.edu','payment_recorded','salary_payment','teacher_5','{\"net\": \"5000.00\", \"mode\": \"Bank Transfer\", \"period\": \"2026-11\", \"reference\": \"SAL202611-0050\"}','2026-11-29 12:37:02'),(50,'admin@abcpublic.edu','type_deleted','salary_type','2','{\"name\": \"Bonus\"}','2026-12-02 10:14:29');
/*!40000 ALTER TABLE `salary_audit_logs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_heads`
--

DROP TABLE IF EXISTS `salary_heads`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_heads`
--

LOCK TABLES `salary_heads` WRITE;
/*!40000 ALTER TABLE `salary_heads` DISABLE KEYS */;
INSERT INTO `salary_heads` VALUES (1,'basic_pay','Basic Pay','earning','Monthly base pay',1,'2026-11-19 16:34:06','2026-11-19 16:34:06'),(2,'bonus_del_2','Bonus [deleted 2]','earning',NULL,0,'2026-11-19 16:58:27','2026-12-02 10:14:29'),(3,'leave_del_3','Leave [deleted 3]','deduction',NULL,0,'2026-11-20 05:41:37','2026-11-27 18:11:32');
/*!40000 ALTER TABLE `salary_heads` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_payments`
--

DROP TABLE IF EXISTS `salary_payments`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  KEY `idx_salary_payment_status` (`status`)
) ENGINE=InnoDB AUTO_INCREMENT=51 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_payments`
--

LOCK TABLES `salary_payments` WRITE;
/*!40000 ALTER TABLE `salary_payments` DISABLE KEYS */;
INSERT INTO `salary_payments` VALUES (1,'teacher_10',11,2026,100.00,0.00,100.00,'2026-11-20','Bank Transfer','SAL202611-0001',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 04:27:46','2026-11-20 04:27:46'),(3,'teacher_10',10,2026,100.00,0.00,100.00,'2026-10-31','Cash','SAL202610-0003',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 04:33:55','2026-11-20 04:33:55'),(4,'teacher_10',7,2026,100.00,0.00,100.00,'2026-07-31','Cheque','SAL202607-0004',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:22:32','2026-11-20 05:22:32'),(5,'teacher_20',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0005',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:43:52','2026-11-20 05:43:52'),(6,'teacher_15',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0006',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:43:55','2026-11-20 05:43:55'),(7,'teacher_24',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0007',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(8,'teacher_28',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0008',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(9,'teacher_25',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0009',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(10,'teacher_18',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0010',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(11,'teacher_21',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0011',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(12,'teacher_26',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0012',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(13,'teacher_23',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0013',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(14,'teacher_13',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0014',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(15,'teacher_29',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0015',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(16,'teacher_19',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0016',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(17,'teacher_11',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0017',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(18,'teacher_1',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0018',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(19,'teacher_12',4,2026,100.00,5.00,95.00,'2026-04-30','Bank Transfer','SAL202604-0019',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"5.00\", \"head_id\": 3}]}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(20,'teacher_27',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0020',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(21,'teacher_16',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0021',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(22,'teacher_22',4,2026,100.00,10.00,90.00,'2026-04-30','Bank Transfer','SAL202604-0022',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"10.00\", \"head_id\": 3}]}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(23,'teacher_17',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0023',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(24,'teacher_14',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0024',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(25,'teacher_6',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0025',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(26,'teacher_5',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0026',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(27,'teacher_32',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0027',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(28,'driver_3',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0028',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(29,'driver_4',4,2026,100.00,7.00,93.00,'2026-04-30','Bank Transfer','SAL202604-0029',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"7.00\", \"head_id\": 3}]}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(30,'driver_1',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0030',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(31,'driver_2',4,2026,100.00,0.00,100.00,'2026-04-30','Bank Transfer','SAL202604-0031',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:44:01','2026-11-20 05:44:01'),(32,'teacher_15',5,2026,100.00,0.00,100.00,'2026-05-31','Bank Transfer','SAL202605-0032',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 05:47:35','2026-11-20 05:47:35'),(33,'teacher_18',8,2026,100.00,0.00,100.00,'2026-08-31','Bank Transfer','SAL202608-0033',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 09:58:30','2026-11-20 09:58:30'),(34,'teacher_20',5,2026,100.00,0.00,100.00,'2026-11-20','Bank Transfer','SAL202605-0034',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 10:03:41','2026-11-20 10:03:41'),(35,'teacher_28',6,2026,100.00,0.00,100.00,'2026-11-20','Bank Transfer','SAL202606-0035',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-20 11:14:49','2026-11-20 11:14:49'),(40,'teacher_10',5,2026,100.00,20.00,80.00,'2026-11-21','Bank Transfer','SAL202605-0040',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"100.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"20.00\", \"head_id\": 3}]}','Paid','2026-11-21 10:42:33','2026-11-21 10:42:33'),(41,'teacher_10',6,2026,5000.00,20.00,4980.00,'2026-11-21','Bank Transfer','SAL202606-0041',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"20.00\", \"head_id\": 3}]}','Paid','2026-11-21 11:15:06','2026-11-21 11:15:06'),(42,'teacher_10',8,2026,5000.00,20.00,4980.00,'2026-11-21','Bank Transfer','SAL202608-0042',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": [{\"code\": \"leave\", \"name\": \"Leave\", \"amount\": \"20.00\", \"head_id\": 3}]}','Paid','2026-11-21 11:15:19','2026-11-21 11:15:19'),(43,'teacher_23',11,2026,5000.00,0.00,5000.00,'2026-11-21','Bank Transfer','SAL202611-0043',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-21 11:16:33','2026-11-21 11:16:33'),(44,'teacher_5',5,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202605-0044',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:33','2026-11-29 12:36:33'),(45,'teacher_5',6,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202606-0045',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:38','2026-11-29 12:36:38'),(46,'teacher_5',7,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202607-0046',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:42','2026-11-29 12:36:42'),(47,'teacher_5',8,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202608-0047',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:47','2026-11-29 12:36:47'),(48,'teacher_5',9,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202609-0048',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:52','2026-11-29 12:36:52'),(49,'teacher_5',10,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202610-0049',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:36:57','2026-11-29 12:36:57'),(50,'teacher_5',11,2026,5000.00,0.00,5000.00,'2026-11-29','Bank Transfer','SAL202611-0050',NULL,'{\"earnings\": [{\"code\": \"basic_pay\", \"name\": \"Basic Pay\", \"amount\": \"5000.00\", \"head_id\": 1}], \"deductions\": []}','Paid','2026-11-29 12:37:02','2026-11-29 12:37:02');
/*!40000 ALTER TABLE `salary_payments` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_staff_components`
--

DROP TABLE IF EXISTS `salary_staff_components`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  CONSTRAINT `fk_salary_component_head` FOREIGN KEY (`head_id`) REFERENCES `salary_heads` (`head_id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_staff_components`
--

LOCK TABLES `salary_staff_components` WRITE;
/*!40000 ALTER TABLE `salary_staff_components` DISABLE KEYS */;
INSERT INTO `salary_staff_components` VALUES (1,'teacher_10',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(2,'teacher_20',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(3,'teacher_15',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(4,'teacher_24',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(5,'teacher_28',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(6,'teacher_25',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(7,'teacher_18',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(8,'teacher_21',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(9,'teacher_26',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(10,'teacher_23',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(11,'teacher_13',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(12,'teacher_29',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(13,'teacher_19',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(14,'teacher_11',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(15,'teacher_1',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(16,'teacher_12',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(17,'teacher_27',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(18,'teacher_16',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(19,'teacher_22',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(20,'teacher_17',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(21,'teacher_14',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(22,'teacher_6',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(23,'teacher_5',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(24,'teacher_32',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(25,'driver_3',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(26,'driver_4',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(27,'driver_1',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20'),(28,'driver_2',1,5000.00,'2026-11-19 17:01:27','2026-11-21 11:14:20');
/*!40000 ALTER TABLE `salary_staff_components` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `salary_staff_payment_profiles`
--

DROP TABLE IF EXISTS `salary_staff_payment_profiles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `salary_staff_payment_profiles` (
  `staff_key` varchar(50) NOT NULL,
  `bank_name` varchar(100) DEFAULT NULL,
  `account_number` varchar(30) DEFAULT NULL,
  `ifsc_code` varchar(20) DEFAULT NULL,
  `pan_number` varchar(20) DEFAULT NULL,
  `upi_id` varchar(100) DEFAULT NULL,
  `payment_mode` varchar(50) DEFAULT NULL,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`staff_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `salary_staff_payment_profiles`
--

LOCK TABLES `salary_staff_payment_profiles` WRITE;
/*!40000 ALTER TABLE `salary_staff_payment_profiles` DISABLE KEYS */;
INSERT INTO `salary_staff_payment_profiles` VALUES ('teacher_10','State Bank of India','123456789012','SBIN0001234','ABCDE1234F','teacher10@sbi','Bank Transfer','2026-11-20 10:43:56');
/*!40000 ALTER TABLE `salary_staff_payment_profiles` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `school_settings`
--

DROP TABLE IF EXISTS `school_settings`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `school_settings` (
  `setting_id` int NOT NULL AUTO_INCREMENT,
  `setting_key` varchar(50) NOT NULL,
  `setting_value` text NOT NULL,
  PRIMARY KEY (`setting_id`),
  UNIQUE KEY `uq_setting_key` (`setting_key`)
) ENGINE=InnoDB AUTO_INCREMENT=216 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `school_settings`
--

LOCK TABLES `school_settings` WRITE;
/*!40000 ALTER TABLE `school_settings` DISABLE KEYS */;
INSERT INTO `school_settings` VALUES (1,'school_name','Sunrise International Academy'),(2,'school_email','admin@sunriseacademy.edu'),(3,'school_phone','+91 98765 43210'),(4,'school_address','123 Education Lane, Knowledge Park, City'),(5,'academic_year','2026-2027'),(6,'principal_name','Dr. Rajesh Sharma'),(13,'affiliation','CBSE / Board Code: 93821'),(14,'currency','₹ (INR)'),(15,'cutoff_time','09:00'),(51,'fee_heads:2026-2027','[{\"head_id\": 1, \"name\": \"Monthly fee\", \"frequency\": \"monthly\", \"due_day\": 10, \"description\": \"Monthly tuition fee\", \"is_active\": 0}, {\"head_id\": 2, \"name\": \"Sports Fee\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Annual sports fee\", \"is_active\": 0}, {\"head_id\": 3, \"name\": \"Term 1 Tuition\", \"frequency\": \"quarterly\", \"due_day\": null, \"description\": \"Term tuition fee\", \"is_active\": false}, {\"head_id\": 4, \"name\": \"Computer Lab & IT Fee\", \"frequency\": \"quarterly\", \"due_day\": 20, \"description\": \"Updated description\", \"is_active\": 0}, {\"head_id\": 5, \"name\": \"Activity Fee\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Annual extracurricular activity fee\", \"is_active\": 0}, {\"head_id\": 6, \"name\": \"Monthly\", \"frequency\": \"monthly\", \"due_day\": 5, \"description\": null, \"is_active\": false}, {\"head_id\": 7, \"name\": \"Session charge\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 8, \"name\": \"Term 1\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Exam fee\", \"is_active\": false}, {\"head_id\": 9, \"name\": \"Half Yearly\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 10, \"name\": \"Term 2\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 11, \"name\": \"Final yearly\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 12, \"name\": \"Others\", \"frequency\": \"one_time\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 13, \"name\": \"Event\", \"frequency\": \"one_time\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 14, \"name\": \"Monthly\", \"frequency\": \"monthly\", \"due_day\": 5, \"description\": null, \"is_active\": false}, {\"head_id\": 15, \"name\": \"1st Term\", \"frequency\": \"yearly\", \"due_day\": 12, \"description\": null, \"is_active\": false}, {\"head_id\": 16, \"name\": \"Term fee\", \"frequency\": \"half_yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 17, \"name\": \"Term fee 1\", \"frequency\": \"half_yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 18, \"name\": \"jh\", \"frequency\": \"monthly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 19, \"name\": \"exam\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": null, \"is_active\": false}, {\"head_id\": 20, \"name\": \"Phase1 Test Monthly Updated\", \"frequency\": \"monthly\", \"due_day\": 12, \"description\": \"Updated description\", \"is_active\": false, \"late_fee\": 200.0}, {\"head_id\": 21, \"name\": \"Phase1 Test Monthly Without Late\", \"frequency\": \"monthly\", \"due_day\": 15, \"description\": \"Test head without late fee\", \"is_active\": false, \"late_fee\": null}, {\"head_id\": 22, \"name\": \"Phase1 Test Monthly Zero Late\", \"frequency\": \"monthly\", \"due_day\": 20, \"description\": \"Test head with 0 late fee\", \"is_active\": false, \"late_fee\": 0.0}, {\"head_id\": 23, \"name\": \"Phase1 Test Monthly Updated\", \"frequency\": \"monthly\", \"due_day\": 12, \"description\": \"Updated description\", \"is_active\": false, \"late_fee\": 200.0}, {\"head_id\": 24, \"name\": \"Phase1 Test Monthly Without Late\", \"frequency\": \"monthly\", \"due_day\": 15, \"description\": \"Test head without late fee\", \"is_active\": false, \"late_fee\": null}, {\"head_id\": 25, \"name\": \"Phase1 Test Monthly Zero Late\", \"frequency\": \"monthly\", \"due_day\": 20, \"description\": \"Test head with 0 late fee\", \"is_active\": false, \"late_fee\": 0.0}, {\"head_id\": 26, \"name\": \"Sports Fee P6\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Fee head reference integrity test\", \"is_active\": false, \"late_fee\": null}, {\"head_id\": 27, \"name\": \"Sports Fee P6\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Fee head reference integrity test\", \"is_active\": false, \"late_fee\": null}, {\"head_id\": 28, \"name\": \"Sports Fee P6\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Fee head reference integrity test\", \"is_active\": false, \"late_fee\": null}, {\"head_id\": 29, \"name\": \"Sports Fee P6\", \"frequency\": \"yearly\", \"due_day\": null, \"description\": \"Fee head reference integrity test\", \"is_active\": false, \"late_fee\": null}]'),(53,'salary_disbursements:2026_november','{\"teacher_1\": {\"staff_key\": \"teacher_1\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 64250.0, \"total_deductions\": 8812.5, \"net_salary\": 55437.5, \"payment_mode\": \"Bank Transfer (NEFT)\", \"payment_date\": \"2026-11-15\", \"reference_no\": \"SAL261019\", \"remarks\": \"Salary credited\", \"status\": \"Paid\", \"paid_at\": \"2026-11-15T10:00:00\"}, \"teacher_10\": {\"staff_key\": \"teacher_10\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Bank Transfer (NEFT)\", \"payment_date\": \"2026-11-15\", \"reference_no\": \"SAL261020\", \"remarks\": \"Salary credited\", \"status\": \"Paid\", \"paid_at\": \"2026-11-15T10:05:00\"}, \"driver_1\": {\"staff_key\": \"driver_1\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 31700.0, \"total_deductions\": 4425.0, \"net_salary\": 27275.0, \"payment_mode\": \"Bank Transfer (NEFT)\", \"payment_date\": \"2026-11-15\", \"reference_no\": \"SAL261021\", \"remarks\": \"Driver salary credited\", \"status\": \"Paid\", \"paid_at\": \"2026-11-15T10:10:00\"}, \"teacher_5\": {\"staff_key\": \"teacher_5\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 35750.0, \"total_deductions\": 4987.5, \"net_salary\": 30762.5, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601101\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161202\"}, \"teacher_6\": {\"staff_key\": \"teacher_6\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 35750.0, \"total_deductions\": 4987.5, \"net_salary\": 30762.5, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601201\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161215\"}, \"teacher_11\": {\"staff_key\": \"teacher_11\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601401\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161224\"}, \"teacher_12\": {\"staff_key\": \"teacher_12\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601501\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161231\"}, \"teacher_13\": {\"staff_key\": \"teacher_13\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601601\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161247\"}, \"teacher_14\": {\"staff_key\": \"teacher_14\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601701\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161254\"}, \"teacher_15\": {\"staff_key\": \"teacher_15\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601801\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161261\"}, \"teacher_16\": {\"staff_key\": \"teacher_16\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2601901\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161268\"}, \"teacher_17\": {\"staff_key\": \"teacher_17\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602001\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161274\"}, \"teacher_18\": {\"staff_key\": \"teacher_18\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602101\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161281\"}, \"teacher_19\": {\"staff_key\": \"teacher_19\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602201\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161290\"}, \"teacher_20\": {\"staff_key\": \"teacher_20\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602301\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161297\"}, \"teacher_21\": {\"staff_key\": \"teacher_21\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602401\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161305\"}, \"teacher_22\": {\"staff_key\": \"teacher_22\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602501\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161312\"}, \"teacher_23\": {\"staff_key\": \"teacher_23\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602601\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161319\"}, \"teacher_24\": {\"staff_key\": \"teacher_24\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602701\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161328\"}, \"teacher_25\": {\"staff_key\": \"teacher_25\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602801\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161335\"}, \"teacher_26\": {\"staff_key\": \"teacher_26\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2602901\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161346\"}, \"teacher_27\": {\"staff_key\": \"teacher_27\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603001\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161353\"}, \"teacher_28\": {\"staff_key\": \"teacher_28\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603101\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161360\"}, \"teacher_29\": {\"staff_key\": \"teacher_29\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 59700.0, \"total_deductions\": 8225.0, \"net_salary\": 51475.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603201\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161366\"}, \"driver_2\": {\"staff_key\": \"driver_2\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 31700.0, \"total_deductions\": 4425.0, \"net_salary\": 27275.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603401\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161374\"}, \"driver_3\": {\"staff_key\": \"driver_3\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 31700.0, \"total_deductions\": 4425.0, \"net_salary\": 27275.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603501\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161381\"}, \"driver_4\": {\"staff_key\": \"driver_4\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 31700.0, \"total_deductions\": 4425.0, \"net_salary\": 27275.0, \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603601\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T11:12:01.161387\"}, \"teacher_32\": {\"staff_key\": \"teacher_32\", \"month\": \"November\", \"year\": 2026, \"gross_salary\": 77250.0, \"total_deductions\": 10662.5, \"net_salary\": 66587.5, \"payment_mode\": \"Bank Transfer (NEFT)\", \"payment_date\": \"2026-11-18\", \"reference_no\": \"SAL2603344\", \"remarks\": \"Batch monthly payroll disbursement\", \"status\": \"Paid\", \"paid_at\": \"2026-11-18T12:12:44.779796\"}}'),(55,'salary_custom_structures','{\"teacher_1\": {\"basic_pay\": 5000.0, \"hra\": 9000.0, \"da\": 6750.0, \"special_allowance\": 3500.0, \"gross_salary\": 24250.0, \"pf\": 5400.0, \"tax_tds\": 3250.0, \"professional_tax\": 200.0, \"total_deductions\": 8850.0, \"net_salary\": 15400.0, \"bank_name\": \"State Bank of India\", \"account_number\": \"\\u2022\\u2022\\u2022\\u2022\\u2022\\u2022\\u2022\\u20229988\", \"ifsc_code\": \"SBIN0001423\", \"pan_number\": \"ABCDE9988F\"}}'),(68,'fee_audit_logs','[{\"timestamp\": \"2026-11-20T21:23:46.925799\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 38, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-20T21:28:37.523958\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 39, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-20T21:28:37.645180\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 40, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-20T21:28:37.759478\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 41, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-20T21:28:37.776765\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 42, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-20T21:28:37.785834\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 41, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-20T21:28:37.908281\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 43, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-20T21:29:04.981784\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 44, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-20T21:29:05.097830\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 45, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-20T21:29:05.217641\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 46, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-20T21:29:05.242158\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 47, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-20T21:29:05.254322\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 46, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-20T21:29:05.379170\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 48, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-20T21:29:22.849729\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 49, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-20T21:29:22.965837\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 50, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-20T21:29:23.080882\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 51, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-20T21:29:23.105256\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 52, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-20T21:29:23.116881\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 51, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-20T21:29:23.236732\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 53, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-20T21:29:44.659329\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 54, \"details\": {\"student_id\": 10082, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-11\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-20\"}}, {\"timestamp\": \"2026-11-20T21:29:44.672840\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 55, \"details\": {\"student_id\": 10082, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-11\", \"amount_paid\": 60.0, \"previously_paid\": 100.0, \"total_paid_installment\": 160.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-11-20\"}}, {\"timestamp\": \"2026-11-20T21:31:23.836256\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 56, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-20T21:31:23.958214\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 57, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-20T21:31:24.072913\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 58, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-20T21:31:24.091368\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 59, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-20T21:31:24.100304\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 58, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-20T21:31:24.229255\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 60, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-21T14:26:18.878317\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 61, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-21T14:26:19.001559\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 62, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-21T14:26:19.121593\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 63, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-21T14:26:19.145073\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 64, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T14:26:19.154498\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 63, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-21T14:26:19.271013\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 65, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-21T14:27:22.006853\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 66, \"details\": {\"student_id\": 999902, \"fee_type\": \"Lab Fee P4\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-10\"}}, {\"timestamp\": \"2026-11-21T14:27:22.024124\", \"actor\": \"test_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 26, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Lab Fee P4\", \"note\": \"Fee head deactivated with active historical payment references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T14:27:22.049330\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"Tuition Monthly P4\", \"period\": \"2026-04\", \"waived\": true, \"reason\": \"Medical emergency approved by principal\"}}, {\"timestamp\": \"2026-11-21T14:27:22.058583\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 67, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-04\", \"amount_paid\": 200.0, \"previously_paid\": 0, \"total_paid_installment\": 200.0, \"installment_due\": 200.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:27:22.068832\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 68, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 250.0, \"remaining_balance\": 150.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:27:22.179460\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 69, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 150.0, \"previously_paid\": 100.0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:27:22.247629\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 70, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-06\", \"amount_paid\": 250.0, \"previously_paid\": 0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-06-02\"}}, {\"timestamp\": \"2026-11-21T14:27:22.254583\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"Scholarship recipient\"}}, {\"timestamp\": \"2026-11-21T14:27:22.263321\", \"actor\": \"test_admin\", \"action\": \"UNWAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": false, \"reason\": null}}, {\"timestamp\": \"2026-11-21T14:27:33.528199\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 71, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-21T14:27:33.648028\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 72, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-21T14:27:33.768648\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 73, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-21T14:27:33.787191\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 74, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T14:27:33.801558\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 73, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-21T14:27:33.924935\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 75, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-21T14:44:15.704559\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 76, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-21T14:44:15.826835\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 77, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-21T14:44:15.942919\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 78, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-21T14:44:15.962978\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 79, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T14:44:15.972602\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 78, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-21T14:44:16.093461\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 80, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-21T14:44:21.470960\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 81, \"details\": {\"student_id\": 999902, \"fee_type\": \"Lab Fee P4\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-10\"}}, {\"timestamp\": \"2026-11-21T14:44:21.493292\", \"actor\": \"test_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 26, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Lab Fee P4\", \"note\": \"Fee head deactivated with active historical payment references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T14:44:21.509834\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"Tuition Monthly P4\", \"period\": \"2026-04\", \"waived\": true, \"reason\": \"Medical emergency approved by principal\"}}, {\"timestamp\": \"2026-11-21T14:44:21.517521\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 82, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-04\", \"amount_paid\": 200.0, \"previously_paid\": 0, \"total_paid_installment\": 200.0, \"installment_due\": 200.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:44:21.525647\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 83, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 250.0, \"remaining_balance\": 150.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:44:21.639922\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 84, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 150.0, \"previously_paid\": 100.0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T14:44:21.652587\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 85, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-06\", \"amount_paid\": 250.0, \"previously_paid\": 0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-06-02\"}}, {\"timestamp\": \"2026-11-21T14:44:21.660018\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"Scholarship recipient\"}}, {\"timestamp\": \"2026-11-21T14:44:21.670072\", \"actor\": \"test_admin\", \"action\": \"UNWAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": false, \"reason\": null}}, {\"timestamp\": \"2026-11-21T15:06:28.460147\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 86, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:06:55.338302\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 87, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:06:55.346866\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:07:30.806084\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 88, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:07:30.817773\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:07:43.383639\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 89, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:07:43.391228\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:07:43.458968\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 90, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"previously_paid\": 0, \"total_paid_installment\": 300.0, \"installment_due\": 300.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-10\"}}, {\"timestamp\": \"2026-11-21T15:07:43.465647\", \"actor\": \"sec_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 90, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"reason\": \"Mistaken charge test\"}}, {\"timestamp\": \"2026-11-21T15:07:43.473205\", \"actor\": \"sec_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 26, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Sports Fee P6\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T15:08:11.223839\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 91, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:08:11.232400\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:08:11.294345\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 92, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"previously_paid\": 0, \"total_paid_installment\": 300.0, \"installment_due\": 300.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-10\"}}, {\"timestamp\": \"2026-11-21T15:08:11.302363\", \"actor\": \"sec_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 92, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"reason\": \"Mistaken charge test\"}}, {\"timestamp\": \"2026-11-21T15:08:11.311287\", \"actor\": \"sec_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 27, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Sports Fee P6\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T15:08:11.344824\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 93, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T15:08:30.988782\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 94, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:08:30.997163\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:08:31.056126\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 95, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"previously_paid\": 0, \"total_paid_installment\": 300.0, \"installment_due\": 300.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-10\"}}, {\"timestamp\": \"2026-11-21T15:08:31.061990\", \"actor\": \"sec_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 95, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"reason\": \"Mistaken charge test\"}}, {\"timestamp\": \"2026-11-21T15:08:31.067754\", \"actor\": \"sec_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 28, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Sports Fee P6\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T15:08:31.097139\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 96, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 10.0, \"previously_paid\": 0, \"total_paid_installment\": 10.0, \"installment_due\": 100.0, \"remaining_balance\": 90.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T15:08:51.859556\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 97, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-02\"}}, {\"timestamp\": \"2026-11-21T15:08:51.870614\", \"actor\": \"sec_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999903, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"P6 waiver test\"}}, {\"timestamp\": \"2026-11-21T15:08:51.915063\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 98, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"previously_paid\": 0, \"total_paid_installment\": 300.0, \"installment_due\": 300.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-10\"}}, {\"timestamp\": \"2026-11-21T15:08:51.918918\", \"actor\": \"sec_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 98, \"details\": {\"student_id\": 999903, \"fee_type\": \"Sports Fee P6\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 300.0, \"reason\": \"Mistaken charge test\"}}, {\"timestamp\": \"2026-11-21T15:08:51.925005\", \"actor\": \"sec_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 29, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Sports Fee P6\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T15:08:51.959185\", \"actor\": \"sec_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 99, \"details\": {\"student_id\": 999903, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 10.0, \"previously_paid\": 0, \"total_paid_installment\": 10.0, \"installment_due\": 100.0, \"remaining_balance\": 90.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T15:09:08.645939\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 100, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 40.0, \"previously_paid\": 0, \"total_paid_installment\": 40.0, \"installment_due\": 100.0, \"remaining_balance\": 60.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-05\"}}, {\"timestamp\": \"2026-11-21T15:09:08.765796\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 101, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 35.0, \"previously_paid\": 40.0, \"total_paid_installment\": 75.0, \"installment_due\": 100.0, \"remaining_balance\": 25.0, \"status\": \"Partial\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-04-12\"}}, {\"timestamp\": \"2026-11-21T15:09:08.880668\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 102, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-04-20\"}}, {\"timestamp\": \"2026-11-21T15:09:08.899193\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 103, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 50.0, \"previously_paid\": 0, \"total_paid_installment\": 50.0, \"installment_due\": 100.0, \"remaining_balance\": 50.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-02\"}}, {\"timestamp\": \"2026-11-21T15:09:08.909803\", \"actor\": \"test_admin\", \"action\": \"REVERSE_TRANSACTION\", \"entity_id\": 102, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"reason\": \"Entered by mistake - bank cheque bounced\"}}, {\"timestamp\": \"2026-11-21T15:09:09.028014\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 104, \"details\": {\"student_id\": 999901, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 25.0, \"previously_paid\": 75.0, \"total_paid_installment\": 100.0, \"installment_due\": 100.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-04-25\"}}, {\"timestamp\": \"2026-11-21T15:09:14.830897\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 105, \"details\": {\"student_id\": 999902, \"fee_type\": \"Lab Fee P4\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-05-10\"}}, {\"timestamp\": \"2026-11-21T15:09:14.851530\", \"actor\": \"test_admin\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 30, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Lab Fee P4\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-11-21T15:09:14.872574\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"Tuition Monthly P4\", \"period\": \"2026-04\", \"waived\": true, \"reason\": \"Medical emergency approved by principal\"}}, {\"timestamp\": \"2026-11-21T15:09:14.883995\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 106, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-04\", \"amount_paid\": 200.0, \"previously_paid\": 0, \"total_paid_installment\": 200.0, \"installment_due\": 200.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T15:09:14.898835\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 107, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 250.0, \"remaining_balance\": 150.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T15:09:15.010694\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 108, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-05\", \"amount_paid\": 150.0, \"previously_paid\": 100.0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T15:09:15.025273\", \"actor\": \"test_admin\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 109, \"details\": {\"student_id\": 999902, \"fee_type\": \"Tuition Monthly P4\", \"fee_period\": \"2026-06\", \"amount_paid\": 250.0, \"previously_paid\": 0, \"total_paid_installment\": 250.0, \"installment_due\": 250.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-06-02\"}}, {\"timestamp\": \"2026-11-21T15:09:15.036270\", \"actor\": \"test_admin\", \"action\": \"WAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": true, \"reason\": \"Scholarship recipient\"}}, {\"timestamp\": \"2026-11-21T15:09:15.048542\", \"actor\": \"test_admin\", \"action\": \"UNWAIVE_FINE\", \"entity_id\": 999902, \"details\": {\"academic_year\": \"2026-2027\", \"fee_type\": \"*\", \"period\": \"ALL\", \"waived\": false, \"reason\": null}}, {\"timestamp\": \"2026-11-21T16:52:58.251208\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 110, \"details\": {\"student_id\": 10083, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-04\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Online\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T16:53:15.086039\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 111, \"details\": {\"student_id\": 10083, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-05\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"UPI\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T16:53:23.046688\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 112, \"details\": {\"student_id\": 10083, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-06\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T17:15:04.046639\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 113, \"details\": {\"student_id\": 10083, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-07\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T17:17:29.881816\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 114, \"details\": {\"student_id\": 10083, \"fee_type\": \"Monthly\", \"fee_period\": \"2026-08\", \"amount_paid\": 500.0, \"previously_paid\": 0, \"total_paid_installment\": 500.0, \"installment_due\": 500.0, \"remaining_balance\": 0.0, \"status\": \"Paid\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-11-21T19:20:07.625994\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"RECORD_PAYMENT\", \"entity_id\": 115, \"details\": {\"student_id\": 10083, \"fee_type\": \"Term fee\", \"fee_period\": \"ALL:2026-2027\", \"amount_paid\": 100.0, \"previously_paid\": 0, \"total_paid_installment\": 100.0, \"installment_due\": 200.0, \"remaining_balance\": 100.0, \"status\": \"Partial\", \"payment_mode\": \"Cash\", \"payment_date\": \"2026-11-21\"}}, {\"timestamp\": \"2026-12-02T15:03:24.331011\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 14, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Monthly\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-12-02T15:03:26.821504\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 16, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"Term fee\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-12-02T15:03:29.282102\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"DEACTIVATE_FEE_HEAD\", \"entity_id\": 15, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"1st Term\", \"note\": \"Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts.\"}}, {\"timestamp\": \"2026-12-02T15:03:30.935967\", \"actor\": \"admin@abcpublic.edu\", \"action\": \"DELETE_FEE_HEAD\", \"entity_id\": 19, \"details\": {\"academic_year\": \"2026-2027\", \"name\": \"exam\", \"note\": \"Fee head and unused fee structure deleted.\"}}]'),(204,'staff_directory_types','{\"9934\": \"non_teaching\", \"9935\": \"non_teaching\", \"9936\": \"non_teaching\"}'),(207,'non_teaching_staff_profiles','{\"9936\": {\"blank_fields\": [\"date_of_birth\", \"category\", \"blood_group\", \"house_no\", \"street\", \"city\", \"state\", \"pincode\", \"joining_no\", \"aadhar_no\", \"qualification\", \"cl\"], \"department\": \"Transport\"}}');
/*!40000 ALTER TABLE `school_settings` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student_address`
--

DROP TABLE IF EXISTS `student_address`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student_address`
--

LOCK TABLES `student_address` WRITE;
/*!40000 ALTER TABLE `student_address` DISABLE KEYS */;
/*!40000 ALTER TABLE `student_address` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student_details`
--

DROP TABLE IF EXISTS `student_details`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `student_details` (
  `student_id` int NOT NULL AUTO_INCREMENT,
  `full_name` varchar(60) NOT NULL,
  `date_of_birth` date NOT NULL,
  `gender` enum('Male','Female','Other') NOT NULL,
  `category` enum('General','EWS','OBC','SC','ST','Others') NOT NULL,
  `blood_group` enum('A+','A-','B+','B-','AB+','AB-','O+','O-') NOT NULL,
  PRIMARY KEY (`student_id`)
) ENGINE=InnoDB AUTO_INCREMENT=999910 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student_details`
--

LOCK TABLES `student_details` WRITE;
/*!40000 ALTER TABLE `student_details` DISABLE KEYS */;
/*!40000 ALTER TABLE `student_details` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student_parent_details`
--

DROP TABLE IF EXISTS `student_parent_details`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student_parent_details`
--

LOCK TABLES `student_parent_details` WRITE;
/*!40000 ALTER TABLE `student_parent_details` DISABLE KEYS */;
/*!40000 ALTER TABLE `student_parent_details` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student_personal_details`
--

DROP TABLE IF EXISTS `student_personal_details`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student_personal_details`
--

LOCK TABLES `student_personal_details` WRITE;
/*!40000 ALTER TABLE `student_personal_details` DISABLE KEYS */;
/*!40000 ALTER TABLE `student_personal_details` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student_personal_details_backup`
--

DROP TABLE IF EXISTS `student_personal_details_backup`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student_personal_details_backup`
--

LOCK TABLES `student_personal_details_backup` WRITE;
/*!40000 ALTER TABLE `student_personal_details_backup` DISABLE KEYS */;
INSERT INTO `student_personal_details_backup` VALUES (10082,'2026-10-15','DEMO2026-0001','7001','300000000001','DEMO-PEN-0001','NO','KIDSCARE','A'),(10083,'2026-10-15','DEMO2026-0002','7002','300000000002','DEMO-PEN-0002','NO','KIDSCARE','B'),(10084,'2026-10-15','DEMO2026-0003','7003','300000000003','DEMO-PEN-0003','NO','KIDSCARE','C'),(10085,'2026-10-15','DEMO2026-0004','7004','300000000004','DEMO-PEN-0004','NO','KIDSCARE','D'),(10086,'2026-10-15','DEMO2026-0005','7005','300000000005','DEMO-PEN-0005','NO','NUR','A'),(10087,'2026-10-15','DEMO2026-0006','7006','300000000006','DEMO-PEN-0006','NO','NUR','B'),(10088,'2026-10-15','DEMO2026-0007','7007','300000000007','DEMO-PEN-0007','NO','NUR','C'),(10089,'2026-10-15','DEMO2026-0008','7008','300000000008','DEMO-PEN-0008','NO','NUR','D'),(10090,'2026-10-15','DEMO2026-0009','7009','300000000009','DEMO-PEN-0009','NO','LKG','A'),(10091,'2026-10-15','DEMO2026-0010','7010','300000000010','DEMO-PEN-0010','NO','LKG','B'),(10092,'2026-10-15','DEMO2026-0011','7011','300000000011','DEMO-PEN-0011','NO','LKG','C'),(10093,'2026-10-15','DEMO2026-0012','7012','300000000012','DEMO-PEN-0012','NO','LKG','D'),(10094,'2026-10-15','DEMO2026-0013','7013','300000000013','DEMO-PEN-0013','NO','UKG','A'),(10095,'2026-10-15','DEMO2026-0014','7014','300000000014','DEMO-PEN-0014','NO','UKG','B'),(10096,'2026-10-15','DEMO2026-0015','7015','300000000015','DEMO-PEN-0015','NO','UKG','C'),(10100,'2026-10-15','DEMO2026-0019','7019','300000000019','DEMO-PEN-0019','NO','1','C'),(10101,'2026-10-15','DEMO2026-0020','7020','300000000020','DEMO-PEN-0020','NO','1','D'),(10102,'2026-10-15','DEMO2026-0021','7021','300000000021','DEMO-PEN-0021','NO','2','A'),(10103,'2026-10-15','DEMO2026-0022','7022','300000000022','DEMO-PEN-0022','NO','2','B'),(10104,'2026-10-15','DEMO2026-0023','7023','300000000023','DEMO-PEN-0023','NO','2','C'),(10105,'2026-10-15','DEMO2026-0024','7024','300000000024','DEMO-PEN-0024','NO','2','D'),(10106,'2026-10-15','DEMO2026-0025','7025','300000000025','DEMO-PEN-0025','NO','3','A'),(10107,'2026-10-15','DEMO2026-0026','7026','300000000026','DEMO-PEN-0026','NO','3','B'),(10108,'2026-10-15','DEMO2026-0027','7027','300000000027','DEMO-PEN-0027','NO','3','C'),(10109,'2026-10-15','DEMO2026-0028','7028','300000000028','DEMO-PEN-0028','NO','3','D'),(10110,'2026-10-15','DEMO2026-0029','7029','300000000029','DEMO-PEN-0029','NO','4','A'),(10111,'2026-10-15','DEMO2026-0030','7030','300000000030','DEMO-PEN-0030','NO','4','B'),(10112,'2026-10-15','DEMO2026-0031','7031','300000000031','DEMO-PEN-0031','NO','4','C'),(10113,'2026-10-15','DEMO2026-0032','7032','300000000032','DEMO-PEN-0032','NO','4','D'),(10114,'2026-10-15','DEMO2026-0033','7033','300000000033','DEMO-PEN-0033','NO','5','A'),(10115,'2026-10-15','DEMO2026-0034','7034','300000000034','DEMO-PEN-0034','NO','5','B'),(10116,'2026-10-15','DEMO2026-0035','7035','300000000035','DEMO-PEN-0035','NO','5','C'),(10117,'2026-10-15','DEMO2026-0036','7036','300000000036','DEMO-PEN-0036','NO','5','D'),(10118,'2026-10-15','DEMO2026-0037','7037','300000000037','DEMO-PEN-0037','NO','6','A'),(10119,'2026-10-15','DEMO2026-0038','7038','300000000038','DEMO-PEN-0038','NO','6','B'),(10120,'2026-10-15','DEMO2026-0039','7039','300000000039','DEMO-PEN-0039','NO','6','C'),(10121,'2026-10-15','DEMO2026-0040','7040','300000000040','DEMO-PEN-0040','NO','6','D'),(10122,'2026-10-15','DEMO2026-0041','7041','300000000041','DEMO-PEN-0041','NO','7','A'),(10123,'2026-10-15','DEMO2026-0042','7042','300000000042','DEMO-PEN-0042','NO','7','B'),(10124,'2026-10-15','DEMO2026-0043','7043','300000000043','DEMO-PEN-0043','NO','7','C'),(10125,'2026-10-15','DEMO2026-0044','7044','300000000044','DEMO-PEN-0044','NO','7','D'),(10126,'2026-10-15','DEMO2026-0045','7045','300000000045','DEMO-PEN-0045','NO','8','A'),(10127,'2026-10-15','DEMO2026-0046','7046','300000000046','DEMO-PEN-0046','NO','8','B'),(10128,'2026-10-15','DEMO2026-0047','7047','300000000047','DEMO-PEN-0047','NO','8','C'),(10129,'2026-10-15','DEMO2026-0048','7048','300000000048','DEMO-PEN-0048','NO','8','D'),(10130,'2026-10-15','DEMO2026-0049','7049','300000000049','DEMO-PEN-0049','NO','9','A'),(10131,'2026-10-15','DEMO2026-0050','7050','300000000050','DEMO-PEN-0050','NO','9','B'),(10132,'2026-10-15','DEMO2026-0051','7051','300000000051','DEMO-PEN-0051','NO','9','C'),(10133,'2026-10-15','DEMO2026-0052','7052','300000000052','DEMO-PEN-0052','NO','9','D'),(10134,'2026-10-15','DEMO2026-0053','7053','300000000053','DEMO-PEN-0053','NO','10','A'),(10135,'2026-10-15','DEMO2026-0054','7054','300000000054','DEMO-PEN-0054','NO','10','B'),(10136,'2026-10-15','DEMO2026-0055','7055','300000000055','DEMO-PEN-0055','NO','10','C'),(10137,'2026-10-15','DEMO2026-0056','7056','300000000056','DEMO-PEN-0056','NO','10','D'),(10138,'2026-10-15','DEMO2026-0057','7057','300000000057','DEMO-PEN-0057','NO','11','A'),(10139,'2026-10-15','DEMO2026-0058','7058','300000000058','DEMO-PEN-0058','NO','11','B'),(10140,'2026-10-15','DEMO2026-0059','7059','300000000059','DEMO-PEN-0059','NO','11','C'),(10141,'2026-10-15','DEMO2026-0060','7060','300000000060','DEMO-PEN-0060','NO','11','D'),(10142,'2026-10-15','DEMO2026-0061','7061','300000000061','DEMO-PEN-0061','NO','12','A'),(10143,'2026-10-15','DEMO2026-0062','7062','300000000062','DEMO-PEN-0062','NO','12','B'),(10144,'2026-10-15','DEMO2026-0063','7063','300000000063','DEMO-PEN-0063','NO','12','C'),(10145,'2026-10-15','DEMO2026-0064','7064','300000000064','DEMO-PEN-0064','NO','12','D'),(10212,'2026-10-23','863872','6873','765763847646','64645755','YES','7','B'),(10214,'2026-11-11','judges','6744','8762378462','724726489','YES',NULL,NULL),(10230,'2026-11-19','DEMO2026-0016','7016','300000000016','DEMO-PEN-0016','NO','UKG','D'),(10231,'2026-11-19','DEMO2026-0017','7017','300000000017','DEMO-PEN-0017','NO','1','A'),(10232,'2026-11-19','DEMO2026-0018','7018','300000000018','DEMO-PEN-0018','NO','1','B'),(999904,'2026-12-01','se3','3535','353466324242','3765273','YES','KIDSCARE','A');
/*!40000 ALTER TABLE `student_personal_details_backup` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `subjects`
--

DROP TABLE IF EXISTS `subjects`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `subjects`
--

LOCK TABLES `subjects` WRITE;
/*!40000 ALTER TABLE `subjects` DISABLE KEYS */;
INSERT INTO `subjects` VALUES (1,'Mathematics','mathematics','MATH',NULL,1,'2026-11-30 15:34:08','2026-11-30 15:34:08'),(2,'Science','science','SCIE',NULL,1,'2026-11-30 15:56:43','2026-11-30 15:56:43');
/*!40000 ALTER TABLE `subjects` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `subjects_legacy`
--

DROP TABLE IF EXISTS `subjects_legacy`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `subjects_legacy` (
  `subject_id` int NOT NULL AUTO_INCREMENT,
  `subject_name` varchar(100) NOT NULL,
  `subject_code` varchar(20) NOT NULL,
  `class_name` varchar(20) NOT NULL,
  `description` varchar(255) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`subject_id`),
  UNIQUE KEY `uq_subject_code` (`subject_code`)
) ENGINE=InnoDB AUTO_INCREMENT=34 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `subjects_legacy`
--

LOCK TABLES `subjects_legacy` WRITE;
/*!40000 ALTER TABLE `subjects_legacy` DISABLE KEYS */;
/*!40000 ALTER TABLE `subjects_legacy` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teacher_address`
--

DROP TABLE IF EXISTS `teacher_address`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teacher_address`
--

LOCK TABLES `teacher_address` WRITE;
/*!40000 ALTER TABLE `teacher_address` DISABLE KEYS */;
INSERT INTO `teacher_address` VALUES (1,'24','MG Road','Ahmedabad','Gujarat','380001'),(5,'00','Vadodara','Vadodara','Gujarat','846004'),(6,'00','vadodara','vadodara','Gujarat','123456'),(10,'H-10','Demo Street 10','Ahmedabad','Gujarat','380001'),(11,'H-11','Demo Street 11','Jaipur','Rajasthan','302001'),(12,'H-12','Demo Street 12','Lucknow','Uttar Pradesh','226001'),(13,'H-13','Demo Street 13','Pune','Maharashtra','411001'),(14,'H-14','Demo Street 14','Surat','Gujarat','395003'),(15,'H-15','Demo Street 15','Indore','Madhya Pradesh','452001'),(16,'H-16','Demo Street 16','Delhi','Delhi','110001'),(17,'H-17','Demo Street 17','Kolkata','West Bengal','700001'),(18,'H-18','Demo Street 18','Bhopal','Madhya Pradesh','462001'),(19,'H-19','Demo Street 19','Nagpur','Maharashtra','440001'),(20,'H-20','Demo Street 20','Mumbai','Maharashtra','400001'),(21,'H-21','Demo Street 21','Chennai','Tamil Nadu','600001'),(22,'H-22','Demo Street 22','Patna','Bihar','800001'),(23,'H-23','Demo Street 23','Kochi','Kerala','682001'),(24,'H-24','Demo Street 24','Hyderabad','Telangana','500001'),(25,'H-25','Demo Street 25','Kanpur','Uttar Pradesh','208001'),(26,'H-26','Demo Street 26','Ranchi','Jharkhand','834001'),(27,'H-27','Demo Street 27','Amritsar','Punjab','143001'),(28,'H-28','Demo Street 28','Raipur','Chhattisgarh','492001'),(29,'H-29','Demo Street 29','Bhubaneswar','Odisha','751001'),(32,'','Staff Enclave','New Delhi','State','110001'),(9934,'12','Staff Colony','New Delhi','State','110001'),(9935,'12','Main Campus Road','City','State','110001'),(9936,NULL,'','','','000000');
/*!40000 ALTER TABLE `teacher_address` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teacher_attendance`
--

DROP TABLE IF EXISTS `teacher_attendance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  UNIQUE KEY `uq_teacher_attendance_date` (`teacher_id`,`date`)
) ENGINE=InnoDB AUTO_INCREMENT=101 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teacher_attendance`
--

LOCK TABLES `teacher_attendance` WRITE;
/*!40000 ALTER TABLE `teacher_attendance` DISABLE KEYS */;
INSERT INTO `teacher_attendance` VALUES (1,1,'Rahul Sharma','Mathematics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(2,5,'Divyanshu Singh','Employee','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(3,6,'Ayush Sinha','Employee','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(4,10,'Aarav Sharma','Mathematics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(5,11,'Priya Verma','English Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(6,12,'Rahul Singh','Physics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(7,13,'Neha Gupta','Chemistry Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(8,14,'Vikram Patel','Hindi Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(9,15,'Ananya Joshi','Biology Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(10,16,'Rohan Mehta','Computer Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(11,17,'Sneha Das','Social Science Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(12,18,'Karan Yadav','Science Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(13,19,'Pooja Mishra','Hindi Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(14,20,'Amit Kumar','Accountancy Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(15,21,'Kavita Rao','History Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(16,22,'Sandeep Jain','Mathematics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(17,23,'Meera Nair','Geography Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(18,24,'Arjun Reddy','Physics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(19,25,'Isha Kapoor','English Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(20,26,'Manish Thakur','Physical Education Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(21,27,'Ritu Chawla','Computer Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(22,28,'Deepak Soni','Sanskrit Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(23,29,'Nisha Roy','Economics Teacher','2026-10-16','Present','09:00','16:00','2026-10-16 12:00:39'),(24,1,'Rahul Sharma','Mathematics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(25,5,'Divyanshu Singh','Employee','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(26,6,'Ayush Sinha','Employee','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(27,10,'Aarav Sharma','Mathematics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(28,11,'Priya Verma','English Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(29,12,'Rahul Singh','Physics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(30,13,'Neha Gupta','Chemistry Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(31,14,'Vikram Patel','Hindi Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(32,15,'Ananya Joshi','Biology Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(33,16,'Rohan Mehta','Computer Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(34,17,'Sneha Das','Social Science Teacher','2026-10-17','Absent','09:00','16:00','2026-10-17 18:12:50'),(35,18,'Karan Yadav','Science Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(36,19,'Pooja Mishra','Hindi Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(37,20,'Amit Kumar','Accountancy Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(38,21,'Kavita Rao','History Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(39,22,'Sandeep Jain','Mathematics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(40,23,'Meera Nair','Geography Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(41,24,'Arjun Reddy','Physics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(42,25,'Isha Kapoor','English Teacher','2026-10-17','Absent','09:00','16:00','2026-10-17 18:12:50'),(43,26,'Manish Thakur','Physical Education Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(44,27,'Ritu Chawla','Computer Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(45,28,'Deepak Soni','Sanskrit Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(46,29,'Nisha Roy','Economics Teacher','2026-10-17','Present','09:00','16:00','2026-10-17 18:12:50'),(47,1,'Rahul Sharma','Mathematics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(48,5,'Divyanshu Singh','Employee','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(49,6,'Ayush Sinha','Employee','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(50,10,'Aarav Sharma','Mathematics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(51,11,'Priya Verma','English Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(52,12,'Rahul Singh','Physics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(53,13,'Neha Gupta','Chemistry Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(54,14,'Vikram Patel','Hindi Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(55,15,'Ananya Joshi','Biology Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(56,16,'Rohan Mehta','Computer Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(57,17,'Sneha Das','Social Science Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(58,18,'Karan Yadav','Science Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(59,19,'Pooja Mishra','Hindi Teacher','2026-10-18','Absent','09:00','16:00','2026-10-18 00:44:22'),(60,20,'Amit Kumar','Accountancy Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(61,21,'Kavita Rao','History Teacher','2026-10-18','Absent','09:00','16:00','2026-10-18 00:44:22'),(62,22,'Sandeep Jain','Mathematics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(63,23,'Meera Nair','Geography Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(64,24,'Arjun Reddy','Physics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(65,25,'Isha Kapoor','English Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(66,26,'Manish Thakur','Physical Education Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(67,27,'Ritu Chawla','Computer Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(68,28,'Deepak Soni','Sanskrit Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(69,29,'Nisha Roy','Economics Teacher','2026-10-18','Present','09:00','16:00','2026-10-18 00:44:22'),(70,1,'Rahul Sharma','Mathematics Teacher','2026-11-15','Absent','09:00','16:00','2026-11-14 21:44:11'),(71,6,'Ayush Sinha','Employee','2026-11-15','Absent','09:00','16:00','2026-11-14 21:44:11'),(72,12,'Rahul Singh','Physics Teacher','2026-11-15','Present','09:00','16:00','2026-11-14 21:44:11'),(73,15,'Ananya Joshi','Biology Teacher','2026-11-15','Present','09:00','16:00','2026-11-14 21:44:11'),(74,16,'Rohan Mehta','Computer Teacher','2026-11-15','Absent','09:00','16:00','2026-11-14 21:44:11'),(75,17,'Sneha Das','Social Science Teacher','2026-11-15','Absent','09:00','16:00','2026-11-14 21:44:11'),(76,19,'Pooja Mishra','Hindi Teacher','2026-11-15','Present','09:00','16:00','2026-11-14 21:44:11'),(77,22,'Sandeep Jain','Mathematics Teacher','2026-11-15','Present','09:00','16:00','2026-11-14 21:44:11'),(78,1,'Rahul Sharma','Mathematics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(79,5,'Divyanshu Singh','Employee','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(80,6,'Ayush Sinha','Employee','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(81,10,'Aarav Sharma','Mathematics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(82,11,'Priya Verma','English Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(83,12,'Rahul Singh','Physics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(84,13,'Neha Gupta','Chemistry Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(85,14,'Vikram Patel','Hindi Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(86,15,'Ananya Joshi','Biology Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(87,16,'Rohan Mehta','Computer Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(88,17,'Sneha Das','Social Science Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(89,18,'Karan Yadav','Science Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(90,19,'Pooja Mishra','Hindi Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(91,20,'Amit Kumar','Accountancy Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(92,21,'Kavita Rao','History Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(93,22,'Sandeep Jain','Mathematics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(94,23,'Meera Nair','Geography Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(95,24,'Arjun Reddy','Physics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(96,25,'Isha Kapoor','English Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(97,26,'Manish Thakur','Physical Education Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(98,27,'Ritu Chawla','Computer Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(99,28,'Deepak Soni','Sanskrit Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42'),(100,29,'Nisha Roy','Economics Teacher','2026-11-17','Present','09:00','16:00','2026-11-17 04:17:42');
/*!40000 ALTER TABLE `teacher_attendance` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teacher_details`
--

DROP TABLE IF EXISTS `teacher_details`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=9937 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teacher_details`
--

LOCK TABLES `teacher_details` WRITE;
/*!40000 ALTER TABLE `teacher_details` DISABLE KEYS */;
INSERT INTO `teacher_details` VALUES (1,'Rahul Sharma','1995-06-15','Male','General','B+','9876543210','rahul.sharma@example.com'),(5,'Divyanshu Singh','2007-09-24','Male','General','O+','1236576773','divyanshu@gmail.com'),(6,'Ayush Sinha','2006-03-09','Male','General','B+','2345678976','ayush@gmail.com'),(10,'Aarav Sharma','1985-04-12','Male','General','B+','9000000010','teacher10@example.com'),(11,'Priya Verma','1988-07-23','Female','OBC','O+','9000000011','teacher11@example.com'),(12,'Rahul Singh','1982-01-15','Male','General','A+','9000000012','teacher12@example.com'),(13,'Neha Gupta','1990-11-08','Female','EWS','B-','9000000013','teacher13@example.com'),(14,'Vikram Patel','1984-06-19','Male','OBC','AB+','9000000014','teacher14@example.com'),(15,'Ananya Joshi','1992-03-27','Female','General','A-','9000000015','teacher15@example.com'),(16,'Rohan Mehta','1987-09-04','Male','SC','O+','9000000016','teacher16@example.com'),(17,'Sneha Das','1989-12-17','Female','General','B+','9000000017','teacher17@example.com'),(18,'Karan Yadav','1983-02-21','Male','ST','O-','9000000018','teacher18@example.com'),(19,'Pooja Mishra','1991-05-30','Female','OBC','AB-','9000000019','teacher19@example.com'),(20,'Amit Kumar','1986-08-14','Male','General','A+','9000000020','teacher20@example.com'),(21,'Kavita Rao','1988-10-06','Female','EWS','B+','9000000021','teacher21@example.com'),(22,'Sandeep Jain','1981-04-25','Male','General','O+','9000000022','teacher22@example.com'),(23,'Meera Nair','1993-01-11','Female','SC','A-','9000000023','teacher23@example.com'),(24,'Arjun Reddy','1985-07-02','Male','OBC','B-','9000000024','teacher24@example.com'),(25,'Isha Kapoor','1990-09-18','Female','General','AB+','9000000025','teacher25@example.com'),(26,'Manish Thakur','1984-12-09','Male','EWS','A+','9000000026','teacher26@example.com'),(27,'Ritu Chawla','1987-06-13','Female','OBC','O-','9000000027','teacher27@example.com'),(28,'Deepak Soni','1982-03-05','Male','General','B+','9000000028','teacher28@example.com'),(29,'Nisha Roy','1991-11-22','Female','Others','A-','9000000029','teacher29@example.com'),(32,'Kavita Singhal','1992-01-01','Female','General','B+','9811223344','kavita.singhal@abcpublic.edu'),(9934,'kjdsfijs','1992-01-01','Female','General','B+','1234567890','sdfjbjefb@gmail.com'),(9935,'jhvuy','1992-01-01','Male','General','B+','7534737473','jdfghs@gmail.com'),(9936,'dddddddddd','1992-01-01','Female','General','B+','9999999999','hdf@gmgh.bom');
/*!40000 ALTER TABLE `teacher_details` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teacher_personal_details`
--

DROP TABLE IF EXISTS `teacher_personal_details`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teacher_personal_details`
--

LOCK TABLES `teacher_personal_details` WRITE;
/*!40000 ALTER TABLE `teacher_personal_details` DISABLE KEYS */;
INSERT INTO `teacher_personal_details` VALUES (1,'2026-06-01','J-102','123456789012','M.Sc','Mathematics Teacher',10),(5,'2026-09-29','01','123412341234','12th','Employee',12),(6,'2026-09-29','02','123454567897','B.tech','Employee',19),(10,'2015-06-10','DEMO-JOIN-010','900000000010','M.Sc','Mathematics Teacher',12),(11,'2017-07-01','DEMO-JOIN-011','900000000011','M.A','English Teacher',12),(12,'2013-04-15','DEMO-JOIN-012','900000000012','M.Sc','Physics Teacher',12),(13,'2018-08-20','DEMO-JOIN-013','900000000013','M.Sc','Chemistry Teacher',12),(14,'2016-06-05','DEMO-JOIN-014','900000000014','B.Ed','Hindi Teacher',12),(15,'2019-07-10','DEMO-JOIN-015','900000000015','M.Sc','Biology Teacher',12),(16,'2014-05-12','DEMO-JOIN-016','900000000016','B.Tech','Computer Teacher',12),(17,'2020-06-18','DEMO-JOIN-017','900000000017','M.A','Social Science Teacher',122),(18,'2012-04-02','DEMO-JOIN-018','900000000018','M.Sc','Science Teacher',12),(19,'2016-09-01','DEMO-JOIN-019','900000000019','M.A','Hindi Teacher',12),(20,'2015-07-15','DEMO-JOIN-020','900000000020','M.Com','Accountancy Teacher',12),(21,'2018-04-09','DEMO-JOIN-021','900000000021','M.A','History Teacher',12),(22,'2011-06-01','DEMO-JOIN-022','900000000022','M.Sc','Mathematics Teacher',12),(23,'2021-07-12','DEMO-JOIN-023','900000000023','M.A','Geography Teacher',123),(24,'2014-08-04','DEMO-JOIN-024','900000000024','M.Sc','Physics Teacher',12),(25,'2019-06-17','DEMO-JOIN-025','900000000025','M.A','English Teacher',12),(26,'2013-07-08','DEMO-JOIN-026','900000000026','B.Ed','Physical Education Teacher',12),(27,'2017-05-22','DEMO-JOIN-027','900000000027','M.Sc','Computer Teacher',12),(28,'2012-06-11','DEMO-JOIN-028','900000000028','M.A','Sanskrit Teacher',12),(29,'2020-08-03','DEMO-JOIN-029','900000000029','M.Com','Economics Teacher',12),(32,'2026-11-18','NT0032','888800325678','M.Com, CA Inter','Senior Finance Officer',12),(9934,'2026-11-29','NT9934','888899345678','Graduate','jbjkbk',12),(9935,'2000-12-12','NT9935','888899355678','Graduate','Office Manager',12),(9936,'2000-12-12',NULL,'000000009936','','Office Assistant',0);
/*!40000 ALTER TABLE `teacher_personal_details` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `timetable`
--

DROP TABLE IF EXISTS `timetable`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=31 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `timetable`
--

LOCK TABLES `timetable` WRITE;
/*!40000 ALTER TABLE `timetable` DISABLE KEYS */;
INSERT INTO `timetable` VALUES (2,'10','A','Monday',2,'Science','Neha Gupta','09:15:00','10:00:00','2026-10-15 11:13:20'),(3,'10','A','Monday',3,'English Literature','Priya Verma','10:15:00','11:00:00','2026-10-15 11:13:20'),(4,'10','A','Monday',4,'Social Studies','Vikram Patel','11:00:00','11:45:00','2026-10-15 11:13:20'),(5,'10','A','Monday',5,'Computer Science','Rohan Mehta','12:15:00','01:00:00','2026-10-15 11:13:20'),(6,'10','A','Monday',6,'Hindi','Vikram Patel','01:00:00','01:45:00','2026-10-15 11:13:20'),(7,'10','A','Tuesday',1,'Mathematics','Rahul Sharma','08:30:00','09:15:00','2026-10-15 11:13:20'),(8,'10','A','Tuesday',2,'Science','Neha Gupta','09:15:00','10:00:00','2026-10-15 11:13:20'),(9,'10','A','Tuesday',3,'English Literature','Priya Verma','10:15:00','11:00:00','2026-10-15 11:13:20'),(10,'10','A','Tuesday',4,'Social Studies','Vikram Patel','11:00:00','11:45:00','2026-10-15 11:13:20'),(11,'10','A','Tuesday',5,'Computer Science','Rohan Mehta','12:15:00','01:00:00','2026-10-15 11:13:20'),(12,'10','A','Tuesday',6,'Hindi','Vikram Patel','01:00:00','01:45:00','2026-10-15 11:13:20'),(13,'10','A','Wednesday',1,'Mathematics','Rahul Sharma','08:30:00','09:15:00','2026-10-15 11:13:20'),(14,'10','A','Wednesday',2,'Science','Neha Gupta','09:15:00','10:00:00','2026-10-15 11:13:20'),(15,'10','A','Wednesday',3,'English Literature','Priya Verma','10:15:00','11:00:00','2026-10-15 11:13:20'),(16,'10','A','Wednesday',4,'Social Studies','Vikram Patel','11:00:00','11:45:00','2026-10-15 11:13:20'),(17,'10','A','Wednesday',5,'Computer Science','Rohan Mehta','12:15:00','01:00:00','2026-10-15 11:13:20'),(18,'10','A','Wednesday',6,'Hindi','Vikram Patel','01:00:00','01:45:00','2026-10-15 11:13:20'),(19,'10','A','Thursday',1,'Mathematics','Rahul Sharma','08:30:00','09:15:00','2026-10-15 11:13:20'),(20,'10','A','Thursday',2,'Science','Neha Gupta','09:15:00','10:00:00','2026-10-15 11:13:20'),(21,'10','A','Thursday',3,'English Literature','Priya Verma','10:15:00','11:00:00','2026-10-15 11:13:20'),(22,'10','A','Thursday',4,'Social Studies','Vikram Patel','11:00:00','11:45:00','2026-10-15 11:13:20'),(23,'10','A','Thursday',5,'Computer Science','Rohan Mehta','12:15:00','01:00:00','2026-10-15 11:13:20'),(24,'10','A','Thursday',6,'Hindi','Vikram Patel','01:00:00','01:45:00','2026-10-15 11:13:20'),(25,'10','A','Friday',1,'Mathematics','Rahul Sharma','08:30:00','09:15:00','2026-10-15 11:13:20'),(26,'10','A','Friday',2,'Science','Neha Gupta','09:15:00','10:00:00','2026-10-15 11:13:20'),(27,'10','A','Friday',3,'English Literature','Priya Verma','10:15:00','11:00:00','2026-10-15 11:13:20'),(28,'10','A','Friday',4,'Social Studies','Vikram Patel','11:00:00','11:45:00','2026-10-15 11:13:20'),(29,'10','A','Friday',5,'Computer Science','Rohan Mehta','12:15:00','01:00:00','2026-10-15 11:13:20'),(30,'10','A','Friday',6,'Hindi','Vikram Patel','01:00:00','01:45:00','2026-10-15 11:13:20');
/*!40000 ALTER TABLE `timetable` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `transport_drivers`
--

DROP TABLE IF EXISTS `transport_drivers`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=9945 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `transport_drivers`
--

LOCK TABLES `transport_drivers` WRITE;
/*!40000 ALTER TABLE `transport_drivers` DISABLE KEYS */;
INSERT INTO `transport_drivers` VALUES (1,'Ramesh Sharma','+91 98765 43210','DL-1420110012345',1,'Active','2026-10-16 13:52:29'),(2,'Suresh Verma','+91 98111 22334','DL-0420120045678',2,'Active','2026-10-16 13:52:29'),(3,'Mohan Singh','+91 97222 33445','DL-0620150098765',3,'On Route','2026-10-16 13:52:29'),(4,'Rajesh Gupta','+91 98333 44556','DL-1020180054321',NULL,'On Leave','2026-10-16 13:52:29');
/*!40000 ALTER TABLE `transport_drivers` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `transport_students`
--

DROP TABLE IF EXISTS `transport_students`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
  CONSTRAINT `fk_student_transport_vehicle` FOREIGN KEY (`vehicle_id`) REFERENCES `transport_vehicles` (`vehicle_id`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `transport_students`
--

LOCK TABLES `transport_students` WRITE;
/*!40000 ALTER TABLE `transport_students` DISABLE KEYS */;
INSERT INTO `transport_students` VALUES (4,10082,'Route 01 - North Campus','Sector 14 Main Gate',1,'+91 98765 11001','2026-10-16 13:54:15'),(5,10083,'Route 02 - South City','Metro Station Pillar 42',2,'+91 98765 11002','2026-10-16 13:54:15'),(6,10084,'Route 03 - East Extension','Green Park Circle',3,'+91 98765 11003','2026-10-16 13:54:15'),(7,10085,'Route 01 - North Campus','Rose Garden Crossing',1,'+91 98765 11004','2026-10-16 13:54:15');
/*!40000 ALTER TABLE `transport_students` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `transport_vehicles`
--

DROP TABLE IF EXISTS `transport_vehicles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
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
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `transport_vehicles`
--

LOCK TABLES `transport_vehicles` WRITE;
/*!40000 ALTER TABLE `transport_vehicles` DISABLE KEYS */;
INSERT INTO `transport_vehicles` VALUES (1,'DL 01 AB 1001','Bus','Tata Starbus 50S',50,'Route 01 - North Campus','2027-03-31','Active','2026-10-16 13:52:29'),(2,'DL 01 AB 1002','Bus','Ashok Leyland Sunshine',45,'Route 02 - South City','2026-12-15','Active','2026-10-16 13:52:29'),(3,'DL 01 AB 1003','Mini Bus','Eicher Starline 32',32,'Route 03 - East Extension','2027-01-20','Active','2026-10-16 13:52:29'),(4,'DL 01 AB 1004','Van','Force Traveller 18',18,'Route 04 - West Heights','2026-11-30','Maintenance','2026-10-16 13:52:29');
/*!40000 ALTER TABLE `transport_vehicles` ENABLE KEYS */;
UNLOCK TABLES;
SET @@SESSION.SQL_LOG_BIN = @MYSQLDUMP_TEMP_LOG_BIN;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-02 15:56:50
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
  CONSTRAINT `fk_fee_receipt_source` FOREIGN KEY (`payment_id`) REFERENCES `fee_payments` (`payment_id`),
  CONSTRAINT `fk_fee_source_student` FOREIGN KEY (`student_id`) REFERENCES `student_details` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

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
  CONSTRAINT `fk_fee_allocation_source` FOREIGN KEY (`payment_id`) REFERENCES `fee_receipt_sources` (`payment_id`),
  CONSTRAINT `fk_fee_allocation_obligation` FOREIGN KEY (`obligation_id`) REFERENCES `fee_obligations` (`obligation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- A21 staff identity upgrade
-- Apply once to a backed-up schema with writers paused. Resolve unidentified legacy
-- employees and duplicate payroll keys before running. DDL commits independently.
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
  CONSTRAINT `fk_staff_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `teacher_details` (`teacher_id`) ON DELETE CASCADE,
  CONSTRAINT `fk_staff_driver` FOREIGN KEY (`driver_id`) REFERENCES `transport_drivers` (`driver_id`) ON DELETE CASCADE,
  CONSTRAINT `ck_staff_source` CHECK ((teacher_id IS NULL OR driver_id IS NULL) AND (driver_id IS NULL OR category='non_teaching'))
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

START TRANSACTION;
-- A missing explicit classification deliberately fails the NOT NULL check.
INSERT INTO staff_employees(staff_key, category, teacher_id)
SELECT CONCAT('teacher_',t.teacher_id),
 CASE JSON_UNQUOTE(JSON_EXTRACT(s.setting_value,CONCAT('$."',t.teacher_id,'"')))
 WHEN 'teaching' THEN 'teaching' WHEN 'non_teaching' THEN 'non_teaching' END,t.teacher_id
FROM teacher_details t LEFT JOIN school_settings s ON s.setting_key='staff_directory_types';

INSERT INTO staff_employees(staff_key,category,driver_id)
SELECT CONCAT('driver_',driver_id),'non_teaching',driver_id FROM transport_drivers;

INSERT INTO staff_employees(staff_key,category,profile)
SELECT j.staff_key,IF(j.teaching=1,'teaching','non_teaching'),JSON_EXTRACT(s.setting_value,CONCAT('$[',j.ord-1,']'))
FROM school_settings s JOIN JSON_TABLE(
 IF(s.setting_key='salary_custom_staff',s.setting_value,'[]'),'$[*]'
 COLUMNS(ord FOR ORDINALITY, staff_key VARCHAR(50) PATH '$.staff_key' ERROR ON EMPTY,
 teaching INT PATH '$.is_teaching' DEFAULT '0' ON EMPTY)) j
WHERE s.setting_key='salary_custom_staff';
COMMIT;

ALTER TABLE salary_payments ADD CONSTRAINT fk_salary_payment_employee FOREIGN KEY (staff_key) REFERENCES staff_employees(staff_key) ON DELETE RESTRICT;
ALTER TABLE salary_staff_components ADD CONSTRAINT fk_salary_component_employee FOREIGN KEY (staff_key) REFERENCES staff_employees(staff_key) ON DELETE RESTRICT;
ALTER TABLE salary_staff_payment_profiles ADD CONSTRAINT fk_salary_profile_employee FOREIGN KEY (staff_key) REFERENCES staff_employees(staff_key) ON DELETE RESTRICT;
