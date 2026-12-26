from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import ValidationError

from app.agent.core.state import State
from app.agent.prompts.final_response import FORMAT_PROMPT
from app.agent.schemas.response import ChatResponse, Citations, StructuredAnswer
from app.agent.services.citations import answer_text, build_response, catalog_with_evidence
from app.agent.utils.messages import current_turn


def make_final_response(llm):
    formatter = llm.with_structured_output(StructuredAnswer, method="json_schema")

    async def format_answer(messages, policy_query):
        sources, evidence = catalog_with_evidence(messages)
        unverified = ChatResponse(answer="I cannot verify that from the available policies. Would you like me to open a support ticket?")
        searched = any(isinstance(m, ToolMessage) and m.name == "search_knowledge_base"
                       for m in messages)
        policy_only = (policy_query or searched) and not any(s.type == "mcp" for s in sources.values())
        if not sources:
            if policy_only:
                return unverified
            return ChatResponse(answer=answer_text(messages[-1].text, sources))

        prompt = SystemMessage(content=FORMAT_PROMPT)
        catalog = [dict(item.model_dump(), passages=evidence.get(key, []))
                   for key, item in sources.items()]
        # The catalog is the formatter's only view of document text. Keep the
        # original tool messages intact in the graph and the assistant history.
        transcript = [
            m.model_copy(update={"content": "See the document passages in the catalog."})
            if isinstance(m, ToolMessage) and m.name == "search_knowledge_base" else m
            for m in messages
        ]
        try:
            result = await formatter.ainvoke([
                prompt, *transcript, HumanMessage(content=f"Format using this catalog: {catalog}")
            ])
        except (OutputParserException, ValidationError):
            # Preserve completed tool actions without replaying the agent.
            draft = answer_text(messages[-1].text, sources)
            # A failed formatter cannot identify which search hits were used.
            # Retain only verbatim matches and successful record lookups.
            used = [s for key, s in sources.items()
                    if s.type == "mcp" or draft in evidence.get(key, [])]
            if policy_only and not used:
                return unverified
            return ChatResponse(answer=draft, citations=Citations.from_entries(used))
        response = build_response(result, sources)
        if policy_only and not response.citations.sources:
            return unverified
        return response

    async def final_response(state: State):
        messages = current_turn(state["messages"])
        response = await format_answer(messages, state.get("policy_query"))
        # Keep the displayed answer in memory instead of the unformatted draft.
        return {
            "final_response": response,
            "messages": [AIMessage(id=messages[-1].id, content=response.answer)],
        }

    return final_response
