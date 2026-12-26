import base64

import streamlit as st

from components.citations import references
from utils.session import api


def message(item):
    if "question" in item:
        with st.chat_message("user", avatar=":material/person:"):
            st.text(item["question"])
        return
    with st.chat_message("assistant", avatar=":material/flight_takeoff:"):
        if item.get("decision"):
            st.caption(item["decision"])
        st.markdown(item["answer"])
        references(item.get("citations", {}))
        if item.get("audio"):
            st.audio(base64.b64decode(item["audio"]), format=item["audio_type"], alt="Spoken answer")
        if item.get("speech_failed"):
            st.caption("Speech playback is unavailable. Your answer is shown above.")


def send(path, label, *, question=None, decision=None, **kwargs):
    state = st.session_state
    messages = state.messages
    if question:
        messages.append({"question": question, "voice": path == "/voice/chat"})
        message(messages[-1])
    state.sync_pending = True
    with st.spinner(label):
        result = api("POST", path, **kwargs)
        if result.get("type") == "approval_required":
            state.pending = result
        else:
            messages.append({**result, "decision": decision})
            state.pending = None
        state.sync_pending = False
    st.rerun()
