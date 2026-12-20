import sqlite3
import json
from datetime import datetime
import bcrypt
import pandas as pd

DB_PATH = "college_data.db"

ENROLLMENT_COLUMNS = [
    "Student ID", "Full Name", "UG/PG", "Date of Birth", "Aadhaar Number",
    "Gender", "Blood Group", "Religion", "Mother Tongue", "Marital Status",
    "Category", "Minority Status", "PwD Status", "Economic Status", "Domicile State",
    "Mobile Number", "Email Address", "Permanent Address", "Father's Name",
    "Mother's Name", "Annual Family Income", "Father Prefix", "Bank Account Number",
    "Bank IFSC Code", "Banglar Shikhya Id", "Abc Card Num", "Id Card Type",
    "Id Card Num", "Nationality Type", "Country of Origin", "District Name",
    "Disability Type", "Any Serious Ailments", "Covid Vaccinated Flag", "Bank Name",
    "Bank Account Holder Name", "Father Occupation", "Father Qualification",
    "Father Mobile", "Mother Prefix", "Mother Occupation", "Mother Qualification",
    "Mother Mobile", "Guardian Prefix", "Guardian Full Name", "Guardian Occupation",
    "Guardian Mobile", "Relationship Name", "Family Member Count", "Permanent City",
    "Permanent Police Station", "Permanent Post Office", "Permanent Postal Code",
    "Communication Address", "Communication City", "Communication Police Station",
    "Communication Post Office", "Communication Local Body", "Communication District",
    "Communication State", "Communication Postal Code", "Graduation Major Subject",
    "Graduation Year", "Graduation University", "Graduation Percentage marks",
    "Hs Stream", "Hs Year", "Hs School Board Name", "Hs Overall Percentage",
    "Sec Year", "Sec School Board Name", "Sec Overall Percentage",
    "Admitted In Category", "Admitted In Pwd", "University Name", "College Name",
    "Subject ", "CBCC-1", "CBCC-2", "Admitted On", "Graduation Registration Num",
    "Graduation Roll Number", "HS\nMedium", "Hs Registration Num", "Hs Roll Number",
    "Se Medium", "Se Registration Num", "Se Roll Number", "Photo Path",
    "Signature Path", "Student Bank Proof", "Student Id Proof", "Student Cc",
    "Student Pwd Cert", "Student Sports Cert", "Student Sec Marksheet",
    "Student Hs Marksheet", "Student Age Proof", "Other Religion",
    "Program / Course", "Entry Year", "Enrollment Type", "Scholarship Status",
    "Residence Status", "Progression Status"
]

CBCS_PAPERS = {
    "SEM-1": ["CC1", "CC2", "GE1", "AECC1"],
    "SEM-2": ["CC3", "CC4", "GE2", "AECC2"],
    "SEM-3": ["CC5", "CC6", "CC7", "SECA1/SECA2", "GE3"],
    "SEM-4": ["CC8", "CC9", "CC10", "SECB1/SECB2", "GE4"],
    "SEM-5": ["CC11", "CC12", "DSEA1/DSEA2", "DSEB1/DSEB2"],
    "SEM-6": ["CC13", "CC14", "DSEA3/DSEA4", "DSEB3/DSEB4"],
}

NEP_PAPERS = {
    "SEM-1": ["DSCC-1", "SEC-1", "MN-1", "IDC-1", "AEC-1", "CVAC-1.1", "CVAC-1.2"],
    "SEM-2": ["DSCC-2", "SEC-2", "MN-2", "IDC-2", "AEC-2", "CVAC-2.1", "CVAC-2.2", "Summer Internship"],
    "SEM-3": ["DSCC-3", "DSCC-4", "SEC-3", "MN-1", "IDC-3", "AEC-3"],
    "SEM-4": ["DSCC-5", "DSCC-6", "DSCC-7", "DSCC-8", "MN-2", "AEC-4", "Summer Internship"],
    "SEM-5": ["DSCC-9", "DSCC-10", "DSCC-11", "DSCC-12", "MN-3", "MN-4"],
    "SEM-6": ["DSCC-13", "DSCC-14", "DSCC-15", "MN-3", "MN-4", "Summer Internship"],
}


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            department TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'staff',
            created_at TEXT NOT NULL
        )
    """)

    for table in ("ug_enrollment", "pg_enrollment"):
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {table} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                full_name TEXT NOT NULL,
                program TEXT,
                entry_year TEXT,
                department TEXT NOT NULL,
                data_json TEXT NOT NULL,
                created_by TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(student_id, department)
            )
        """)

    for table in ("cbcs_results", "nep_results"):
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {table} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester TEXT NOT NULL,
                session TEXT NOT NULL,
                roll_no TEXT NOT NULL,
                reg_no TEXT,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                marks_json TEXT NOT NULL,
                grand_total REAL,
                sgpa REAL,
                cgpa REAL,
                remarks TEXT,
                created_by TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(semester, session, roll_no, department)
            )
        """)

    # Seed default Admin & sample departments if empty
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        defaults = [
            ("admin", "admin123", "ALL", "admin", now),
            ("bengali_staff", "pass123", "Bengali", "staff", now),
            ("physics_staff", "pass123", "Physics", "staff", now),
            ("cs_staff", "pass123", "Computer Science", "staff", now),
            ("commerce_staff", "pass123", "Commerce", "staff", now),
        ]
        for u, p, dept, role, ts in defaults:
            cur.execute(
                "INSERT OR IGNORE INTO users (username, password_hash, department, role, created_at) VALUES (?, ?, ?, ?, ?)",
                (u, hash_password(p), dept, role, ts),
            )

    conn.commit()
    conn.close()


# --- User Management ---
def create_user(username: str, password: str, department: str, role: str = "staff"):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, department, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (username.strip(), hash_password(password), department.strip(), role, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        return True, f"User '{username}' created for {department}."
    except sqlite3.IntegrityError:
        return False, f"Username '{username}' already exists."
    finally:
        conn.close()


def get_all_users():
    conn = get_conn()
    df = pd.read_sql_query("SELECT id, username, department, role, created_at FROM users ORDER BY department, username", conn)
    conn.close()
    return df


# --- Enrollment CRUD (Strict Department Isolation) ---
def save_enrollment(table: str, record: dict, department: str, username: str):
    assert table in ("ug_enrollment", "pg_enrollment")
    sid = str(record.get("Student ID", "")).strip()
    fname = str(record.get("Full Name", "")).strip()
    if not sid or not fname:
        return False, "Student ID and Full Name are required."

    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn.execute(
            f"""INSERT INTO {table} (student_id, full_name, program, entry_year, department, data_json, created_by, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                sid, fname,
                str(record.get("Program / Course", "") or ""),
                str(record.get("Entry Year", "") or ""),
                department,
                json.dumps(record, default=str),
                username, now
            ),
        )
        conn.commit()
        return True, f"Saved {sid} ({fname}) successfully."
    except sqlite3.IntegrityError:
        return False, f"Duplicate Student ID '{sid}' in {department}."
    finally:
        conn.close()


def fetch_enrollment(table: str, department: str, is_admin: bool = False) -> pd.DataFrame:
    assert table in ("ug_enrollment", "pg_enrollment")
    conn = get_conn()
    if is_admin and department == "ALL":
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY updated_at DESC").fetchall()
    else:
        rows = conn.execute(
            f"SELECT * FROM {table} WHERE department = ? ORDER BY updated_at DESC",
            (department,)
        ).fetchall()
    conn.close()

    records = []
    for r in rows:
        data = json.loads(r["data_json"])
        row_out = {"id": r["id"], "Department": r["department"]}
        for col in ENROLLMENT_COLUMNS:
            row_out[col] = data.get(col, "")
        row_out["Updated At"] = r["updated_at"]
        records.append(row_out)
    return pd.DataFrame(records)


def update_enrollment_row(table: str, row_id: int, updated_record: dict, department: str, is_admin: bool = False):
    assert table in ("ug_enrollment", "pg_enrollment")
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    payload = {col: updated_record.get(col, "") for col in ENROLLMENT_COLUMNS}
    if is_admin and department == "ALL":
        conn.execute(
            f"""UPDATE {table} SET student_id=?, full_name=?, program=?, entry_year=?, data_json=?, updated_at=?
                WHERE id=?""",
            (
                str(payload.get("Student ID", "")),
                str(payload.get("Full Name", "")),
                str(payload.get("Program / Course", "")),
                str(payload.get("Entry Year", "")),
                json.dumps(payload, default=str),
                now, row_id
            ),
        )
    else:
        conn.execute(
            f"""UPDATE {table} SET student_id=?, full_name=?, program=?, entry_year=?, data_json=?, updated_at=?
                WHERE id=? AND department=?""",
            (
                str(payload.get("Student ID", "")),
                str(payload.get("Full Name", "")),
                str(payload.get("Program / Course", "")),
                str(payload.get("Entry Year", "")),
                json.dumps(payload, default=str),
                now, row_id, department
            ),
        )
    conn.commit()
    conn.close()


# --- Results CRUD (CBCS / NEP) ---
def save_result(table: str, semester: str, session: str, roll_no: str, reg_no: str, name: str,
                marks: dict, grand_total: float, sgpa: float, cgpa: float, remarks: str,
                department: str, username: str):
    assert table in ("cbcs_results", "nep_results")
    if not roll_no.strip() or not name.strip():
        return False, "Roll No. and Name are required."
    conn = get_conn()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn.execute(
            f"""INSERT INTO {table}
                (semester, session, roll_no, reg_no, name, department, marks_json, grand_total, sgpa, cgpa, remarks, created_by, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (semester, session, roll_no.strip(), reg_no.strip(), name.strip(), department,
             json.dumps(marks), grand_total, sgpa, cgpa, remarks.strip(), username, now),
        )
        conn.commit()
        return True, f"Saved result for {roll_no} ({semester} - {session})."
    except sqlite3.IntegrityError:
        return False, f"Result already exists for Roll No. '{roll_no}' in {semester} ({session})."
    finally:
        conn.close()


def fetch_results(table: str, department: str, is_admin: bool = False, semester: str = None, session: str = None) -> pd.DataFrame:
    assert table in ("cbcs_results", "nep_results")
    conn = get_conn()
    query = f"SELECT * FROM {table} WHERE 1=1"
    params = []
    if not (is_admin and department == "ALL"):
        query += " AND department = ?"
        params.append(department)
    if semester and semester != "All":
        query += " AND semester = ?"
        params.append(semester)
    if session and session.strip():
        query += " AND session = ?"
        params.append(session.strip())
    query += " ORDER BY updated_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    records = []
    for r in rows:
        marks = json.loads(r["marks_json"])
        row = {
            "id": r["id"],
            "Department": r["department"],
            "Semester": r["semester"],
            "Session": r["session"],
            "Roll No.": r["roll_no"],
            "Registration No.": r["reg_no"],
            "Name": r["name"],
        }
        row.update(marks)
        row["Grand Total"] = r["grand_total"]
        row["SGPA"] = r["sgpa"]
        row["CGPA"] = r["cgpa"]
        row["Remarks"] = r["remarks"]
        row["Updated At"] = r["updated_at"]
        records.append(row)
    return pd.DataFrame(records)


def get_dashboard_counts(department: str, is_admin: bool = False):
    conn = get_conn()
    counts = {}
    for table in ("ug_enrollment", "pg_enrollment", "cbcs_results", "nep_results"):
        if is_admin and department == "ALL":
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        else:
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE department = ?", (department,)).fetchone()[0]
    conn.close()
    return counts
