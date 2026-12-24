from langchain_core.tools import tool


def create_rag_tool(retriever):

    @tool
    def search_knowledge_base(query: str) -> list[dict]:
        """Search company documents for HR policies, IT policies,
        employee benefits, procedures and internal guidelines.
        Use this tool for policy-related questions.
        """
        results = retriever.retrive(
            query,
            initial_top_k=30,
            final_top_k=5,
        )

        return [item["payload"] for item in results]

    return search_knowledge_base