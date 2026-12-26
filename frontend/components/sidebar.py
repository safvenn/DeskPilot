import streamlit as st

from utils.session import logout


def navigation(role):
    pages = [
        st.Page("views/assistant.py", title="AI Assistant", icon=":material/forum:", default=True),
        st.Page("views/history.py", title="Chat History", icon=":material/history:"),
    ]
    if role == "hr_admin":
        pages.extend([
            st.Page("views/rag_management.py", title="RAG Management", icon=":material/library_books:"),
            st.Page("views/register_employee.py", title="Employee Registration", icon=":material/person_add:"),
        ])
    page = st.navigation(pages, position="hidden")
    with st.sidebar:
        st.markdown("## :blue[:material/flight_takeoff:] DeskPilot")
        st.caption("WORKSPACE")
        for index, link in enumerate(pages):
            if index == 2:
                st.space("small")
                st.caption("ADMINISTRATION")
            st.page_link(link, width="stretch")
        st.divider()
        role_labels = {
            "hr_admin": "HR administrator",
            "it_admin": "IT administrator",
            "manager": "Manager",
            "employee": "Employee",
        }
        st.badge(role_labels[role],
                 icon=":material/account_circle:", color="blue")
        st.button("Logout", icon=":material/logout:", on_click=logout, type="tertiary")
    return page
