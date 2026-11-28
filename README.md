# Mini Hospital Management System

A privacy-focused hospital record management application built with **Python**, **Streamlit**, and **SQLite**. The project demonstrates how core information security principles—specifically the **Confidentiality, Integrity, and Availability (CIA) Triad** and selected **GDPR** safeguards—can be integrated into a healthcare workflow.

> **Disclaimer:** This application is an academic prototype built to demonstrate security concepts. It is not a certified or legally compliant medical records system and should not be used with real patient data in production.

---

## Features

### Confidentiality & Privacy Protection
* **Authentication & Session Security:** Salted `PBKDF2-HMAC-SHA256` password hashing, failed login tracking, temporary account lockouts, and inactivity-based session timeouts.
* **Encryption at Rest:** Sensitive fields (patient names, contact numbers, and diagnoses) are encrypted in SQLite using **Fernet** symmetric encryption.
* **Anonymization & Masking:** Replaces patient names with pseudonymous IDs (e.g., `ANON_0001`) and masks contact numbers to show only the final four digits, with administrator-triggered regeneration.
* **Role-Based Access Control (RBAC):**
  * **Administrator:** Full access to patient records, data management, anonymization controls, system status, and audit logs.
  * **Doctor:** Read-only access to anonymized records with masked identifiers/contacts and hidden diagnoses.
  * **Receptionist:** Can create and update patient records without viewing names, contact details, or diagnoses (limited to restricted fields and consent status).

### Integrity & Accountability
* **Activity Logging:** Captures authentication events, record views/edits, anonymization runs, and administrative actions with usernames, roles, timestamps, and event details.
* **SHA-256 Hash-Chained Audit Log:** Links each audit entry to the previous entry's hash and restricts modification/deletion at the database level so tampering is detectable via integrity verification.
* **Integrity Audit Dashboard:** Restricted to administrators to inspect recorded activity and verify hash-chain consistency.

### Availability & Reliability
* **Persistent Storage & Health Checks:** Uses SQLite with database connectivity checks, structured exception handling, and an uptime/system status view.
* **Backup & Recovery:** Administrators can export patient records and audit logs to CSV files.

---

## Project Structure

```text
├── app.py               # Main Streamlit application
├── requirements.txt     # Python dependencies
├── .gitignore           # Ignored files (venv, local databases, keys, exports)
├── LICENSE              # Repository license (MIT)
└── README.md            # Project documentation
