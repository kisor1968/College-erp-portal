import streamlit as st
import pandas as pd
from database import (
    init_db, ENROLLMENT_COLUMNS, CBCS_PAPERS, NEP_PAPERS,
    save_enrollment, fetch_enrollment, update_enrollment_row,
    save_result, fetch_results, get_dashboard_counts,
    create_user, get_all_users
)
from auth import require_auth, logout_user
from exports import to_excel_bytes, to_pdf_bytes

st.set_page_config(page_title="College ERP & Student Portal", layout="wide")
init_db()
require_auth()

user = st.session_state["username"]
dept = st.session_state["department"]
role = st.session_state["role"]
is_admin = role == "admin"

# --- Sidebar ---
st.sidebar.title("College ERP Portal")
st.sidebar.markdown(f"**User:** `{user}`  \n**Department:** `{dept}`  \n**Role:** `{role.upper()}`")
pages = [
    "Dashboard",
    "UG / PG Enrollment Entry",
    "ERP Results Entry (CBCS)",
    "ERP Results Entry (NEP)",
    "View, Edit & Export Data",
]
if is_admin:
    pages.append("Admin: Manage Users")
page = st.sidebar.radio("Navigation", pages)
if st.sidebar.button("Logout", use_container_width=True):
    logout_user()
    st.rerun()

# --- 1. Dashboard ---
if page == "Dashboard":
    st.title(f"Dashboard — {dept}")
    counts = get_dashboard_counts(dept, is_admin)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("UG Students", counts["ug_enrollment"])
    c2.metric("PG Students", counts["pg_enrollment"])
    c3.metric("CBCS Result Records", counts["cbcs_results"])
    c4.metric("NEP Result Records", counts["nep_results"])
    st.divider()
    st.info("All views, edits, and downloads on this portal are strictly isolated to your logged-in department.")

# --- 2. UG / PG Enrollment Entry ---
elif page == "UG / PG Enrollment Entry":
    st.title("UG / PG Student Enrollment")
    level = st.radio("Select Programme Level", ["UG", "PG"], horizontal=True)
    table = "ug_enrollment" if level == "UG" else "pg_enrollment"

    tab_form, tab_bulk = st.tabs(["Single Student Entry", "Bulk Excel Upload"])

    with tab_form:
        with st.form(f"enroll_{level}_form", clear_on_submit=True):
            st.subheader("Core Details")
            c1, c2, c3, c4 = st.columns(4)
            sid = c1.text_input("Student ID *")
            fname = c2.text_input("Full Name *")
            dob = c3.date_input("Date of Birth")
            gender = c4.selectbox("Gender", ["Female", "Male", "Other"])

            c5, c6, c7, c8 = st.columns(4)
            aadhaar = c5.text_input("Aadhaar Number")
            category = c6.selectbox("Category", ["General", "SC", "ST", "OBC-A", "OBC-B", "EWS"])
            mobile = c7.text_input("Mobile Number")
            email = c8.text_input("Email Address")

            st.subheader("Family, Academic & Programme Details")
            f1, f2, f3, f4 = st.columns(4)
            father = f1.text_input("Father's Name")
            mother = f2.text_input("Mother's Name")
            program = f3.text_input("Program / Course")
            entry_year = f4.text_input("Entry Year", value="2026")

            a1, a2, a3 = st.columns(3)
            address = a1.text_input("Permanent Address")
            hs_board = a2.text_input("Hs School Board Name")
            hs_pct = a3.text_input("Hs Overall Percentage")

            if st.form_submit_button(f"Save {level} Student", use_container_width=True):
                record = {col: "" for col in ENROLLMENT_COLUMNS}
                record.update({
                    "Student ID": sid, "Full Name": fname, "UG/PG": level,
                    "Date of Birth": str(dob), "Gender": gender, "Aadhaar Number": aadhaar,
                    "Category": category, "Mobile Number": mobile, "Email Address": email,
                    "Father's Name": father, "Mother's Name": mother,
                    "Program / Course": program, "Entry Year": entry_year,
                    "Permanent Address": address, "Hs School Board Name": hs_board,
                    "Hs Overall Percentage": hs_pct,
                })
                target_dept = dept if dept != "ALL" else st.session_state.get("selected_dept", "Bengali")
                ok, msg = save_enrollment(table, record, target_dept, user)
                st.success(msg) if ok else st.error(msg)

    with tab_bulk:
        st.markdown("Upload an Excel file. You can select the sheet and map the columns to import.")
        uploaded = st.file_uploader("Upload Enrollment Excel (.xlsx)", type=["xlsx"])
        if uploaded:
            xls = pd.ExcelFile(uploaded)
            sheet = st.selectbox("Select Sheet", xls.sheet_names)
            header_row = st.number_input("Header row number (1 = first row)", min_value=1, value=1, step=1)
            df_up = pd.read_excel(uploaded, sheet_name=sheet, header=header_row - 1)
            # Strip accidental leading/trailing spaces from column names
            df_up.columns = [str(c).strip() for c in df_up.columns]

            st.write(f"Loaded **{len(df_up)}** rows and **{len(df_up.columns)}** columns.")
            st.dataframe(df_up.head(5), use_container_width=True)

            cols_list = list(df_up.columns)
            default_sid = cols_list.index("Student ID") if "Student ID" in cols_list else 0
            default_name = cols_list.index("Full Name") if "Full Name" in cols_list else min(1, len(cols_list) - 1)

            m1, m2 = st.columns(2)
            sid_col = m1.selectbox("Map column for Student ID *", cols_list, index=default_sid)
            name_col = m2.selectbox("Map column for Full Name *", cols_list, index=default_name)

            if st.button("Import Rows into Database"):
                target_dept = "Bengali" if dept == "ALL" else dept
                added, skipped = 0, 0
                for _, row in df_up.dropna(subset=[sid_col, name_col]).iterrows():
                    rec = {col: row.get(col, "") for col in ENROLLMENT_COLUMNS}
                    rec["Student ID"] = str(row[sid_col]).strip()
                    rec["Full Name"] = str(row[name_col]).strip()
                    ok, _ = save_enrollment(table, rec, target_dept, user)
                    if ok:
                        added += 1
                    else:
                        skipped += 1
                st.success(f"Imported {added} records. Skipped {skipped} duplicates.")
# --- 3 & 4. ERP Results Entry (CBCS / NEP) ---
elif page in ("ERP Results Entry (CBCS)", "ERP Results Entry (NEP)"):
    is_cbcs = "CBCS" in page
    table = "cbcs_results" if is_cbcs else "nep_results"
    papers_map = CBCS_PAPERS if is_cbcs else NEP_PAPERS
    st.title(page)

    c1, c2 = st.columns(2)
    semester = c1.selectbox("Semester", list(papers_map.keys()))
    session = c2.text_input("Academic Session", value="2025-2026")

    # Auto-populate dropdown from department's enrolled students
    ug_df = fetch_enrollment("ug_enrollment", dept, is_admin)
    pg_df = fetch_enrollment("pg_enrollment", dept, is_admin)
    enrolled = pd.concat([ug_df, pg_df], ignore_index=True) if not (ug_df.empty and pg_df.empty) else pd.DataFrame()
    options = ["-- Manual Entry --"]
    if not enrolled.empty:
        options += [f"{r['Student ID']} | {r['Full Name']}" for _, r in enrolled.iterrows()]

    picked = st.selectbox("Select Enrolled Student (optional auto-fill)", options)
    default_roll, default_name = "", ""
    if picked != "-- Manual Entry --":
        default_roll, default_name = [x.strip() for x in picked.split("|", 1)]

    with st.form(f"{table}_form", clear_on_submit=True):
        s1, s2, s3 = st.columns(3)
        roll_no = s1.text_input("Roll No. *", value=default_roll)
        reg_no = s2.text_input("Registration No.")
        name = s3.text_input("Student Name *", value=default_name)

        st.subheader(f"Paper Marks — {semester}")
        marks = {}
        cols = st.columns(4)
        for idx, paper in enumerate(papers_map[semester]):
            with cols[idx % 4]:
                marks[paper] = st.number_input(f"{paper} (Total)", min_value=0.0, max_value=100.0, step=1.0, key=f"{table}_{semester}_{paper}")

        r1, r2, r3, r4 = st.columns(4)
        grand_total = r1.number_input("Grand Total", min_value=0.0, value=float(sum(marks.values())))
        sgpa = r2.number_input("SGPA", min_value=0.0, max_value=10.0, step=0.01)
        cgpa = r3.number_input("CGPA (SEM-6)", min_value=0.0, max_value=10.0, step=0.01) if semester == "SEM-6" else 0.0
        remarks = r4.text_input("Remarks")

        if st.form_submit_button("Save Result Record", use_container_width=True):
            target_dept = "Bengali" if dept == "ALL" else dept
            ok, msg = save_result(table, semester, session, roll_no, reg_no, name, marks, grand_total, sgpa, cgpa, remarks, target_dept, user)
            st.success(msg) if ok else st.error(msg)

# --- 5. View, Edit & Export Data ---
elif page == "View, Edit & Export Data":
    st.title("View, Edit & Export Records")
    dataset = st.selectbox("Select Dataset", ["UG Enrollment", "PG Enrollment", "CBCS Results", "NEP Results"])

    if dataset in ("UG Enrollment", "PG Enrollment"):
        tbl = "ug_enrollment" if dataset == "UG Enrollment" else "pg_enrollment"
        df = fetch_enrollment(tbl, dept, is_admin)
        if df.empty:
            st.warning("No records found for your department.")
        else:
            search = st.text_input("Search by Student ID or Name")
            if search:
                mask = df["Student ID"].astype(str).str.contains(search, case=False, na=False) | df["Full Name"].astype(str).str.contains(search, case=False, na=False)
                df = df[mask]

            edited = st.data_editor(df, num_rows="fixed", use_container_width=True, disabled=["id", "Department", "Updated At"])
            if st.button("Save Edits to Database"):
                for _, row in edited.iterrows():
                    update_enrollment_row(tbl, int(row["id"]), row.to_dict(), dept, is_admin)
                st.success("Changes saved successfully.")

            d1, d2 = st.columns(2)
            d1.download_button("Download Excel (.xlsx)", to_excel_bytes(df, dataset), f"{dataset.replace(' ', '_')}_{dept}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
            d2.download_button("Download PDF (.pdf)", to_pdf_bytes(df, dataset, dept), f"{dataset.replace(' ', '_')}_{dept}.pdf",
                               "application/pdf", use_container_width=True)
    else:
        tbl = "cbcs_results" if dataset == "CBCS Results" else "nep_results"
        f1, f2 = st.columns(2)
        sem_filter = f1.selectbox("Filter Semester", ["All", "SEM-1", "SEM-2", "SEM-3", "SEM-4", "SEM-5", "SEM-6"])
        sess_filter = f2.text_input("Filter Session (e.g., 2025-2026)")
        df = fetch_results(tbl, dept, is_admin, sem_filter, sess_filter)
        if df.empty:
            st.warning("No result records found for the selected filters.")
        else:
            st.dataframe(df, use_container_width=True)
            d1, d2 = st.columns(2)
            d1.download_button("Download Excel (.xlsx)", to_excel_bytes(df, dataset), f"{dataset.replace(' ', '_')}_{dept}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
            d2.download_button("Download PDF (.pdf)", to_pdf_bytes(df, dataset, dept), f"{dataset.replace(' ', '_')}_{dept}.pdf",
                               "application/pdf", use_container_width=True)

# --- 6. Admin User Management ---
elif page == "Admin: Manage Users" and is_admin:
    st.title("Manage Department Login Accounts")
    with st.form("new_user_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        new_u = c1.text_input("Username")
        new_p = c2.text_input("Password", type="password")
        new_d = c3.text_input("Department Name")
        new_r = c4.selectbox("Role", ["staff", "admin"])
        if st.form_submit_button("Create Account"):
            ok, msg = create_user(new_u, new_p, new_d, new_r)
            st.success(msg) if ok else st.error(msg)
    st.subheader("Existing Accounts")
    st.dataframe(get_all_users(), use_container_width=True)
