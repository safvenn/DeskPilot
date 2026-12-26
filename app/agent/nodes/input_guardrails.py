from app.agent.guardrails.injection import detect_injection
from app.agent.guardrails.scope import validate_scope


async def input_guardrail(state: State):

    query = state["messages"][-1].text

    try:
        injection = await detect_injection(llm, query)

        if injection.is_injection:
            return {"guardrail_allowed": False}

        scope = await validate_scope(llm, query)

        return {"guardrail_allowed": scope.is_allowed}

    except Exception:
        return {"guardrail_allowed": False}