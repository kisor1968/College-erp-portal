import streamlit as st
from database import get_conn, verify_password


def login_user(username: str, password: str, department: str):
    conn = get_conn()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
    conn.close()

    if not user:
        return False, "Invalid username."
    if user["role"] != "admin" and user["department"].lower() != department.strip().lower():
        return False, "Selected department does not match this account."
    if not verify_password(password, user["password_hash"]):
        return False, "Incorrect password."

    st.session_state["authenticated"] = True
    st.session_state["username"] = user["username"]
    st.session_state["department"] = user["department"]
    st.session_state["role"] = user["role"]
    return True, "Login successful."


def logout_user():
    for k in ("authenticated", "username", "department", "role"):
        st.session_state.pop(k, None)


def require_auth():
    if not st.session_state.get("authenticated"):
        st.title("College Student Data & Results Portal")
        st.subheader("Department Login")

        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            department = st.selectbox(
                "Department",
                ["Bengali", "Physics", "Computer Science", "Commerce", "English", "ALL (Admin)"]
            )
            submitted = st.form_submit_button("Sign In", use_container_width=True)
            if submitted:
                dept_clean = "ALL" if department == "ALL (Admin)" else department
                ok, msg = login_user(username, password, dept_clean)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)
        st.info("Default credentials — Admin: `admin` / `admin123` | Bengali: `bengali_staff` / `pass123` | Physics: `physics_staff` / `pass123`")
        st.stop()