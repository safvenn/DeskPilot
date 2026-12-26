from pathlib import Path

import streamlit as st

from components.sidebar import navigation
from services.api_client import ApiError
from utils.session import logout

st.set_page_config(page_title="DeskPilot", page_icon=":material/flight_takeoff:", layout="wide")
st.html(Path(__file__).with_name("style.css"))
state = st.session_state
try:
    if not state.get("token"):
        page = st.navigation([st.Page("views/login.py", title="DeskPilot", default=True)],
                             position="hidden")
    else:
        if state.role not in ("employee", "hr_admin", "it_admin", "manager"):
            logout("This account has no supported DeskPilot role.")
            st.rerun()
        page = navigation(state.role)
    page.run()
except ApiError as error:
    if error.status in (401, 403) and state.get("token"):
        logout(str(error))
        st.rerun()
    st.error(str(error))
    if state.get("token"):
        st.button("Refresh", icon=":material/refresh:")
        if not state.get("role"):
            st.button("Logout", on_click=logout)
