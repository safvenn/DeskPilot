import streamlit as st

from services.api_client import request


def logout(reason=None):
    st.session_state.clear()
    if reason:
        st.session_state.notice = reason


def api(method, path, **kwargs):
    state = st.session_state
    return request(method, path, token=state.token, **kwargs)


def initialize(token, role):
    state = st.session_state
    state.token = token
    state.role = role
    state.messages = []
    state.recording = 0
    state.pending = None
    state.sync_pending = True
