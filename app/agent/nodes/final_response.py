from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import ValidationError

from app.agent.core.state import State
from app.agent.prompts.final_response import FORMAT_PROMPT
from app.agent.schemas.response import ChatResponse, StructuredAnswer
from app.agent.services.citations import build_response, source_catalog
from app.agent.utils.messages import current_turn


def make_final_response(llm):
    formatter = llm.with_structured_output(StructuredAnswer, method="json_schema")

    async def final_response(state: State):
        messages = current_turn(state["messages"])
        sources = source_catalog(messages)
        if not sources:
            return {"final_response": ChatResponse(answer=messages[-1].text, citations=[])}

        prompt = SystemMessage(content=FORMAT_PROMPT)
        catalog = [item.model_dump() for item in sources.values()]
        try:
            result = await formatter.ainvoke([
                prompt, *messages, HumanMessage(content=f"Format using this catalog: {catalog}")
            ])
        except (OutputParserException, ValidationError):
            # Preserve completed tool actions without replaying the agent.
            return {"final_response": ChatResponse(answer=messages[-1].text, citations=[])}
        response = build_response(result, sources)
        # Keep the displayed answer in memory instead of the unformatted draft.
        return {
            "final_response": response,
            "messages": [AIMessage(id=messages[-1].id, content=response.answer)],
        }

    return final_response
