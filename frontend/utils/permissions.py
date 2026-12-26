import streamlit as st


def require_admin():
    if st.session_state.get("role") != "hr_admin":
        st.error("HR administrator access required.")
        st.stop()
