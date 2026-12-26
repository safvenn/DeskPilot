import streamlit as st

from utils.permissions import require_admin
from utils.session import api

require_admin()
st.title("RAG Management")
st.caption("Manage the HR and IT policies DeskPilot uses to answer questions.")
if notice := st.session_state.pop("file_notice", None):
    st.success(notice)

with st.container(key="panel"):
    st.subheader("Add a policy")
    st.caption("Only metadata and indexed passages are retained. Keep your original file.")
    with st.form("upload", clear_on_submit=True, border=False):
        title = st.text_input("Document title", max_chars=255, placeholder="Defaults to the filename without its extension")
        file = st.file_uploader("PDF or CSV document", type=["pdf", "csv"])
        if st.form_submit_button("Upload and index", type="primary", icon=":material/upload_file:"):
            if not file or not file.size:
                st.warning("Choose a non-empty policy file.")
            else:
                with st.spinner("Uploading and indexing document…"):
                    result = api("POST", "/file/upload", data={"title": title.strip()},
                                 files={"file": (file.name, file.getvalue(), file.type)})
                st.success(result["status"])

library = api("GET", "/file/show")
st.subheader(f"Documents · {library['total_files']}")
if not library["files"]:
    st.info("Upload your first policy to start the knowledge base.")
else:
    records = {doc["filename"]: doc for doc in library["documents"]}
    name = st.selectbox("Document", list(records),
                        format_func=lambda key: f"{records[key]['title']} · {key}")
    document = records[name]
    st.text(f"Document ID · {document['id']}\nUploaded by · {document['uploaded_user'] or 'Unknown'}"
            f"\nCreated · {document['created_at']}")
    with st.popover("Delete document", icon=":material/delete:"):
        st.warning("This removes the selected document and its indexed passages.")
        st.text(name)
        if st.button("Confirm deletion", type="primary", key=f"delete_{document['id']}"):
            api("DELETE", "/file/delete", params={"filename": name})
            st.session_state.file_notice = "Document deleted."
            st.rerun()
    st.divider()
    st.subheader("Search indexed passages")
    with st.form("search", border=False):
        query = st.text_input("Search all documents", placeholder="Try remote work eligibility")
        search = st.form_submit_button("Search", icon=":material/search:")
    if search and query.strip():
        with st.spinner("Searching policies…"):
            hits = api("GET", "/file/search", params={"query": query.strip()})
        if not hits:
            st.info("No matching passages found.")
        for hit in hits:
            data = hit.get("payload") or {}
            with st.container(border=True):
                st.text(data.get("source", "Document"))
                st.caption(f"Score · {hit['score']:.3f}")
                st.text(data.get("page_content", ""))
                with st.expander("Passage metadata"):
                    st.json({k: v for k, v in data.items() if k != "page_content"})
