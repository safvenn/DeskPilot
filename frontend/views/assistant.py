import streamlit as st

from components.approval import review
from components.chat import message, send
from utils.session import api

state = st.session_state
messages = state.messages
if state.sync_pending:
    with st.spinner("Checking for pending actions…"):
        state.pending = api("GET", "/agent/pending")
        state.sync_pending = False

st.title("AI Assistant", anchor=False)
st.divider()
if not messages and not state.pending:
    st.space("medium")
    st.subheader("How can I help today?", anchor=False)
    st.caption("Ask about HR policies, check your leave balance or get IT support.")
    prompts = [
        ("event_available", "How many leave days do I have?"),
        ("home_work", "What is our work-from-home policy?"),
        ("lock_reset", "How can I reset my password?"),
        ("confirmation_number", "Create an IT support ticket."),
    ]
    with st.container(key="suggestions"):
        for i, (icon, prompt) in enumerate(prompts):
            if i % 2 == 0:
                row = st.columns(2)
            if row[i % 2].button(prompt, icon=f":material/{icon}:", width="stretch"):
                send("/agent/chat", "Checking your request…", question=prompt, json={"message": prompt})
else:
    for item in messages:
        message(item)

if state.pending:
    review(state.pending)
else:
    with st.expander("Voice message", icon=":material/mic:"):
        audio = st.audio_input("Record a question", key=f"mic_{state.recording}")
        if st.button("Send recording", disabled=audio is None, icon=":material/send:") and audio:
            state.recording += 1
            if audio.size > 10 * 1024 * 1024:
                st.error("Record a shorter message. The limit is 10 MB.")
            else:
                send("/voice/chat", "Transcribing and preparing your answer…",
                     question="Voice message", files={"audio": ("question.wav", audio.getvalue(), "audio/wav")})
    if prompt := st.chat_input("Ask DeskPilot about HR or IT…"):
        if prompt.strip():
            send("/agent/chat", "Checking your request…", question=prompt, json={"message": prompt})
