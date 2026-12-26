import streamlit as st

from components.chat import message

st.title("Chat History")
st.caption("Messages from this session. Your assistant remembers the same thread across sign-ins.")
if not st.session_state.messages:
    st.info("Your messages will appear here after your first question.")
for item in st.session_state.messages:
    message(item)
