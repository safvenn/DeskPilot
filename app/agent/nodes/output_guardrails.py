def output_guardrail(state: State):

    response = state["final_response"]

    return {
        "final_response": response.model_copy(
            update={"answer": redact_pii(response.answer)}
        )
    }