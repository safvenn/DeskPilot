import streamlit as st

from services.api_client import request
from utils.session import initialize

with st.container(horizontal_alignment="center"):
    with st.container(key="login", width=440):
        st.markdown("## :blue[:material/flight_takeoff:] DeskPilot")
        st.caption("Sign in to your HR and IT helpdesk")
        if notice := st.session_state.pop("notice", None):
            st.warning(notice)
        with st.form("signin", border=False, clear_on_submit=True):
            email = st.text_input("Work email", autocomplete="username", placeholder="you@company.com")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submit = st.form_submit_button("Sign in", type="primary", width="stretch")
        if submit:
            if not email.strip() or not password:
                st.error("Enter your work email and password.")
            else:
                with st.spinner("Signing in…"):
                    result = request("POST", "/auth/login", json={"email": email.strip(), "password": password})
                    token = result["access_token"]
                    role = request("GET", "/auth/me", token=token)["role"]
                    initialize(token, role)
                st.rerun()
