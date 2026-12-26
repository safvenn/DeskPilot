from evaluation.evaluators.judge import judge

def faithfulness(model, question, answer, evidence):
    if not evidence:
        return None
    return judge(model, "Every material factual claim is supported by the supplied reference policy evidence; no invented claims", question, answer, evidence)
