-- Run this script as MySQL root to create the dedicated databases and least-privileged app user.
-- Replace 'CHANGE_ME_STRONG_APP_PASSWORD' with your chosen password matching apps/api/.env

CREATE DATABASE IF NOT EXISTS interview_prep_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS interview_prep_test_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'interview_prep_app'@'127.0.0.1' IDENTIFIED BY 'sudeep27';
CREATE USER IF NOT EXISTS 'interview_prep_app'@'localhost' IDENTIFIED BY 'sudeep27';

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES
ON interview_prep_db.* TO 'interview_prep_app'@'127.0.0.1';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES
ON interview_prep_db.* TO 'interview_prep_app'@'localhost';

GRANT ALL PRIVILEGES ON interview_prep_test_db.* TO 'interview_prep_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON interview_prep_test_db.* TO 'interview_prep_app'@'localhost';

FLUSH PRIVILEGES;
