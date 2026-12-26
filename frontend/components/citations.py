import streamlit as st


def references(citations):
    sources = citations.get("sources", [])
    tools = citations.get("tools", [])
    if sources or tools:
        with st.expander(f"References · {len(sources) + len(tools)}", icon=":material/bookmarks:"):
            for item in sources:
                page = item.get("page")
                st.text(item["source"] + (f" · page {page}" if page is not None else ""))
            for tool in tools:
                st.text("Tool · " + tool.replace("_", " "))
