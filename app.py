import sqlite3
import hashlib
from datetime import date
import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# PAGE CONFIG & CUSTOM TIT DARK-TECH STYLING
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="TIT | Online Examination Registration Portal",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .stApp { background-color: #061326; color: #EBF3FC; }
        .tit-banner {
            background: linear-gradient(90deg, #F4F7FB 0%, #E6EEF8 100%);
            border: 2px solid #00D4FF;
            border-radius: 14px;
            padding: 14px 24px;
            margin-bottom: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            color: #0A192F;
        }
        .tit-logo { font-size: 30px; font-weight: 900; color: #C8102E; line-height: 1; }
        .tit-sub  { font-size: 10px; font-weight: 700; color: #0A192F; }
        .tit-title { font-size: 22px; font-weight: 800; color: #0A192F; text-align: center; }
        .tit-title-sub { font-size: 12px; color: #2D4664; text-align: center; }
        .tit-badge { font-size: 12px; font-weight: 800; color: #C8102E; text-align: right; line-height: 1.2; }
        .card {
            background-color: #0A1C36;
            border: 1px solid #00D4FF55;
            border-radius: 12px;
            padding: 18px;
            margin-bottom: 14px;
        }
        .admit-box {
            background-color: #0E2646;
            border: 2px dashed #2EE59D;
            border-radius: 12px;
            padding: 20px;
            margin-top: 10px;
        }
    </style>
    <div class="tit-banner">
        <div>
            <div class="tit-logo">TIT</div>
            <div class="tit-sub">Autonomous Institute by UGC &bull; NBA Accredited</div>
        </div>
        <div>
            <div class="tit-title">ONLINE EXAMINATION REGISTRATION PORTAL</div>
            <div class="tit-title-sub">Technocrats Institute of Technology (TIT), Bhopal &bull; DBMS Project</div>
        </div>
        <div class="tit-badge">27 YEARS<br/>UNBEATABLE<br/>PLACEMENTS</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# DATABASE LAYER (SQLite3 - 3NF NORMALIZED SCHEMA)
# ---------------------------------------------------------------------------
DB_PATH = "exam_portal.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS STUDENTS (
            student_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no       TEXT UNIQUE NOT NULL,
            full_name     TEXT NOT NULL,
            email         TEXT UNIQUE NOT NULL,
            branch        TEXT NOT NULL,
            semester      INTEGER CHECK(semester BETWEEN 1 AND 8),
            password_hash TEXT NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS EXAMS (
            exam_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_code TEXT UNIQUE NOT NULL,
            exam_name TEXT NOT NULL,
            subject   TEXT NOT NULL,
            exam_date TEXT NOT NULL,
            fee       REAL CHECK(fee >= 0),
            max_seats INTEGER CHECK(max_seats > 0)
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS REGISTRATIONS (
            reg_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            exam_id    INTEGER NOT NULL,
            reg_date   TEXT DEFAULT CURRENT_TIMESTAMP,
            status     TEXT DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Rejected')),
            UNIQUE(student_id, exam_id),
            FOREIGN KEY(student_id) REFERENCES STUDENTS(student_id) ON DELETE CASCADE,
            FOREIGN KEY(exam_id)    REFERENCES EXAMS(exam_id)       ON DELETE CASCADE
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS PAYMENTS (
            payment_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            reg_id          INTEGER UNIQUE NOT NULL,
            amount          REAL NOT NULL CHECK(amount >= 0),
            payment_mode    TEXT NOT NULL,
            transaction_ref TEXT UNIQUE NOT NULL,
            payment_status  TEXT DEFAULT 'Pending' CHECK(payment_status IN ('Pending','Verified','Rejected')),
            FOREIGN KEY(reg_id) REFERENCES REGISTRATIONS(reg_id) ON DELETE CASCADE
        );
    """)

    # Indexes for fast O(log N) lookups
    cur.execute("CREATE INDEX IF NOT EXISTS idx_student_roll ON STUDENTS(roll_no);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reg_student  ON REGISTRATIONS(student_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_reg_exam     ON REGISTRATIONS(exam_id);")

    # Seed sample exams if empty
    cur.execute("SELECT COUNT(*) FROM EXAMS")
    if cur.fetchone()[0] == 0:
        sample_exams = [
            ("CS-501", "End-Sem Theory Exam", "Database Management Systems", "2027-01-12", 500.0, 60),
            ("CS-502", "End-Sem Theory Exam", "Operating Systems", "2027-01-15", 500.0, 60),
            ("CS-503", "End-Sem Theory Exam", "Computer Networks", "2027-01-18", 500.0, 50),
            ("AI-504", "Practical Viva Exam", "Machine Learning Lab", "2027-01-22", 350.0, 40),
        ]
        cur.executemany(
            "INSERT INTO EXAMS (exam_code, exam_name, subject, exam_date, fee, max_seats) VALUES (?, ?, ?, ?, ?, ?)",
            sample_exams,
        )

    # Seed a demo student if empty
    cur.execute("SELECT COUNT(*) FROM STUDENTS")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO STUDENTS (roll_no, full_name, email, branch, semester, password_hash) VALUES (?, ?, ?, ?, ?, ?)",
            ("0191CS251001", "Demo Student", "demo@titbhopal.edu", "CSE (AIML)", 3, hash_password("student123")),
        )

    conn.commit()
    conn.close()


init_db()

# ---------------------------------------------------------------------------
# SESSION STATE
# ---------------------------------------------------------------------------
if "role" not in st.session_state:
    st.session_state.role = None
if "student" not in st.session_state:
    st.session_state.student = None

# ---------------------------------------------------------------------------
# SIDEBAR NAVIGATION
# ---------------------------------------------------------------------------
st.sidebar.markdown("## 🧭 Navigation")
portal_mode = st.sidebar.radio(
    "Select Portal",
    ["Student Portal", "Admin Portal", "DBMS Schema Info"],
)

if st.session_state.role:
    st.sidebar.success(
        f"Logged in as **{st.session_state.role.upper()}**"
        + (f": {st.session_state.student['full_name']}" if st.session_state.student else "")
    )
    if st.sidebar.button("🚪 Logout", use_container_width=True):
        st.session_state.role = None
        st.session_state.student = None
        st.rerun()

st.sidebar.markdown("---")
st.sidebar.info(
    "**Demo Credentials**

"
    "• Student: `0191CS251001` / `student123`
"
    "• Admin: `admin` / `admin123`"
)

# ---------------------------------------------------------------------------
# HELPER QUERIES
# ---------------------------------------------------------------------------
def get_exams_with_seats():
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT e.exam_id, e.exam_code, e.exam_name, e.subject, e.exam_date,
               e.fee, e.max_seats,
               COUNT(r.reg_id) AS booked_seats,
               (e.max_seats - COUNT(r.reg_id)) AS seats_left
        FROM EXAMS e
        LEFT JOIN REGISTRATIONS r
          ON e.exam_id = r.exam_id AND r.status != 'Rejected'
        GROUP BY e.exam_id
        ORDER BY e.exam_date ASC
    """, conn)
    conn.close()
    return df


def build_admit_card_text(row):
    return (
        "====================================================
"
        "  TECHNOCRATS INSTITUTE OF TECHNOLOGY (TIT), BHOPAL
"
        "  Autonomous Institute by UGC | NBA Accredited
"
        "              EXAMINATION ADMIT CARD
"
        "====================================================
"
        f"Registration ID : REG-{row['reg_id']:04d}
"
        f"Student Name    : {row['full_name']}
"
        f"Roll Number     : {row['roll_no']}
"
        f"Branch / Sem    : {row['branch']} / Semester {row['semester']}
"
        "----------------------------------------------------
"
        f"Exam Code       : {row['exam_code']}
"
        f"Exam Name       : {row['exam_name']}
"
        f"Subject         : {row['subject']}
"
        f"Exam Date       : {row['exam_date']}
"
        f"Fee Paid (INR)  : Rs. {row['amount']:.2f} ({row['payment_mode']})
"
        f"Transaction Ref : {row['transaction_ref']}
"
        f"Status          : {row['status']}
"
        "====================================================
"
        "Note: Please carry your valid TIT College ID Card.
"
    )


# ---------------------------------------------------------------------------
# 1. STUDENT PORTAL
# ---------------------------------------------------------------------------
if portal_mode == "Student Portal":
    if st.session_state.role != "student":
        tab_login, tab_register = st.tabs(["🔑 Student Login", "📝 New Student Registration"])

        with tab_login:
            with st.form("student_login_form"):
                roll_or_email = st.text_input("Roll Number or Email", value="0191CS251001")
                pwd = st.text_input("Password", type="password", value="student123")
                submit_login = st.form_submit_button("Login to Student Portal", use_container_width=True)
                if submit_login:
                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute(
                        """SELECT student_id, roll_no, full_name, email, branch, semester
                           FROM STUDENTS
                           WHERE (roll_no = ? OR email = ?) AND password_hash = ?""",
                        (roll_or_email.strip(), roll_or_email.strip(), hash_password(pwd)),
                    )
                    user = cur.fetchone()
                    conn.close()
                    if user:
                        st.session_state.role = "student"
                        st.session_state.student = {
                            "student_id": user[0],
                            "roll_no": user[1],
                            "full_name": user[2],
                            "email": user[3],
                            "branch": user[4],
                            "semester": user[5],
                        }
                        st.rerun()
                    else:
                        st.error("Invalid credentials. Please check your Roll No/Email and Password.")

        with tab_register:
            with st.form("student_signup_form"):
                c1, c2 = st.columns(2)
                full_name = c1.text_input("Full Name")
                roll_no = c2.text_input("Roll Number (e.g., 0191CS251042)")
                email = c1.text_input("College Email")
                branch = c2.selectbox("Branch", ["CSE (AIML)", "CSE", "IT", "ECE", "ME", "CE"])
                semester = c1.number_input("Semester", min_value=1, max_value=8, value=3)
                new_pwd = c2.text_input("Create Password", type="password")
                submit_signup = st.form_submit_button("Create Student Account", use_container_width=True)
                if submit_signup:
                    if not (full_name and roll_no and email and new_pwd):
                        st.warning("Please fill in all fields.")
                    else:
                        try:
                            conn = get_conn()
                            conn.execute(
                                """INSERT INTO STUDENTS (roll_no, full_name, email, branch, semester, password_hash)
                                   VALUES (?, ?, ?, ?, ?, ?)""",
                                (roll_no.strip().upper(), full_name.strip(), email.strip().lower(),
                                 branch, int(semester), hash_password(new_pwd)),
                            )
                            conn.commit()
                            conn.close()
                            st.success("Account created! You can now log in from the Login tab.")
                        except sqlite3.IntegrityError:
                            st.error("Roll Number or Email already exists in the database.")
    else:
        stu = st.session_state.student
        st.subheader(f"Welcome, {stu['full_name']} ({stu['roll_no']})")

        t1, t2, t3 = st.tabs(["📚 Browse & Register Exams", "📋 My Registrations", "🎫 Admit Cards"])

        with t1:
            exams_df = get_exams_with_seats()
            st.dataframe(
                exams_df[["exam_code", "exam_name", "subject", "exam_date", "fee", "seats_left"]],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("#### Register for an Examination")
            available = exams_df[exams_df["seats_left"] > 0]
            if available.empty:
                st.warning("No exams with available seats right now.")
            else:
                with st.form("exam_reg_form"):
                    options = {
                        f"{r['exam_code']} — {r['subject']} (₹{r['fee']:.0f} | {r['seats_left']} seats left)": r
                        for _, r in available.iterrows()
                    }
                    choice = st.selectbox("Select Exam", list(options.keys()))
                    pay_mode = st.selectbox("Payment Mode", ["UPI", "Net Banking", "Debit Card"])
                    txn_ref = st.text_input("Transaction Reference ID (e.g., UPI123456789)")
                    reg_btn = st.form_submit_button("Submit Registration & Payment", use_container_width=True)
                    if reg_btn:
                        if not txn_ref.strip():
                            st.warning("Please enter a valid Transaction Reference ID.")
                        else:
                            selected_exam = options[choice]
                            try:
                                conn = get_conn()
                                cur = conn.cursor()
                                # Double-check seat count atomically
                                cur.execute(
                                    """SELECT COUNT(*) FROM REGISTRATIONS
                                       WHERE exam_id = ? AND status != 'Rejected'""",
                                    (int(selected_exam["exam_id"]),),
                                )
                                booked = cur.fetchone()[0]
                                if booked >= int(selected_exam["max_seats"]):
                                    st.error("Sorry, this exam is now full!")
                                else:
                                    cur.execute(
                                        """INSERT INTO REGISTRATIONS (student_id, exam_id, status)
                                           VALUES (?, ?, 'Pending')""",
                                        (stu["student_id"], int(selected_exam["exam_id"])),
                                    )
                                    reg_id = cur.lastrowid
                                    cur.execute(
                                        """INSERT INTO PAYMENTS (reg_id, amount, payment_mode, transaction_ref, payment_status)
                                           VALUES (?, ?, ?, ?, 'Pending')""",
                                        (reg_id, float(selected_exam["fee"]), pay_mode, txn_ref.strip().upper()),
                                    )
                                    conn.commit()
                                    st.success(
                                        f"Registered for {selected_exam['exam_code']}! "
                                        f"Registration ID: **REG-{reg_id:04d}** (Pending Admin Verification)."
                                    )
                                conn.close()
                            except sqlite3.IntegrityError as e:
                                st.error("Duplicate registration or Transaction Ref already used.")

        with t2:
            conn = get_conn()
            my_regs = pd.read_sql_query("""
                SELECT r.reg_id, e.exam_code, e.subject, e.exam_date, r.status,
                       p.amount, p.payment_mode, p.transaction_ref, p.payment_status, r.reg_date
                FROM REGISTRATIONS r
                JOIN EXAMS e ON r.exam_id = e.exam_id
                LEFT JOIN PAYMENTS p ON r.reg_id = p.reg_id
                WHERE r.student_id = ?
                ORDER BY r.reg_date DESC
            """, conn, params=(stu["student_id"],))
            conn.close()
            if my_regs.empty:
                st.info("You have not registered for any exams yet.")
            else:
                st.dataframe(my_regs, use_container_width=True, hide_index=True)

        with t3:
            conn = get_conn()
            approved = pd.read_sql_query("""
                SELECT r.reg_id, s.full_name, s.roll_no, s.branch, s.semester,
                       e.exam_code, e.exam_name, e.subject, e.exam_date,
                       r.status, p.amount, p.payment_mode, p.transaction_ref
                FROM REGISTRATIONS r
                JOIN STUDENTS s ON r.student_id = s.student_id
                JOIN EXAMS e ON r.exam_id = e.exam_id
                LEFT JOIN PAYMENTS p ON r.reg_id = p.reg_id
                WHERE r.student_id = ? AND r.status = 'Approved'
            """, conn, params=(stu["student_id"],))
            conn.close()
            if approved.empty:
                st.info("Admit cards appear here once the Admin approves your registration payment.")
            else:
                for _, row in approved.iterrows():
                    admit_txt = build_admit_card_text(row)
                    st.markdown('<div class="admit-box">', unsafe_allow_html=True)
                    st.code(admit_txt, language="text")
                    st.download_button(
                        label=f"⬇️ Download Admit Card ({row['exam_code']})",
                        data=admit_txt,
                        file_name=f"AdmitCard_{row['roll_no']}_{row['exam_code']}.txt",
                        mime="text/plain",
                        key=f"dl_{row['reg_id']}",
                    )
                    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 2. ADMIN PORTAL
# ---------------------------------------------------------------------------
elif portal_mode == "Admin Portal":
    if st.session_state.role != "admin":
        st.subheader("Admin Login")
        with st.form("admin_login"):
            u = st.text_input("Username", value="admin")
            p = st.text_input("Password", type="password", value="admin123")
            if st.form_submit_button("Login as Admin", use_container_width=True):
                if u == "admin" and p == "admin123":
                    st.session_state.role = "admin"
                    st.rerun()
                else:
                    st.error("Invalid admin credentials.")
    else:
        conn = get_conn()
        total_students = conn.execute("SELECT COUNT(*) FROM STUDENTS").fetchone()[0]
        total_exams = conn.execute("SELECT COUNT(*) FROM EXAMS").fetchone()[0]
        total_regs = conn.execute("SELECT COUNT(*) FROM REGISTRATIONS").fetchone()[0]
        revenue = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM PAYMENTS WHERE payment_status = 'Verified'"
        ).fetchone()[0]
        conn.close()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Registered Students", total_students)
        c2.metric("Active Exams", total_exams)
        c3.metric("Total Registrations", total_regs)
        c4.metric("Verified Revenue", f"₹{revenue:,.0f}")

        at1, at2, at3 = st.tabs(["✅ Manage Registrations & Payments", "➕ Manage Exams", "📊 Export Reports"])

        with at1:
            conn = get_conn()
            all_regs = pd.read_sql_query("""
                SELECT r.reg_id, s.roll_no, s.full_name, e.exam_code, e.subject,
                       p.amount, p.payment_mode, p.transaction_ref,
                       r.status AS reg_status, p.payment_status
                FROM REGISTRATIONS r
                JOIN STUDENTS s ON r.student_id = s.student_id
                JOIN EXAMS e ON r.exam_id = e.exam_id
                LEFT JOIN PAYMENTS p ON r.reg_id = p.reg_id
                ORDER BY r.reg_date DESC
            """, conn)
            conn.close()

            if all_regs.empty:
                st.info("No registrations submitted yet.")
            else:
                st.dataframe(all_regs, use_container_width=True, hide_index=True)
                st.markdown("#### Approve or Reject a Registration")
                reg_ids = all_regs["reg_id"].tolist()
                col_a, col_b, col_c = st.columns([2, 1, 1])
                sel_reg = col_a.selectbox("Select Registration ID", reg_ids)
                if col_b.button("✅ Approve & Verify", use_container_width=True):
                    conn = get_conn()
                    conn.execute("UPDATE REGISTRATIONS SET status = 'Approved' WHERE reg_id = ?", (sel_reg,))
                    conn.execute("UPDATE PAYMENTS SET payment_status = 'Verified' WHERE reg_id = ?", (sel_reg,))
                    conn.commit()
                    conn.close()
                    st.success(f"REG-{sel_reg:04d} approved! Admit Card is now unlocked for student.")
                    st.rerun()
                if col_c.button("❌ Reject", use_container_width=True):
                    conn = get_conn()
                    conn.execute("UPDATE REGISTRATIONS SET status = 'Rejected' WHERE reg_id = ?", (sel_reg,))
                    conn.execute("UPDATE PAYMENTS SET payment_status = 'Rejected' WHERE reg_id = ?", (sel_reg,))
                    conn.commit()
                    conn.close()
                    st.warning(f"REG-{sel_reg:04d} rejected.")
                    st.rerun()

        with at2:
            st.markdown("#### Add New Examination")
            with st.form("add_exam_form"):
                ec1, ec2, ec3 = st.columns(3)
                exam_code = ec1.text_input("Exam Code (e.g., CS-505)")
                exam_name = ec2.text_input("Exam Name", value="End-Sem Theory Exam")
                subject = ec3.text_input("Subject")
                ec4, ec5, ec6 = st.columns(3)
                exam_date = ec4.date_input("Exam Date", value=date(2027, 1, 28))
                fee = ec5.number_input("Fee (INR)", min_value=0.0, value=500.0, step=50.0)
                max_seats = ec6.number_input("Max Seats", min_value=1, value=60, step=5)
                if st.form_submit_button("Add Exam", use_container_width=True):
                    if not (exam_code and subject):
                        st.warning("Exam Code and Subject are required.")
                    else:
                        try:
                            conn = get_conn()
                            conn.execute(
                                "INSERT INTO EXAMS (exam_code, exam_name, subject, exam_date, fee, max_seats) VALUES (?, ?, ?, ?, ?, ?)",
                                (exam_code.strip().upper(), exam_name.strip(), subject.strip(), str(exam_date), float(fee), int(max_seats)),
                            )
                            conn.commit()
                            conn.close()
                            st.success(f"Exam {exam_code.upper()} added!")
                            st.rerun()
                        except sqlite3.IntegrityError:
                            st.error("Exam Code already exists.")

            st.markdown("#### Existing Exams")
            exams_df = get_exams_with_seats()
            st.dataframe(exams_df, use_container_width=True, hide_index=True)
            if not exams_df.empty:
                del_id = st.selectbox("Delete Exam ID", exams_df["exam_id"].tolist())
                if st.button("🗑️ Delete Selected Exam"):
                    conn = get_conn()
                    conn.execute("DELETE FROM EXAMS WHERE exam_id = ?", (int(del_id),))
                    conn.commit()
                    conn.close()
                    st.success("Exam deleted (cascaded registrations removed).")
                    st.rerun()

        with at3:
            conn = get_conn()
            report_df = pd.read_sql_query("""
                SELECT r.reg_id, s.roll_no, s.full_name, s.branch, s.semester,
                       e.exam_code, e.subject, e.exam_date, r.status,
                       p.amount, p.payment_mode, p.transaction_ref, p.payment_status
                FROM REGISTRATIONS r
                JOIN STUDENTS s ON r.student_id = s.student_id
                JOIN EXAMS e ON r.exam_id = e.exam_id
                LEFT JOIN PAYMENTS p ON r.reg_id = p.reg_id
            """, conn)
            conn.close()
            st.dataframe(report_df, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇️ Download Full Report (CSV)",
                data=report_df.to_csv(index=False).encode("utf-8"),
                file_name="tit_exam_registrations_report.csv",
                mime="text/csv",
                use_container_width=True,
            )

# ---------------------------------------------------------------------------
# 3. DBMS SCHEMA INFO PAGE
# ---------------------------------------------------------------------------
else:
    st.subheader("📐 Normalized 3NF Database Schema")
    st.markdown(
        """
        This portal uses **SQLite3** with `PRAGMA foreign_keys = ON` and **WAL mode** across 4 normalized tables:

        1. **`STUDENTS`** — `student_id (PK)`, `roll_no (UNIQUE)`, `full_name`, `email (UNIQUE)`, `branch`, `semester (CHECK 1..8)`, `password_hash (SHA-256)`
        2. **`EXAMS`** — `exam_id (PK)`, `exam_code (UNIQUE)`, `exam_name`, `subject`, `exam_date`, `fee (CHECK >= 0)`, `max_seats (CHECK > 0)`
        3. **`REGISTRATIONS`** — `reg_id (PK)`, `student_id (FK)`, `exam_id (FK)`, `reg_date`, `status`, `UNIQUE(student_id, exam_id)`
        4. **`PAYMENTS`** — `payment_id (PK)`, `reg_id (FK UNIQUE)`, `amount`, `payment_mode`, `transaction_ref (UNIQUE)`, `payment_status`
        """
    )
    st.code(
        """-- Live Seat Availability Query
SELECT e.exam_code, e.max_seats,
       COUNT(r.reg_id) AS booked,
       (e.max_seats - COUNT(r.reg_id)) AS seats_left
FROM EXAMS e
LEFT JOIN REGISTRATIONS r
  ON e.exam_id = r.exam_id AND r.status != 'Rejected'
GROUP BY e.exam_id;""",
        language="sql",
    )
