import re
from uuid import UUID

import streamlit as st

from utils.permissions import require_admin
from utils.session import api

require_admin()
st.title("Employee Registration")
st.caption("Create an employee login. All new accounts receive the employee role.")
with st.container(key="panel"):
    with st.form("register", border=False, clear_on_submit=True):
        st.subheader("Employee details")
        left, right = st.columns(2)
        name = left.text_input("Full name")
        code = right.text_input("Employee code", max_chars=20)
        designation = left.text_input("Designation")
        joined = right.date_input("Joining date", value=None, min_value="1900-01-01", max_value="2100-12-31")
        department = left.text_input("Department ID", placeholder="Department UUID")
        manager = right.text_input("Manager ID (optional)", placeholder="Employee UUID")
        st.divider()
        st.subheader("Login credentials")
        left, right = st.columns(2)
        email = left.text_input("Work email")
        password = right.text_input("Password", type="password", placeholder="At least 8 characters",
                                    autocomplete="new-password")
        submitted = st.form_submit_button("Register employee", type="primary", icon=":material/person_add:")
    if submitted:
        try:
            if not all(x.strip() for x in (name, code, designation, department)) or not joined:
                raise ValueError("Complete all required employee details.")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()) or len(password) < 8:
                raise ValueError("Enter a valid work email and a password with at least 8 characters.")
            try:
                department_id = str(UUID(department.strip()))
                manager_id = str(UUID(manager.strip())) if manager.strip() else None
            except ValueError:
                raise ValueError("Department and manager IDs must be valid UUIDs.") from None
            with st.spinner("Registering employee…"):
                api("POST", "/auth/register", json={
                    "full_name": name.strip(), "employee_code": code.strip(), "email": email.strip(),
                    "designation": designation.strip(), "joining_date": joined.isoformat(),
                    "department_id": department_id, "manager_id": manager_id, "password": password,
                })
            st.success("Employee account created. The employee can now sign in.")
        except ValueError as error:
            st.error(str(error))
