import streamlit as st

from components.chat import send


def review(pending):
    with st.container(key="approval"):
        st.badge("Awaiting your decision", color="orange", icon=":material/pending_actions:")
        st.subheader("Review requested actions")
        for action in pending["actions"]:
            st.text(action["tool"].replace("_", " ").capitalize())
            fields = {k.replace("_", " ").capitalize(): v for k, v in action["arguments"].items()
                      if v is not None}
            if action.get("duration_days"):
                fields["Days"] = action["duration_days"]
            st.text("\n".join(f"{key}  ·  {value}" for key, value in fields.items()))
        st.caption("Your decision applies to every action listed above.")
        with st.container(horizontal=True):
            approve = st.button("Approve", type="primary", icon=":material/check:")
            reject = st.button("Reject", icon=":material/close:")
        if approve or reject:
            messages = st.session_state.messages
            voice = messages and messages[-1].get("voice")
            send("/voice/resume" if voice else "/agent/resume",
                 "Executing approved actions…" if approve else "Cancelling…",
                 decision="Approval submitted" if approve else "Rejected",
                 json={"approval_id": pending["approval_id"],
                       "decision": "approve" if approve else "reject"})
