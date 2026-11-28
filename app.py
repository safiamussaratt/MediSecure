import streamlit as st
import sqlite3
import hashlib
import hmac
import os
import csv
import io
import json
import time
import re
import html
import base64
import math

import pandas as pd

from datetime import datetime, timedelta
from cryptography.fernet import Fernet


# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="MediSecure | Hospital Management",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "hospital.db"
KEY_FILE = "secret.key"
LAST_SYNC_FILE = "last_sync.txt"

PASSWORD_ITERATIONS = 200000
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# Login protection and session handling.
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 5
SESSION_TIMEOUT_MINUTES = 15

# Session keys that hold generated downloads (cleared on page change / logout).
DOWNLOAD_KEYS = ["_patient_csv", "_audit_csv"]


# =========================================================
# THEME (LIGHT / DARK) AND STYLING
# =========================================================

THEMES = {
    "light": {
        "bg": "#F3F5F9",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#DDE3EC",
        "text": "#0F172A",
        "muted": "#5B6B82",
        "primary": "#1D4ED8",
        "primary_hover": "#1E40AF",
        "primary_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "nav_active_bg": "#E6EEFF",
        "nav_hover_bg": "#EEF2F8",
        "shadow": "0 1px 2px rgba(15, 23, 42, 0.06), 0 1px 3px rgba(15, 23, 42, 0.04)",
        "success_bg": "#E7F6EC", "success_fg": "#14532D", "success_bd": "#9AD7AF",
        "info_bg": "#E8F0FE", "info_fg": "#1E3A8A", "info_bd": "#A9C1F5",
        "warn_bg": "#FFF6DD", "warn_fg": "#6B4A00", "warn_bd": "#EBCB7A",
        "error_bg": "#FDECEC", "error_fg": "#7F1D1D", "error_bd": "#F0A8A8",
        "dot_ok": "#16A34A", "dot_bad": "#DC2626",
        "scheme": "light",
    },
    "dark": {
        "bg": "#0B1220",
        "surface": "#131C2E",
        "surface_alt": "#0F1727",
        "border": "#26334A",
        "text": "#E6EAF2",
        "muted": "#93A1B8",
        "primary": "#3B82F6",
        "primary_hover": "#2F6FDB",
        "primary_text": "#FFFFFF",
        "input_bg": "#0F1727",
        "nav_active_bg": "#1B2A47",
        "nav_hover_bg": "#17233B",
        "shadow": "0 1px 2px rgba(0, 0, 0, 0.5)",
        "success_bg": "#10291C", "success_fg": "#9BE3B4", "success_bd": "#1F5B3A",
        "info_bg": "#10203F", "info_fg": "#A9C6FF", "info_bd": "#25447F",
        "warn_bg": "#2E2410", "warn_fg": "#F3D48A", "warn_bd": "#6B5420",
        "error_bg": "#2F1517", "error_fg": "#F5B1B1", "error_bd": "#6E2A2E",
        "dot_ok": "#34D399", "dot_bad": "#F87171",
        "scheme": "dark",
    },
}


def current_theme_name():
    return "dark" if st.session_state.get("dark_mode", False) else "light"


def current_theme():
    return THEMES[current_theme_name()]


def theme_switch(container, key):
    """Light/dark switch. The choice survives logout and login."""
    label = (
        "Switch to Light"
        if st.session_state.get("dark_mode", False)
        else "Switch to Dark"
    )

    if container.button(label, key=key, use_container_width=True):
        st.session_state["dark_mode"] = not st.session_state.get("dark_mode", False)
        st.rerun()


def logo_data_uri():
    """Wordmark for st.logo, drawn as an inline SVG in the active theme colours."""
    t = current_theme()

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="230" height="44" viewBox="0 0 230 44">'
        f'<rect x="2" y="6" width="32" height="32" rx="9" fill="{t["primary"]}"/>'
        '<path d="M18 13v18M9 22h18" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round"/>'
        '<text x="46" y="29" font-family="Segoe UI, Arial, sans-serif" font-size="21" '
        f'font-weight="700" fill="{t["text"]}">MediSecure</text>'
        '</svg>'
    )

    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def inject_theme_css():
    t = current_theme()

    css = """
    <style>
    :root { color-scheme: %(scheme)s; }

    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: %(bg)s !important;
        color: %(text)s !important;
    }

    .stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
    .stApp button, .stApp input, .stApp textarea, .stApp summary, .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricLabel"] {
        font-family: "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif;
    }

    [data-testid="stHeader"] { background: transparent !important; }
    /* Hide Streamlit chrome, but never the controls that reopen the sidebar. */
    #MainMenu, footer, [data-testid="stStatusWidget"], [data-testid="stMainMenu"],
    [data-testid="stToolbarActions"], .stDeployButton, [data-testid="stAppDeployButton"] { visibility: hidden; }
    [data-testid="stDecoration"] { display: none; }
    [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapseButton"] button,
    [data-testid="stExpandSidebarButton"], [data-testid="stExpandSidebarButton"] button,
    [data-testid="stSidebarCollapsedControl"], [data-testid="stSidebarCollapsedControl"] button {
        visibility: visible !important; display: inline-flex !important; color: %(muted)s !important;
    }

    .block-container { padding-top: 2.4rem !important; padding-bottom: 2rem !important; }

    /* ---------- typography ---------- */
    h1, h2, h3, h4, h5, h6, [data-testid="stHeading"], [data-testid="stHeading"] * { color: %(text)s !important; letter-spacing: -0.01em; }
    h1 { font-size: 1.8rem !important; font-weight: 700 !important; }
    h2, h3 { font-weight: 650 !important; }
    [data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li { color: %(text)s; }
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: %(muted)s !important; }
    hr, [data-testid="stDivider"] hr { border-color: %(border)s !important; background: %(border)s !important; }

    /* ---------- sidebar ---------- */
    [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
        background: %(surface)s !important;
        border-right: 1px solid %(border)s;
    }

    /* native navigation (st.navigation) */
    [data-testid="stSidebarNavLink"] {
        border-radius: 8px; border: 1px solid transparent; margin: 1px 0;
    }
    [data-testid="stSidebarNavLink"], [data-testid="stSidebarNavLink"] * { color: %(text)s !important; }
    [data-testid="stSidebarNavLink"]:hover { background: %(nav_hover_bg)s !important; }
    [data-testid="stSidebarNavLink"][aria-current="page"] {
        background: %(nav_active_bg)s !important; border-color: %(border)s;
    }
    [data-testid="stSidebarNavLink"][aria-current="page"], [data-testid="stSidebarNavLink"][aria-current="page"] * {
        color: %(primary)s !important; font-weight: 650;
    }
    [data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * {
        color: %(muted)s !important; font-size: 0.72rem !important; font-weight: 600 !important;
        letter-spacing: 0.08em; text-transform: uppercase;
    }

    .ms-user-card {
        display: flex; align-items: center; gap: 12px;
        background: %(surface_alt)s; border: 1px solid %(border)s; border-radius: 10px;
        padding: 12px 14px; margin: 6px 0;
    }
    .ms-avatar {
        flex: 0 0 auto; width: 38px; height: 38px; border-radius: 50%%;
        background: %(primary)s; color: %(primary_text)s; font-weight: 700; font-size: 1rem;
        display: flex; align-items: center; justify-content: center;
    }
    .ms-user-name { font-weight: 600; font-size: 0.95rem; color: %(text)s; line-height: 1.2; }
    .ms-role-badge {
        display: inline-block; margin-top: 5px; padding: 2px 10px; border-radius: 999px;
        font-size: 0.7rem; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase;
        background: %(nav_active_bg)s; color: %(primary)s; border: 1px solid %(border)s;
    }

    /* ---------- cards ---------- */
    [data-testid="stMetric"] {
        background: %(surface)s; border: 1px solid %(border)s; border-radius: 12px;
        padding: 16px 18px; box-shadow: %(shadow)s;
    }
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {
        color: %(muted)s !important; font-size: 0.76rem !important;
        text-transform: uppercase; letter-spacing: 0.06em; font-weight: 600;
    }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {
        color: %(text)s !important; font-weight: 700 !important; font-size: 1.65rem !important;
    }

    [data-testid="stExpander"] {
        background: %(surface)s !important; border: 1px solid %(border)s !important;
        border-radius: 10px !important; box-shadow: %(shadow)s; overflow: hidden;
    }
    [data-testid="stExpander"] details { background: transparent !important; border: none !important; border-radius: 0 !important; }
    [data-testid="stExpander"] summary { background: transparent !important; }
    [data-testid="stExpander"] summary:hover { background: %(nav_hover_bg)s !important; }
    [data-testid="stExpander"] summary p { font-weight: 600; color: %(text)s; }
    [data-testid="stExpander"] summary svg, [data-testid="stExpander"] [data-testid="stIconMaterial"] { color: %(muted)s !important; }

    [data-testid="stForm"] {
        background: %(surface)s !important; border: 1px solid %(border)s !important;
        border-radius: 12px !important; padding: 20px !important; box-shadow: %(shadow)s;
    }

    [data-testid="stDataFrame"] {
        border: 1px solid %(border)s; border-radius: 10px; overflow: hidden; box-shadow: %(shadow)s;
    }

    /* dialogs */
    [data-testid="stDialog"] [role="dialog"], div[role="dialog"] {
        background: %(surface)s !important; border: 1px solid %(border)s; border-radius: 14px !important;
    }

    /* ---------- inputs ---------- */
    [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {
        color: %(text)s !important; font-weight: 550; font-size: 0.88rem;
    }

    [data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
    [data-testid="stNumberInputContainer"], [data-testid="stSelectbox"] [role="group"],
    [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
        background: %(input_bg)s !important; background-color: %(input_bg)s !important;
        border: 1px solid %(border)s !important; border-radius: 8px !important;
    }
    [data-testid="stTextInputRootElement"] > div, [data-testid="stTextAreaRootElement"] > div,
    [data-baseweb="input"] > div, [data-baseweb="base-input"] > div { background: transparent !important; }

    .stApp input:not([type="checkbox"]):not([type="radio"]):not([type="file"]), .stApp textarea {
        background: transparent !important; background-color: transparent !important;
        color: %(text)s !important; -webkit-text-fill-color: %(text)s !important; caret-color: %(text)s;
    }
    [data-testid="stSelectbox"] [role="group"] button, [data-baseweb="select"] svg { color: %(muted)s !important; fill: %(muted)s !important; }
    /* only text colour is forced here; backgrounds are left to the control itself */
    [data-baseweb="select"] * { color: %(text)s !important; }

    [data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within,
    [data-testid="stSelectbox"] [role="group"]:focus-within, [data-baseweb="input"]:focus-within,
    [data-baseweb="textarea"]:focus-within, [data-baseweb="select"] > div:focus-within {
        border-color: %(primary)s !important; box-shadow: 0 0 0 1px %(primary)s !important;
    }
    ::placeholder { color: %(muted)s !important; -webkit-text-fill-color: %(muted)s !important; opacity: 1; }

    [data-baseweb="popover"] > div, [data-baseweb="menu"], ul[role="listbox"], [role="listbox"] {
        background: %(surface)s !important; border: 1px solid %(border)s; color: %(text)s !important;
    }
    [role="option"], [role="option"] * { color: %(text)s !important; background: transparent !important; }
    [role="option"]:hover, [role="option"][aria-selected="true"], [role="option"][data-focused="true"] { background: %(nav_active_bg)s !important; }

    /* checkbox (new and older DOM) */
    [data-testid="stCheckbox"] label p, [data-testid="stCheckbox"] label span { color: %(text)s !important; }
    [data-testid="stCheckbox"] label > div:first-of-type, [data-baseweb="checkbox"] > span:first-child {
        border: 1.5px solid %(muted)s !important; background-color: %(input_bg)s !important; border-radius: 4px !important;
    }
    [data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type,
    [data-baseweb="checkbox"] input:checked ~ span:first-child, [data-baseweb="checkbox"][aria-checked="true"] > span:first-child {
        background-color: %(primary)s !important; border-color: %(primary)s !important;
    }

    /* ---------- buttons ---------- */
    .stButton > button, .stDownloadButton > button, button[data-testid^="stBaseButton-secondary"], button[data-testid^="stBaseButton-primary"],
    [data-testid="stFormSubmitButton"] > button {
        background: %(surface)s !important; color: %(text)s !important;
        border: 1px solid %(border)s !important; border-radius: 8px !important;
        font-weight: 600; padding: 0.5rem 1.1rem; box-shadow: %(shadow)s; transition: all 0.15s ease;
    }
    .stButton > button *, .stDownloadButton > button *, button[data-testid^="stBaseButton-secondary"] *, button[data-testid^="stBaseButton-primary"] *,
    [data-testid="stFormSubmitButton"] > button * { color: inherit !important; }

    .stButton > button:hover, .stDownloadButton > button:hover, button[data-testid="stBaseButton-secondary"]:hover {
        border-color: %(primary)s !important; color: %(primary)s !important;
    }

    [data-testid="stFormSubmitButton"] > button, button[data-testid$="FormSubmit"],
    .stButton > button[kind="primary"], button[data-testid="stBaseButton-primary"] {
        background: %(primary)s !important; color: %(primary_text)s !important; border-color: %(primary)s !important;
    }
    [data-testid="stFormSubmitButton"] > button:hover, button[data-testid$="FormSubmit"]:hover,
    .stButton > button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover {
        background: %(primary_hover)s !important; border-color: %(primary_hover)s !important; color: %(primary_text)s !important;
    }
    button[disabled], button:disabled { opacity: 0.55; }
    [data-testid="stSidebar"] .stButton > button, [data-testid="stSidebar"] button[data-testid^="stBaseButton-secondary"], button[data-testid^="stBaseButton-primary"] { box-shadow: none; }

    /* ---------- alerts ---------- */
    [data-testid="stAlert"] { border-radius: 10px; border: 1px solid; }
    [data-testid="stAlert"], [data-testid="stAlertContainer"], [data-testid="stAlert"] * { background-color: transparent !important; color: inherit !important; }
    div[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) {
        background: %(success_bg)s !important; color: %(success_fg)s !important; border-color: %(success_bd)s !important;
    }
    div[data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) {
        background: %(info_bg)s !important; color: %(info_fg)s !important; border-color: %(info_bd)s !important;
    }
    div[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) {
        background: %(warn_bg)s !important; color: %(warn_fg)s !important; border-color: %(warn_bd)s !important;
    }
    div[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) {
        background: %(error_bg)s !important; color: %(error_fg)s !important; border-color: %(error_bd)s !important;
    }

    code, pre, [data-testid="stCode"], .stCode { background: %(surface_alt)s !important; color: %(text)s !important; border: 1px solid %(border)s; border-radius: 6px; }

    /* ---------- login ---------- */
    .ms-logo {
        width: 48px; height: 48px; border-radius: 13px; margin-bottom: 12px;
        background: %(primary)s; color: %(primary_text)s; font-size: 1.5rem; font-weight: 700;
        display: flex; align-items: center; justify-content: center; box-shadow: %(shadow)s;
    }
    .ms-login-title { font-size: 2rem; font-weight: 750; letter-spacing: -0.02em; margin-bottom: 2px; color: %(text)s; }
    .ms-login-sub { color: %(muted)s; margin-bottom: 18px; font-size: 1rem; }
    .ms-page-sub { color: %(muted)s !important; margin-top: -0.4rem; margin-bottom: 1.1rem; font-size: 0.97rem; }

    /* ---------- footer ---------- */
    .ms-footer {
        margin-top: 2.2rem; padding-top: 12px; border-top: 1px solid %(border)s;
        color: %(muted)s; font-size: 0.78rem; display: flex; flex-wrap: wrap; gap: 6px 22px;
    }
    .ms-footer span { color: %(muted)s; }
    .ms-footer b { color: %(text)s; font-weight: 600; }
    .ms-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%%; margin-right: 6px; }
    .ms-dot-ok { background: %(dot_ok)s; }
    .ms-dot-bad { background: %(dot_bad)s; }
    </style>
    """ % t

    st.markdown(css, unsafe_allow_html=True)


def page_header(title, subtitle=None):
    st.title(title)

    if subtitle:
        st.markdown(f'<div class="ms-page-sub">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------
# Flash messages: survive st.rerun() so the user can read them
# ---------------------------------------------------------

def flash(kind, message):
    st.session_state["_flash"] = (kind, message)


def show_flash():
    item = st.session_state.pop("_flash", None)

    if not item:
        return

    kind, message = item

    if kind == "success":
        st.toast(message, icon="✅")
    elif kind == "error":
        st.error(message)
    elif kind == "warning":
        st.warning(message)
    else:
        st.info(message)


def clear_downloads():
    for key in DOWNLOAD_KEYS:
        st.session_state.pop(key, None)


@st.cache_resource
def get_server_start_time():
    """Created once per server process, so uptime is real server uptime."""
    return time.time()


SERVER_START_TIME = get_server_start_time()


# =========================================================
# ENCRYPTION KEY
# =========================================================

def load_or_create_key():
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as file:
            return file.read()

    key = Fernet.generate_key()

    with open(KEY_FILE, "wb") as file:
        file.write(key)

    return key


ENCRYPTION_KEY = load_or_create_key()
fernet = Fernet(ENCRYPTION_KEY)


def encrypt_data(value):
    return fernet.encrypt(str(value).encode()).decode()


def decrypt_data(value):
    if not value:
        return ""

    try:
        return fernet.decrypt(value.encode()).decode()
    except Exception:
        return "[Unable to decrypt]"


# =========================================================
# DATABASE CONNECTION AND INITIALIZATION
# =========================================================

def get_connection():
    connection = sqlite3.connect(DB_NAME, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def ensure_column(cursor, table, column, definition):
    cursor.execute(f"PRAGMA table_info({table})")
    existing_columns = [row["name"] for row in cursor.fetchall()]

    if column not in existing_columns:
        try:
            cursor.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
            )
        except sqlite3.OperationalError as error:
            # Safely tolerate the column being added by another initialization/run.
            if "duplicate column name" not in str(error).lower():
                raise


def init_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'doctor', 'receptionist'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
            encrypted_name TEXT,
            encrypted_contact TEXT,
            encrypted_diagnosis TEXT,
            anonymized_name TEXT,
            anonymized_contact TEXT,
            date_added TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            role TEXT,
            action TEXT,
            timestamp TEXT,
            details TEXT,
            previous_hash TEXT,
            entry_hash TEXT
        )
    """)

    # Ensure existing databases have the required columns.
    ensure_column(cursor, "users", "username", "TEXT")
    ensure_column(cursor, "users", "password", "TEXT")
    ensure_column(cursor, "users", "role", "TEXT")

    ensure_column(cursor, "patients", "encrypted_name", "TEXT")
    ensure_column(cursor, "patients", "encrypted_contact", "TEXT")
    ensure_column(cursor, "patients", "encrypted_diagnosis", "TEXT")
    ensure_column(cursor, "patients", "anonymized_name", "TEXT")
    ensure_column(cursor, "patients", "anonymized_contact", "TEXT")
    ensure_column(cursor, "patients", "date_added", "TEXT")
    ensure_column(cursor, "patients", "consent_status", "TEXT DEFAULT 'Pending'")
    ensure_column(cursor, "patients", "consent_timestamp", "TEXT")

    ensure_column(cursor, "logs", "username", "TEXT")
    ensure_column(cursor, "logs", "role", "TEXT")
    ensure_column(cursor, "logs", "action", "TEXT")
    ensure_column(cursor, "logs", "timestamp", "TEXT")
    ensure_column(cursor, "logs", "details", "TEXT")
    ensure_column(cursor, "logs", "previous_hash", "TEXT")
    ensure_column(cursor, "logs", "entry_hash", "TEXT")

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username
        ON users(username)
    """)

    # INTEGRITY: the audit log is append-only at database level.
    # Rows that already carry a hash can never be edited or deleted
    # (only legacy rows without a hash may be back-filled once).
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS logs_block_update
        BEFORE UPDATE ON logs
        WHEN OLD.entry_hash IS NOT NULL AND OLD.entry_hash != ''
        BEGIN
            SELECT RAISE(ABORT, 'Audit log is append-only: records cannot be modified');
        END
    """)

    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS logs_block_delete
        BEFORE DELETE ON logs
        BEGIN
            SELECT RAISE(ABORT, 'Audit log is append-only: records cannot be deleted');
        END
    """)

    # INTEGRITY: only the three known roles may exist (also for older DBs
    # created before the CHECK constraint was added to the table definition).
    cursor.execute("""
        CREATE TRIGGER IF NOT EXISTS users_role_check_insert
        BEFORE INSERT ON users
        WHEN NEW.role NOT IN ('admin', 'doctor', 'receptionist')
        BEGIN
            SELECT RAISE(ABORT, 'Invalid role');
        END
    """)

    connection.commit()
    connection.close()

    create_default_users()
    backfill_audit_hashes()


# =========================================================
# PASSWORD HASHING
# =========================================================

DEMO_USERS = [
    ("admin", "admin123", "admin"),
    ("Dr. Bob", "doc123", "doctor"),
    ("Alice_recep", "rec123", "receptionist")
]


def hash_password(password):
    salt = os.urandom(16).hex()

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        PASSWORD_ITERATIONS
    )

    return salt + "$" + password_hash.hex()


def verify_password(password, stored_password):
    try:
        salt, expected_hash = stored_password.split("$", 1)

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt.encode(),
            PASSWORD_ITERATIONS
        ).hex()

        return hmac.compare_digest(
            actual_hash,
            expected_hash
        )

    except Exception:
        return False


def create_default_users():
    connection = get_connection()
    cursor = connection.cursor()

    # Rename accounts created by earlier versions to the names in the handout.
    for old_name, new_name in (("doctor", "Dr. Bob"), ("receptionist", "Alice_recep")):
        cursor.execute("SELECT 1 FROM users WHERE username = ?", (new_name,))
        if cursor.fetchone() is None:
            cursor.execute(
                "UPDATE users SET username = ? WHERE username = ?",
                (new_name, old_name)
            )

    for username, password, role in DEMO_USERS:
        cursor.execute(
            "SELECT user_id FROM users WHERE username = ?",
            (username,)
        )

        if cursor.fetchone() is None:
            cursor.execute("""
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
            """, (
                username,
                hash_password(password),
                role
            ))

    connection.commit()
    connection.close()


# =========================================================
# ROLE-BASED ACCESS CONTROL
# =========================================================

def require_role(allowed_roles):
    if "role" not in st.session_state:
        st.error("Please log in first.")
        st.stop()

    if st.session_state.role not in allowed_roles:
        st.error("Access denied. You do not have permission.")
        st.stop()


# =========================================================
# SHA-256 AUDIT LOG HASH CHAIN
# =========================================================

def calculate_log_hash(
    username,
    role,
    action,
    timestamp,
    details,
    previous_hash
):
    log_data = {
        "username": username or "",
        "role": role or "",
        "action": action or "",
        "timestamp": timestamp or "",
        "details": details or "",
        "previous_hash": previous_hash or ""
    }

    serialized_data = json.dumps(
        log_data,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized_data.encode()
    ).hexdigest()


def backfill_audit_hashes():
    """
    Assign hashes to older audit records that do not
    yet have a hash-chain entry.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM logs
        ORDER BY log_id ASC
    """)

    records = cursor.fetchall()
    previous_hash = ""

    for record in records:
        existing_hash = record["entry_hash"]

        if existing_hash:
            previous_hash = existing_hash
            continue

        record_previous_hash = previous_hash

        entry_hash = calculate_log_hash(
            record["username"],
            record["role"],
            record["action"],
            record["timestamp"],
            record["details"],
            record_previous_hash
        )

        cursor.execute("""
            UPDATE logs
            SET previous_hash = ?, entry_hash = ?
            WHERE log_id = ?
        """, (
            record_previous_hash,
            entry_hash,
            record["log_id"]
        ))

        previous_hash = entry_hash

    connection.commit()
    connection.close()


def log_activity(action, details="", username=None, role=None):
    """Append a hash-chained audit entry. username/role default to the signed-in user."""
    username = username or st.session_state.get("username", "system")
    role = role or st.session_state.get("role", "system")

    timestamp = datetime.now().strftime(TIME_FORMAT)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT entry_hash
        FROM logs
        ORDER BY log_id DESC
        LIMIT 1
    """)

    last_record = cursor.fetchone()
    previous_hash = last_record["entry_hash"] if last_record else ""

    entry_hash = calculate_log_hash(
        username,
        role,
        action,
        timestamp,
        details,
        previous_hash
    )

    cursor.execute("""
        INSERT INTO logs (
            username,
            role,
            action,
            timestamp,
            details,
            previous_hash,
            entry_hash
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        username,
        role,
        action,
        timestamp,
        details,
        previous_hash,
        entry_hash
    ))

    connection.commit()
    connection.close()


def log_view(action, details=""):
    """Log a 'view' event once per page visit (not on every Streamlit rerun)."""
    if st.session_state.get("_page_changed", True):
        log_activity(action, details)


def verify_audit_chain():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM logs
        ORDER BY log_id ASC
    """)

    records = cursor.fetchall()
    previous_hash = ""

    for record in records:
        if record["previous_hash"] != previous_hash:
            connection.close()
            return False, f"Previous hash mismatch at log #{record['log_id']}"

        expected_hash = calculate_log_hash(
            record["username"],
            record["role"],
            record["action"],
            record["timestamp"],
            record["details"],
            previous_hash
        )

        if not hmac.compare_digest(
            expected_hash,
            record["entry_hash"] or ""
        ):
            connection.close()
            return False, f"Entry hash mismatch at log #{record['log_id']}"

        previous_hash = record["entry_hash"]

    connection.close()
    return True, "All audit log entries passed verification."


# =========================================================
# AUTHENTICATION, LOCKOUT AND SESSION TIMEOUT
# =========================================================

def authenticate_user(username, password):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM users
        WHERE username = ?
    """, (username,))

    user = cursor.fetchone()
    connection.close()

    if user and verify_password(password, user["password"]):
        return user

    return None


def lockout_remaining(username):
    """
    Seconds left on a login lockout (0 = not locked).

    Derived from the tamper-evident audit log: MAX_FAILED_ATTEMPTS failed logins
    for the same username within LOCKOUT_MINUTES, since its last successful login.
    """
    window_start = (
        datetime.now() - timedelta(minutes=LOCKOUT_MINUTES)
    ).strftime(TIME_FORMAT)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT timestamp
        FROM logs
        WHERE username = ?
          AND action = 'FAILED_LOGIN'
          AND timestamp >= ?
          AND log_id > COALESCE(
              (SELECT MAX(log_id) FROM logs WHERE username = ? AND action = 'LOGIN'),
              0
          )
        ORDER BY log_id DESC
        LIMIT ?
    """, (username, window_start, username, MAX_FAILED_ATTEMPTS))

    rows = cursor.fetchall()
    connection.close()

    if len(rows) < MAX_FAILED_ATTEMPTS:
        return 0

    oldest = datetime.strptime(rows[-1]["timestamp"], TIME_FORMAT)
    unlock_at = oldest + timedelta(minutes=LOCKOUT_MINUTES)

    return max(0, int((unlock_at - datetime.now()).total_seconds()))


def end_session():
    for key in [
        "username",
        "role",
        "logged_in",
        "_current_page",
        "_page_changed",
        "_last_active"
    ] + DOWNLOAD_KEYS:
        st.session_state.pop(key, None)


def enforce_session_timeout():
    """Sign the user out after SESSION_TIMEOUT_MINUTES without interaction."""
    if not st.session_state.get("logged_in", False):
        return

    now = time.time()
    last_active = st.session_state.get("_last_active", now)

    if now - last_active > SESSION_TIMEOUT_MINUTES * 60:
        log_activity(
            "SESSION_TIMEOUT",
            f"Signed out after {SESSION_TIMEOUT_MINUTES} minutes of inactivity"
        )
        end_session()
        flash(
            "warning",
            f"You were signed out after {SESSION_TIMEOUT_MINUTES} minutes of inactivity."
        )
        return

    st.session_state["_last_active"] = now


def login_page():
    show_flash()

    spacer, centre, spacer2 = st.columns([1, 1.5, 1])

    with centre:
        _login_card()


def _login_card():
    top_left, top_right = st.columns([1, 1])

    with top_right:
        theme_switch(st, "theme_switch_login")

    st.markdown(
        '''
        <div class="ms-logo">✚</div>
        <div class="ms-login-title">MediSecure</div>
        <div class="ms-login-sub">Secure Hospital Management System</div>
        ''',
        unsafe_allow_html=True
    )

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        accepted_notice = st.checkbox(
            "I have read and accept the privacy notice below."
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

    st.caption(
        "**Privacy notice (GDPR):** this system processes personal and health "
        "data only for hospital record management. Data is encrypted, access is "
        "restricted by role, and every action is recorded in an audit log."
    )

    if submitted:
        if not accepted_notice:
            st.warning("You must accept the privacy notice to continue.")
            return

        if not username or not password:
            st.warning("Please enter both username and password.")
            return

        clean_username = username.strip()[:64]

        try:
            remaining = lockout_remaining(clean_username)

            if remaining > 0:
                log_activity(
                    "LOGIN_BLOCKED",
                    "Login attempt while the account was locked",
                    username=clean_username,
                    role="unknown"
                )
                st.error(
                    "Too many failed attempts. Try again in "
                    f"{max(1, math.ceil(remaining / 60))} minute(s)."
                )
                return

            user = authenticate_user(clean_username, password)

            if user:
                st.session_state.username = user["username"]
                st.session_state.role = user["role"]
                st.session_state.logged_in = True
                st.session_state["_last_active"] = time.time()

                log_activity("LOGIN", "Successful login; privacy notice acknowledged")
                st.rerun()

            else:
                log_activity(
                    "FAILED_LOGIN",
                    "Invalid login attempt",
                    username=clean_username,
                    role="unknown"
                )

                if lockout_remaining(clean_username) > 0:
                    st.error(
                        "Too many failed attempts. This account is locked for "
                        f"{LOCKOUT_MINUTES} minutes."
                    )
                else:
                    st.error("Invalid username or password.")

        except sqlite3.Error as error:
            st.error(f"Database login error: {error}")


def logout():
    log_activity("LOGOUT", "User logged out")
    end_session()
    st.session_state.pop("_flash", None)
    st.rerun()


# =========================================================
# PATIENT DATA HELPERS
# =========================================================

def generate_anonymized_contact(contact):
    digits = "".join(character for character in contact if character.isdigit())

    if len(digits) >= 4:
        return "XXX-XXX-" + digits[-4:]

    return "XXX-XXX-XXXX"


def get_all_patients():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM patients
        ORDER BY patient_id DESC
    """)

    records = cursor.fetchall()
    connection.close()

    return records


def get_patient(patient_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT *
        FROM patients
        WHERE patient_id = ?
    """, (patient_id,))

    record = cursor.fetchone()
    connection.close()

    return record


def count_added_since(patients, days):
    """Patients added in the last `days` days (0 = today only)."""
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    return sum(
        1 for patient in patients
        if str(patient["date_added"] or "")[:10] >= cutoff
    )


def validate_patient_fields(name, contact, diagnosis):
    """Code-level validation so malformed or oversized data never reaches the DB."""
    name = (name or "").strip()
    contact = (contact or "").strip()
    diagnosis = (diagnosis or "").strip()

    if not name or not contact or not diagnosis:
        raise ValueError("All patient fields are required.")

    if not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{1,59}", name):
        raise ValueError(
            "Name must be 2-60 characters and contain only letters, "
            "spaces, dots, apostrophes or hyphens."
        )

    digit_count = sum(character.isdigit() for character in contact)

    if not re.fullmatch(r"\+?[0-9][0-9 \-]{6,19}", contact) or digit_count < 7:
        raise ValueError(
            "Contact must be a valid phone number (7-15 digits; spaces and hyphens allowed)."
        )

    if len(diagnosis) < 2 or len(diagnosis) > 500:
        raise ValueError("Diagnosis must be between 2 and 500 characters.")


def add_patient(name, contact, diagnosis, consent):
    require_role(["admin", "receptionist"])
    validate_patient_fields(name, contact, diagnosis)
    if not consent:
        raise ValueError("Patient consent is required before registration.")

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO patients (
            encrypted_name,
            encrypted_contact,
            encrypted_diagnosis,
            anonymized_name,
            anonymized_contact,
            date_added,
            consent_status,
            consent_timestamp
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        encrypt_data(name.strip()),
        encrypt_data(contact.strip()),
        encrypt_data(diagnosis.strip()),
        "PENDING",
        generate_anonymized_contact(contact.strip()),
        datetime.now().strftime(TIME_FORMAT),
        "Granted",
        datetime.now().strftime(TIME_FORMAT)
    ))

    patient_id = cursor.lastrowid

    cursor.execute("""
        UPDATE patients
        SET anonymized_name = ?
        WHERE patient_id = ?
    """, (
        f"ANON_{patient_id:04d}",
        patient_id
    ))

    connection.commit()
    connection.close()

    log_activity(
        "PATIENT_ADDED",
        f"Patient record #{patient_id} added"
    )

    return patient_id


def update_patient(patient_id, name, contact, diagnosis):
    require_role(["admin", "receptionist"])
    validate_patient_fields(name, contact, diagnosis)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT patient_id
        FROM patients
        WHERE patient_id = ?
    """, (patient_id,))

    if cursor.fetchone() is None:
        connection.close()
        raise ValueError("Patient record not found.")

    cursor.execute("""
        UPDATE patients
        SET encrypted_name = ?,
            encrypted_contact = ?,
            encrypted_diagnosis = ?,
            anonymized_name = ?,
            anonymized_contact = ?
        WHERE patient_id = ?
    """, (
        encrypt_data(name.strip()),
        encrypt_data(contact.strip()),
        encrypt_data(diagnosis.strip()),
        f"ANON_{patient_id:04d}",
        generate_anonymized_contact(contact.strip()),
        patient_id
    ))

    connection.commit()
    connection.close()

    log_activity(
        "PATIENT_UPDATED",
        f"Patient record #{patient_id} updated"
    )


# =========================================================
# CSV EXPORTS
# =========================================================

def create_patient_csv():
    require_role(["admin"])

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Patient ID",
        "Patient Name",
        "Contact",
        "Diagnosis",
        "Date Added"
    ])

    for patient in get_all_patients():
        writer.writerow([
            patient["patient_id"],
            decrypt_data(patient["encrypted_name"]),
            decrypt_data(patient["encrypted_contact"]),
            decrypt_data(patient["encrypted_diagnosis"]),
            patient["date_added"]
        ])

    log_activity(
        "PATIENT_CSV_EXPORT",
        "Admin generated patient CSV export"
    )

    return output.getvalue()


def create_audit_csv():
    require_role(["admin"])

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT log_id, username, role, action,
               timestamp, details, previous_hash, entry_hash
        FROM logs
        ORDER BY log_id ASC
    """)

    records = cursor.fetchall()
    connection.close()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Log ID",
        "Username",
        "Role",
        "Action",
        "Timestamp",
        "Details",
        "Previous Hash",
        "Entry Hash"
    ])

    for record in records:
        writer.writerow(list(record))

    log_activity(
        "AUDIT_CSV_EXPORT",
        "Admin generated audit log CSV export"
    )

    return output.getvalue()


# =========================================================
# ANONYMIZATION
# =========================================================

def anonymize_all_patients():
    require_role(["admin"])

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT patient_id, encrypted_contact
        FROM patients
    """)

    records = cursor.fetchall()

    for record in records:
        contact = decrypt_data(record["encrypted_contact"])

        cursor.execute("""
            UPDATE patients
            SET anonymized_name = ?,
                anonymized_contact = ?
            WHERE patient_id = ?
        """, (
            f"ANON_{record['patient_id']:04d}",
            generate_anonymized_contact(contact),
            record["patient_id"]
        ))

    connection.commit()
    connection.close()

    log_activity(
        "ANONYMIZATION",
        f"Anonymized identifiers updated for {len(records)} records"
    )

    return len(records)


@st.dialog("Confirm anonymization")
def confirm_anonymization_dialog():
    st.write(
        "This regenerates the anonymized ID (for example ANON_0001) and the "
        "masked contact number (XXX-XXX-1234) for **every** patient record."
    )
    st.caption("The original data stays encrypted and unchanged. This action is logged.")

    cancel_col, confirm_col = st.columns(2)

    if cancel_col.button("Cancel", use_container_width=True):
        st.rerun()

    if confirm_col.button("Anonymize", type="primary", use_container_width=True):
        try:
            count = anonymize_all_patients()
            flash("success", f"Anonymized identifiers updated for {count} records.")
            st.rerun()

        except Exception as error:
            st.error(f"Anonymization failed: {error}")


# =========================================================
# TABLE HELPERS
# =========================================================

# RGB triples; rendered with transparency so they read well in light and dark mode.
ACTION_COLORS = {
    "LOGIN": "34, 197, 94",
    "LOGOUT": "148, 163, 184",
    "FAILED_LOGIN": "239, 68, 68",
    "LOGIN_BLOCKED": "239, 68, 68",
    "SESSION_TIMEOUT": "245, 158, 11",
    "PATIENT_ADDED": "59, 130, 246",
    "PATIENT_UPDATED": "245, 158, 11",
    "ANONYMIZATION": "168, 85, 247",
    "PATIENT_CSV_EXPORT": "20, 184, 166",
    "AUDIT_CSV_EXPORT": "20, 184, 166",
}


def _action_style(column):
    styles = []

    for value in column:
        color = ACTION_COLORS.get(str(value))

        if color:
            styles.append(f"background-color: rgba({color}, 0.22); font-weight: 600;")
        else:
            styles.append("")

    return styles


def style_actions(frame):
    return frame.style.apply(_action_style, subset=["Action"])


def short_hash(value):
    return f"{value[:10]}…" if value else "—"


def get_recent_logs(limit=5):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT timestamp, username, role, action
        FROM logs
        ORDER BY log_id DESC
        LIMIT ?
    """, (limit,))

    rows = cursor.fetchall()
    connection.close()

    return pd.DataFrame(
        [tuple(row) for row in rows],
        columns=["Time", "User", "Role", "Action"]
    )


# =========================================================
# ADMIN DASHBOARD
# =========================================================

def admin_dashboard():
    require_role(["admin"])

    page_header(
        "Administrator Dashboard"
    )

    patients = get_all_patients()

    log_view(
        "VIEW_RAW_RECORDS",
        f"Admin viewed decrypted patient records ({len(patients)} records)"
    )

    chain_ok, _ = verify_audit_chain()

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Patients", len(patients))
    col2.metric("Added (Last 7 Days)", count_added_since(patients, 7))

    if chain_ok:
        col3.metric("Audit Chain", "Verified", delta="All entries valid")
    else:
        col3.metric("Audit Chain", "Broken", delta="-Tampering detected")

    st.divider()
    st.subheader("Recent Activity")

    recent = get_recent_logs(5)

    if recent.empty:
        st.info("No activity recorded yet.")
    else:
        st.dataframe(
            style_actions(recent),
            use_container_width=True,
            hide_index=True,
            height=38 + 35 * len(recent)
        )

    st.divider()
    st.subheader("Patient Records")

    if not patients:
        st.info("No patient records yet. Add the first one from Patient Management.")
    else:
        frame = pd.DataFrame([
            {
                "ID": patient["patient_id"],
                "Name": decrypt_data(patient["encrypted_name"]),
                "Contact": decrypt_data(patient["encrypted_contact"]),
                "Diagnosis": decrypt_data(patient["encrypted_diagnosis"]),
                "Anonymized ID": patient["anonymized_name"],
                "Masked Contact": patient["anonymized_contact"],
                "Added": patient["date_added"],
            }
            for patient in patients
        ])

        query = st.text_input(
            "Search records",
            placeholder="Search by ID, name, contact, diagnosis or date",
            key="admin_record_search"
        ).strip()

        if query:
            mask = frame.astype(str).apply(
                lambda column: column.str.contains(query, case=False, regex=False)
            ).any(axis=1)
            frame = frame[mask]

        st.caption(f"Showing {len(frame)} of {len(patients)} records.")

        st.dataframe(
            frame,
            use_container_width=True,
            hide_index=True,
            height=min(520, 38 + 35 * max(len(frame), 1)),
            column_config={
                "ID": st.column_config.NumberColumn("ID", format="%d", width="small"),
                "Name": st.column_config.TextColumn(
                    "Name", help="Decrypted patient name (administrators only)"
                ),
                "Contact": st.column_config.TextColumn(
                    "Contact", help="Decrypted contact number (administrators only)"
                ),
                "Diagnosis": st.column_config.TextColumn(
                    "Diagnosis", help="Decrypted diagnosis (administrators only)"
                ),
                "Anonymized ID": st.column_config.TextColumn(
                    "Anonymized ID", help="Pseudonymous identifier shown to doctors"
                ),
                "Masked Contact": st.column_config.TextColumn(
                    "Masked Contact", help="Only the last four digits are kept"
                ),
                "Added": st.column_config.TextColumn("Added"),
            }
        )

    st.divider()
    st.subheader("Data Anonymization")
    #st.caption(
    #    "Regenerate the anonymized IDs and masked contact numbers shown to other roles."
    #)

    if st.button("Anonymize Data", disabled=not patients):
        confirm_anonymization_dialog()


# =========================================================
# PATIENT MANAGEMENT
# =========================================================

def patient_label(patient):
    if st.session_state.get("role") == "receptionist":
        return f"Patient #{patient['patient_id']} · added {str(patient['date_added'])[:10]}"

    return (
        f"#{patient['patient_id']} · {patient['anonymized_name']} · "
        f"added {str(patient['date_added'])[:10]}"
    )


def patient_management_page():
    require_role(["admin", "receptionist"])
    
    #if st.session_state.role == "admin":
    #   subtitle = "Register patients and update complete records."
    #else:
    #   subtitle = (
    #       "Register patients and correct records. Existing sensitive "
    #       "details are hidden from your role."
    #   )

    page_header("Patient Management", 
                #subtitle
            )

    st.subheader("Add a Patient")

    with st.form("add_patient_form"):
        name_col, contact_col = st.columns(2)

        name = name_col.text_input("Patient Name", placeholder="e.g. Ayesha Khan")
        contact = contact_col.text_input("Contact Number", placeholder="e.g. +92 300 1234567")
        diagnosis = st.text_area("Diagnosis", placeholder="Short clinical description")
        consent = st.checkbox("Patient has reviewed the privacy notice and consents to processing of their information.")

        submitted = st.form_submit_button("Add Patient")

    if submitted:
        try:
            new_id = add_patient(name, contact, diagnosis, consent)
            flash("success", f"Patient record #{new_id} added successfully.")
            st.rerun()

        except Exception as error:
            st.error(f"Unable to add patient: {error}")

    st.divider()
    st.subheader("Update an Existing Patient")

    patients = get_all_patients()

    if not patients:
        st.info("No patient records yet. Use the form above to add the first one.")
        return

    labels = {patient["patient_id"]: patient_label(patient) for patient in patients}

    selected_id = st.selectbox(
        "Select Patient",
        list(labels.keys()),
        format_func=lambda patient_id: labels[patient_id]
    )

    selected_patient = get_patient(selected_id)

    if st.session_state.role == "admin":
        current_name = decrypt_data(selected_patient["encrypted_name"])
        current_contact = decrypt_data(selected_patient["encrypted_contact"])
        current_diagnosis = decrypt_data(
            selected_patient["encrypted_diagnosis"]
        )
    else:
        # Receptionists cannot retrieve or display existing sensitive data.
        current_name = ""
        current_contact = ""
        current_diagnosis = ""
        st.caption(
            "For privacy, existing details are hidden from your role. "
            "Enter the complete, corrected details for this patient; "
            "all three fields replace the stored values."
        )

    # Key the form by patient so the pre-filled values refresh on selection change.
    with st.form(f"update_patient_form_{selected_id}"):
        new_name_col, new_contact_col = st.columns(2)

        new_name = new_name_col.text_input(
            "New Patient Name",
            value=current_name
        )

        new_contact = new_contact_col.text_input(
            "New Contact Number",
            value=current_contact
        )

        new_diagnosis = st.text_area(
            "New Diagnosis",
            value=current_diagnosis
        )

        updated = st.form_submit_button("Update Patient Record")

    if updated:
        try:
            update_patient(
                selected_id,
                new_name,
                new_contact,
                new_diagnosis
            )

            flash("success", f"Patient record #{selected_id} updated successfully.")
            st.rerun()

        except Exception as error:
            st.error(f"Unable to update patient: {error}")


# =========================================================
# DOCTOR DASHBOARD
# =========================================================

def doctor_dashboard():
    require_role(["doctor"])

    page_header(
        "Doctor Dashboard"
    )

    patients = get_all_patients()

    col1, col2 = st.columns(2)
    col1.metric("Available Patient Records", len(patients))
    col2.metric("Added Today", count_added_since(patients, 0))

    st.divider()

    if not patients:
        st.info("No patient records are available yet.")
    else:
        frame = pd.DataFrame([
            {
                "Anonymized ID": patient["anonymized_name"],
                "Masked Contact": patient["anonymized_contact"],
                "Diagnosis": "REDACTED",
                "Record Date": patient["date_added"],
            }
            for patient in patients
        ])

        st.dataframe(
            frame,
            use_container_width=True,
            hide_index=True,
            height=min(520, 38 + 35 * len(frame)),
            column_config={
                "Anonymized ID": st.column_config.TextColumn(
                    "Anonymized ID", help="Pseudonymous patient identifier"
                ),
                "Masked Contact": st.column_config.TextColumn(
                    "Masked Contact", help="Only the last four digits are shown"
                ),
                "Diagnosis": st.column_config.TextColumn(
                    "Diagnosis", help="Diagnoses are hidden from your role"
                ),
                "Record Date": st.column_config.TextColumn("Record Date"),
            }
        )

    log_view(
        "ANONYMIZED_RECORD_VIEW",
        "Doctor viewed anonymized patient records"
    )


# =========================================================
# RECEPTIONIST DASHBOARD
# =========================================================

def receptionist_dashboard():
    require_role(["receptionist"])

    page_header(
        "Receptionist Dashboard"
    )

    patients = get_all_patients()

    col1, col2 = st.columns(2)
    col1.metric("Total Patient Records", len(patients))
    col2.metric("Added Today", count_added_since(patients, 0))

    log_view(
        "RECORD_LIST_VIEW",
        "Receptionist viewed the masked record overview"
    )

    st.subheader("Patient Record Overview")

    if not patients:
        st.info("No patient records yet. Add one from Patient Management.")
        return

    frame = pd.DataFrame([
        {
            "ID": patient["patient_id"],
            "Added": patient["date_added"],
            "Consent": patient["consent_status"] or "Not recorded",
        }
        for patient in patients
    ])

    st.dataframe(
        frame,
        use_container_width=True,
        hide_index=True,
        height=min(520, 38 + 35 * len(frame)),
        column_config={
            "ID": st.column_config.NumberColumn("ID", format="%d", width="small"),
            "Added": st.column_config.TextColumn("Added"),
            "Consent": st.column_config.TextColumn(
                "Consent", help="Consent status recorded at registration"
            ),
        }
    )


# =========================================================
# INTEGRITY AUDIT LOG
# =========================================================

def audit_log_page():
    require_role(["admin"])

    page_header(
        "Integrity Audit Log"
    )

    passed, message = verify_audit_chain()

    log_view(
        "AUDIT_LOG_VIEW",
        "Admin viewed audit log - chain check: "
        + ("PASSED" if passed else "FAILED")
    )

    if passed:
        st.success("INTEGRITY CHECK PASSED")
    else:
        st.error("INTEGRITY CHECK FAILED")

    st.write(message)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT log_id, username, role, action, timestamp,
               details, previous_hash, entry_hash
        FROM logs
        ORDER BY log_id DESC
    """)

    records = cursor.fetchall()
    connection.close()

    st.subheader("Recorded Activities")

    if not records:
        st.info("No audit records available.")
        return

    frame = pd.DataFrame(
        [tuple(record) for record in records],
        columns=[
            "Log ID", "Username", "Role", "Action",
            "Timestamp", "Details", "Previous Hash", "Entry Hash"
        ]
    )

    filter_a, filter_b, filter_c = st.columns(3)

    users = filter_a.multiselect(
        "User",
        sorted(frame["Username"].dropna().unique())
    )
    actions = filter_b.multiselect(
        "Action",
        sorted(frame["Action"].dropna().unique())
    )
    search = filter_c.text_input(
        "Search details",
        placeholder="Text in details"
    ).strip()

    if users:
        frame = frame[frame["Username"].isin(users)]

    if actions:
        frame = frame[frame["Action"].isin(actions)]

    if search:
        frame = frame[
            frame["Details"].fillna("").str.contains(search, case=False, regex=False)
        ]

    st.caption(f"Showing {len(frame)} of {len(records)} entries (newest first).")

    display = frame[["Log ID", "Timestamp", "Username", "Role", "Action", "Details"]].copy()
    display["Hash"] = frame["Entry Hash"].map(short_hash)
    display["Previous Hash"] = frame["Previous Hash"].map(short_hash)

    st.dataframe(
        style_actions(display),
        use_container_width=True,
        hide_index=True,
        height=520,
        column_config={
            "Log ID": st.column_config.NumberColumn("Log ID", format="%d", width="small"),
            "Timestamp": st.column_config.TextColumn("Timestamp"),
            "Hash": st.column_config.TextColumn(
                "Hash",
                help="First 10 characters of this entry's SHA-256 hash. Full hashes are in the CSV export."
            ),
            "Previous Hash": st.column_config.TextColumn(
                "Previous Hash",
                help="Hash of the entry before this one; this link is what makes tampering detectable."
            ),
        }
    )


# =========================================================
# LAST EXPORT TIME
# =========================================================

def save_sync_time():
    timestamp = datetime.now().strftime(TIME_FORMAT)

    with open(LAST_SYNC_FILE, "w", encoding="utf-8") as file:
        file.write(timestamp)

    return timestamp


def get_last_sync_time():
    if not os.path.exists(LAST_SYNC_FILE):
        return "No export recorded yet"

    with open(LAST_SYNC_FILE, "r", encoding="utf-8") as file:
        return file.read().strip()


# =========================================================
# DATABASE HEALTH CHECK
# =========================================================

def database_health_check():
    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("PRAGMA integrity_check")
        integrity_result = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM patients")
        patient_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]

        connection.close()

        return {
            "online": integrity_result == "ok",
            "integrity": integrity_result,
            "patients": patient_count,
            "users": user_count
        }

    except sqlite3.Error as error:
        return {
            "online": False,
            "integrity": str(error),
            "patients": 0,
            "users": 0
        }


# =========================================================
# BACKUP / EXPORT PAGE
# =========================================================

def backup_page():
    require_role(["admin"])

    page_header(
        "Data Backup & Export"
    )

    st.warning(
        "The patient export contains decrypted personal and health data. "
        "Store it securely and delete it when it is no longer needed."
    )

    csv_col1, csv_col2 = st.columns(2)

    with csv_col1:
        st.subheader("Patient records")

        if st.button("Generate Patient CSV", use_container_width=True):
            try:
                st.session_state["_patient_csv"] = create_patient_csv()
                save_sync_time()
                st.success("Patient CSV generated.")
            except Exception as error:
                st.error(f"Patient CSV export failed: {error}")

        # Rendered outside the button branch so it survives the rerun a download triggers.
        if st.session_state.get("_patient_csv") is not None:
            st.download_button(
                "Download Patient CSV",
                data=st.session_state["_patient_csv"],
                file_name="patient_backup.csv",
                mime="text/csv",
                key="download_patient_csv",
                use_container_width=True
            )

    with csv_col2:
        st.subheader("Audit log")

        if st.button("Generate Audit Log CSV", use_container_width=True):
            try:
                st.session_state["_audit_csv"] = create_audit_csv()
                save_sync_time()
                st.success("Audit log CSV generated.")
            except Exception as error:
                st.error(f"Audit CSV export failed: {error}")

        if st.session_state.get("_audit_csv") is not None:
            st.download_button(
                "Download Audit Log CSV",
                data=st.session_state["_audit_csv"],
                file_name="audit_log.csv",
                mime="text/csv",
                key="download_audit_csv",
                use_container_width=True
            )


# =========================================================
# SYSTEM STATUS PAGE
# =========================================================

def system_status_page():
    require_role(["admin"])

    page_header(
        "System Status & Availability"
    )

    health = database_health_check()

    if health["online"]:
        st.success("Database status: ONLINE")
    else:
        st.error("Database status: ERROR")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Patient Records",
        health["patients"]
    )

    col2.metric(
        "Registered Users",
        health["users"]
    )

    col3.metric(
        "Database Integrity",
        "Healthy" if health["online"] else "Error"
    )

    st.write(
        "Integrity check result:",
        health["integrity"]
    )

    st.divider()

    uptime = int(
        time.time() - SERVER_START_TIME
    )

    hours = uptime // 3600
    minutes = (uptime % 3600) // 60
    seconds = uptime % 60

    st.metric(
        "Server Uptime",
        f"{hours}h {minutes}m {seconds}s"
    )

    st.write(
        "Last export:",
        get_last_sync_time()
    )

    st.write(
        "Last status check:",
        datetime.now().strftime(TIME_FORMAT)
    )

    st.write("Database file:", DB_NAME)
    st.write("Encryption key file:", KEY_FILE)

    if st.button("Run Database Health Check"):
        if health["online"]:
            st.success("Database health check passed.")
        else:
            st.error("Database health check failed.")

        log_activity(
            "DATABASE_HEALTH_CHECK",
            "Database check: " + health["integrity"]
        )


# =========================================================
# APPLICATION NAVIGATION
# =========================================================

def render_footer():
    """Footer with uptime, last export and DB status. Only shown to signed-in users."""
    uptime = int(time.time() - SERVER_START_TIME)
    hours = uptime // 3600
    minutes = (uptime % 3600) // 60
    seconds = uptime % 60

    try:
        connection = get_connection()
        connection.execute("SELECT 1")
        connection.close()
        db_status, dot = "Online", "ms-dot-ok"
    except sqlite3.Error:
        db_status, dot = "Unavailable", "ms-dot-bad"

    st.markdown(
        f'''
        <div class="ms-footer">
            <span><b>System uptime:</b> {hours}h {minutes}m {seconds}s</span>
            <span><b>Last export:</b> {html.escape(get_last_sync_time())}</span>
            <span><span class="ms-dot {dot}"></span><b>Database:</b> {db_status}</span>
        </div>
        ''',
        unsafe_allow_html=True
    )


def build_navigation(role):
    """Role-specific native navigation with icons. Pages still enforce RBAC themselves."""
    if role == "admin":
        return st.navigation({
            "Clinical": [
                st.Page(admin_dashboard, title="Dashboard", icon=":material/dashboard:",
                        url_path="dashboard", default=True),
                st.Page(patient_management_page, title="Patient Management",
                        icon=":material/groups:", url_path="patients"),
            ],
            "Administration": [
                st.Page(audit_log_page, title="Integrity Audit Log",
                        icon=":material/verified_user:", url_path="audit-log"),
                st.Page(backup_page, title="Data Backup & Export",
                        icon=":material/download:", url_path="export"),
                st.Page(system_status_page, title="System Status",
                        icon=":material/monitor_heart:", url_path="status"),
            ],
        })

    if role == "doctor":
        return st.navigation([
            st.Page(doctor_dashboard, title="Dashboard", icon=":material/dashboard:",
                    url_path="dashboard", default=True),
        ])

    if role == "receptionist":
        return st.navigation([
            st.Page(receptionist_dashboard, title="Dashboard", icon=":material/dashboard:",
                    url_path="dashboard", default=True),
            st.Page(patient_management_page, title="Patient Management",
                    icon=":material/groups:", url_path="patients"),
        ])

    return None


def main():
    try:
        run_app()
    finally:
        # Never show system details to unauthenticated visitors.
        if st.session_state.get("logged_in", False):
            render_footer()


def run_app():
    inject_theme_css()

    try:
        init_database()

    except Exception as error:
        st.error(f"Unable to initialize the database: {error}")
        st.stop()

    enforce_session_timeout()

    if not st.session_state.get("logged_in", False):
        login_page()
        return

    username = st.session_state.username
    role = st.session_state.role

    page = build_navigation(role)

    if page is None:
        st.error("Unrecognized user role.")
        st.stop()

    st.logo(logo_data_uri(), size="large")

    page_changed = st.session_state.get("_current_page") != page.url_path
    st.session_state["_page_changed"] = page_changed
    st.session_state["_current_page"] = page.url_path

    if page_changed:
        # Do not keep generated exports (which can contain decrypted data) around.
        clear_downloads()

    st.sidebar.divider()

    st.sidebar.markdown(
        f'''
        <div class="ms-user-card">
            <div class="ms-avatar">{html.escape(username[:1].upper())}</div>
            <div>
                <div class="ms-user-name">{html.escape(username)}</div>
                <span class="ms-role-badge">{html.escape(role.capitalize())}</span>
            </div>
        </div>
        ''',
        unsafe_allow_html=True
    )

    theme_switch(st.sidebar, "theme_switch_sidebar")

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):
        logout()

    show_flash()

    page.run()


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":
    main()