# Mini Hospital Management System (MediSecure)

A privacy-focused hospital record management application built with **Python**, **Streamlit**, and **SQLite**. The project demonstrates how core information security principles, specifically the **Confidentiality, Integrity, and Availability (CIA) Triad** and selected **GDPR** safeguards, can be integrated into a healthcare workflow.

> **Disclaimer:** This application is an academic prototype built to demonstrate security concepts. It is not a certified or legally compliant medical records system and must not be used with real patient data in production.

---

## Live Demo

| | Link |
|---|---|
| **Live App** | [https://medisecure.streamlit.app/](https://medisecure.streamlit.app/) |
| **Demo Video** | [Watch the walkthrough](https://drive.google.com/file/d/1L8wQy2HMKLNgbFtOEY3ve0IXkyPLpulP/view?usp=drive_link) |

The app is deployed on Streamlit Community Cloud. Log in with one of the [demo accounts](#demo-accounts) below.

> **Please use fake data only.** The live demo is public, so never enter real patient or personal information. Data on the hosted version is temporary and may be reset at any time (see [Deployment](#deployment-on-streamlit-community-cloud)).

---

## Table of Contents

1. [Live Demo](#live-demo)
2. [Features](#features)
3. [Roles and Permissions](#roles-and-permissions)
4. [Tech Stack](#tech-stack)
5. [Project Structure](#project-structure)
6. [Getting Started](#getting-started)
7. [Demo Accounts](#demo-accounts)
8. [How to Use the App](#how-to-use-the-app)
9. [Configuration](#configuration)
10. [Deployment on Streamlit Community Cloud](#deployment-on-streamlit-community-cloud)
11. [Generated Files](#generated-files)
12. [Troubleshooting](#troubleshooting)
13. [Known Limitations](#known-limitations)
14. [License](#license)

---

## Features

### Confidentiality and Privacy Protection

- **Authentication and Session Security:** Salted `PBKDF2-HMAC-SHA256` password hashing (200,000 iterations), failed login tracking, temporary account lockouts, and inactivity-based session timeouts.
- **Encryption at Rest:** Sensitive fields (patient names, contact numbers, and diagnoses) are encrypted in SQLite using Fernet symmetric encryption.
- **Anonymization and Masking:** Replaces patient names with pseudonymous IDs (e.g., `ANON_0001`) and masks contact numbers to show only the final four digits (e.g., `XXX-XXX-4567`), with administrator-triggered regeneration.
- **Role-Based Access Control (RBAC):** Three roles with different levels of access (see [Roles and Permissions](#roles-and-permissions)).
- **GDPR-Oriented Safeguards:** A privacy notice must be accepted at login, patient consent is required before registration and is recorded with a timestamp, and the audit log stores record IDs rather than personal data.

### Integrity and Accountability

- **Activity Logging:** Captures authentication events, record views and edits, anonymization runs, exports, and administrative actions with usernames, roles, timestamps, and event details.
- **SHA-256 Hash-Chained Audit Log:** Links each audit entry to the previous entry's hash. Database triggers block modification and deletion of hashed log rows, so tampering is detectable through integrity verification.
- **Integrity Audit Dashboard:** Restricted to administrators to inspect recorded activity (with filters) and verify hash-chain consistency.
- **Input Validation:** Patient names, phone numbers, and diagnoses are validated in code before they reach the database. A database trigger also restricts users to the three valid roles.

### Availability and Reliability

- **Persistent Storage and Health Checks:** Uses SQLite with database connectivity checks (`PRAGMA integrity_check`), structured exception handling, and an uptime/system status view.
- **Backup and Recovery:** Administrators can export patient records and audit logs to CSV files.
- **Automatic Schema Upgrades:** Older databases are upgraded on start-up by adding any missing columns.

### User Interface

- Light and dark themes (the choice is kept across logout and login).
- Role-specific navigation with icons, and a footer showing uptime, last export time, and database status.

---

## Roles and Permissions

| Capability | Administrator | Doctor | Receptionist |
|---|:---:|:---:|:---:|
| View decrypted patient records | Yes | No | No |
| View anonymized records (pseudonym + masked contact) | Yes | Yes | No |
| View diagnoses | Yes | No (shown as `REDACTED`) | No |
| Add patients | Yes | No | Yes |
| Update patients | Yes | No | Yes (existing details hidden; all fields must be re-entered) |
| View record IDs, dates, and consent status | Yes | No | Yes |
| Run anonymization | Yes | No | No |
| View integrity audit log | Yes | No | No |
| Export CSV (patients and audit log) | Yes | No | No |
| View system status and run health checks | Yes | No | No |

---

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python 3.9 or newer |
| Web framework | Streamlit 1.37 or newer |
| Database | SQLite (built into Python) |
| Encryption | `cryptography` (Fernet) |
| Data tables | `pandas` |
| Hashing | `hashlib` (PBKDF2-HMAC-SHA256 and SHA-256) |

---

## Project Structure

```
├── app.py               # Main Streamlit application
├── requirements.txt     # Python dependencies
├── .gitignore           # Ignored files (venv, local databases, keys, exports)
├── LICENSE              # Repository license (MIT)
└── README.md            # Project documentation
```

The following files are created automatically the first time the app runs (see [Generated Files](#generated-files)): `hospital.db`, `secret.key`, and `last_sync.txt`.

---

## Getting Started

### 1. Prerequisites

- **Python 3.9 or newer.** Check with:

  ```bash
  python --version
  ```

  (On some systems the command is `python3`.)

- **pip**, which is included with Python.
- **Git** (optional, only needed to clone the repository).

### 2. Get the Code

Clone the repository (replace the URL with your own):

```bash
git clone <your-repository-url>
cd <your-repository-folder>
```

Or download the project as a ZIP file, extract it, and open a terminal in the extracted folder.

### 3. Create a Virtual Environment (recommended)

A virtual environment keeps the project's packages separate from the rest of your system.

**Windows (Command Prompt or PowerShell):**

```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
```

When it is active, your terminal prompt shows `(venv)`.

### 4. Install Dependencies

Make sure `requirements.txt` contains:

```
streamlit>=1.37
cryptography
pandas
```

Then install:

```bash
pip install -r requirements.txt
```

### 5. Run the Application

```bash
streamlit run app.py
```

Streamlit starts a local server and opens the app in your browser, normally at:

```
http://localhost:8501
```

If the browser does not open automatically, copy that address into your browser manually. To stop the app, press `Ctrl + C` in the terminal.

### First Run

On the first launch the app automatically:

1. Generates the encryption key (`secret.key`).
2. Creates the SQLite database (`hospital.db`) with the `users`, `patients`, and `logs` tables.
3. Installs the database triggers that protect the audit log.
4. Creates the three demo accounts listed below.

No manual database setup is needed.

---

## Demo Accounts

| Role | Username | Password |
|---|---|---|
| Administrator | `admin` | `admin123` |
| Doctor | `Dr. Bob` | `doc123` |
| Receptionist | `Alice_recep` | `rec123` |

These are demonstration credentials only. Change them before any use beyond a classroom demo.

---

## How to Use the App

1. **Log in.** Enter a username and password, tick the privacy notice checkbox, and click **Login**.
2. **Administrator**
   - *Dashboard:* totals, audit chain status, recent activity, searchable decrypted records, and the **Anonymize Data** button.
   - *Patient Management:* add and update patients.
   - *Integrity Audit Log:* integrity check result plus a filterable list of every logged action.
   - *Data Backup & Export:* generate and download the patient CSV and audit log CSV.
   - *System Status:* database health, record counts, uptime, and last export time.
3. **Doctor:** a read-only dashboard showing anonymized IDs, masked contacts, and redacted diagnoses.
4. **Receptionist:** a dashboard with record IDs, dates, and consent status, plus Patient Management to add or correct records.
5. **Log out** with the button in the sidebar. The theme switch is also in the sidebar.

### Suggested Demo Walkthrough

1. Log in as `Alice_recep` and add a patient (for example `Ayesha Khan`, `+92 300 1234567`) with consent ticked.
2. Log out and log in as `Dr. Bob`: notice the name is replaced by `ANON_0001`, the contact is masked, and the diagnosis is hidden.
3. Log in as `admin`: view the decrypted record, run **Anonymize Data**, then open **Integrity Audit Log** and confirm the check passes.
4. Test lockout: enter a wrong password 5 times for one account and observe the lockout message.
5. Test tamper detection: see [Testing the Audit Log](#testing-the-audit-log) below.

### Testing the Audit Log

The audit table blocks updates and deletes at database level, so a tamper attempt requires dropping the trigger first. To demonstrate detection, with the app stopped, run in a terminal:

```bash
sqlite3 hospital.db
```

```sql
DROP TRIGGER logs_block_update;
UPDATE logs SET details = 'edited' WHERE log_id = 1;
.quit
```

Restart the app. The administrator dashboard and the **Integrity Audit Log** page will report a broken chain. Delete `hospital.db` afterwards to return to a clean state.

---

## Configuration

These constants are near the top of `app.py`:

| Setting | Default | Purpose |
|---|---|---|
| `DB_NAME` | `hospital.db` | SQLite database file |
| `KEY_FILE` | `secret.key` | Fernet encryption key file |
| `LAST_SYNC_FILE` | `last_sync.txt` | Stores the last export time |
| `PASSWORD_ITERATIONS` | `200000` | PBKDF2 iteration count |
| `MAX_FAILED_ATTEMPTS` | `5` | Failed logins before lockout |
| `LOCKOUT_MINUTES` | `5` | Lockout window length |
| `SESSION_TIMEOUT_MINUTES` | `15` | Inactivity time before automatic sign-out |

To change the demo accounts, edit the `DEMO_USERS` list in `app.py` **before the first run**, or delete `hospital.db` to recreate the database.

---

## Deployment on Streamlit Community Cloud

The live demo at [medisecure.streamlit.app](https://medisecure.streamlit.app/) was deployed with [Streamlit Community Cloud](https://streamlit.io/cloud). To deploy your own copy:

1. Push the project to a GitHub repository. Make sure `app.py` and `requirements.txt` are in the repository and that `secret.key` and `hospital.db` are **not** committed (see `.gitignore`).
2. Sign in at [share.streamlit.io](https://share.streamlit.io) with your GitHub account.
3. Click **Create app**, then choose your repository, branch, and set the main file path to `app.py`.
4. Optionally choose a custom subdomain, then click **Deploy**.
5. Streamlit installs the packages from `requirements.txt` and starts the app. Later pushes to the branch redeploy it automatically.

### What to expect on the hosted version

- **Temporary storage:** Community Cloud does not keep local files permanently. When the app restarts, sleeps after inactivity, or is redeployed, `hospital.db`, `secret.key`, and `last_sync.txt` can be wiped. The app then recreates them automatically, so the demo accounts return but any patients and audit entries you added are lost.
- **Wake-up delay:** Inactive apps may go to sleep. If you see a "wake up" screen, click the button and wait a moment.
- **Shared, public instance:** Anyone with the link can reach the login page, and the demo credentials are published in this README. Treat all data as public.
- **HTTPS is provided** by Streamlit Community Cloud, which addresses the plain HTTP limitation of running locally.

For anything beyond a demo, replace the local SQLite file with a managed database and store the encryption key in a secrets manager (for example Streamlit's `st.secrets` or a cloud key service) instead of a file.

---

## Generated Files

| File | Description | Handle with care |
|---|---|---|
| `hospital.db` | SQLite database (encrypted patient fields, users, audit log) | Contains all application data |
| `secret.key` | Fernet key used to encrypt and decrypt patient data | **Back it up. If it is lost, encrypted data cannot be recovered. Never commit it to Git.** |
| `last_sync.txt` | Timestamp of the last CSV export | Harmless |
| Exported CSV files | Downloaded by the administrator | Patient CSV contains **decrypted** personal data; store securely and delete when no longer needed |

Recommended `.gitignore` entries:

```
venv/
__pycache__/
*.db
secret.key
last_sync.txt
*.csv
```

To reset the project completely, stop the app and delete `hospital.db`, `secret.key`, and `last_sync.txt`. Do not delete only `secret.key` while keeping `hospital.db`, because the existing patient records would become unreadable.

---

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| `streamlit: command not found` | The virtual environment is not active, or Streamlit is not installed. Activate the environment and run `pip install -r requirements.txt`. Alternatively run `python -m streamlit run app.py`. |
| `AttributeError: module 'streamlit' has no attribute 'navigation'` (or `dialog`, `Page`) | Streamlit is too old. Run `pip install --upgrade streamlit`. |
| `ModuleNotFoundError: No module named 'cryptography'` | Dependencies are missing. Run `pip install -r requirements.txt`. |
| Patient fields show `[Unable to decrypt]` | `secret.key` does not match the one used to create the data (for example it was deleted and regenerated). Restore the original key or reset the project. |
| `database is locked` | Another process is using the database. Close other connections or tools (such as a SQLite browser) and refresh. |
| Port 8501 is already in use | Run on another port: `streamlit run app.py --server.port 8502`. |
| Locked out after failed logins | Wait for the lockout window (default 5 minutes) or log in with a different account. |
| Patients or logs disappeared on the hosted demo | Expected on Streamlit Community Cloud: local files are temporary and reset when the app restarts or redeploys. Re-add test data as needed. |
| Hosted demo shows a "wake up" screen | The app was asleep after inactivity. Click the button and wait for it to start. |

---

## Known Limitations

This is a teaching prototype. Notable limitations include:

- The encryption key is stored in a file next to the database. A production system would use a key management service or hardware security module.
- Demo accounts use well-known default passwords, and there is no password reset, password policy, or multi-factor authentication.
- Run locally, the app serves plain HTTP. The Streamlit Community Cloud deployment adds HTTPS, but a real deployment would still need a hardened host.
- On Streamlit Community Cloud the SQLite database and key file are stored on temporary disk, so data does not persist across restarts.
- Session state is held in Streamlit's session, not in a server-side session store with token management.
- The database triggers make the audit log tamper-evident, not tamper-proof: someone with direct access to the database file can still alter it, which the hash chain will then reveal.
- Patient CSV exports are decrypted and unprotected once downloaded.
- GDPR coverage is partial (consent, notice, minimization, and logging). There is no data subject access, erasure, or retention workflow.
- SQLite is suited to a single-node prototype, not high-concurrency hospital use.

---

## License

This project is released under the MIT License. See the [LICENSE](LICENSE) file for details.
