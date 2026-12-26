from evaluation.evaluators.judge import judge

def correctness(model, question, answer, facts):
    if not facts:
        return None
    return judge(model, "Answer correctly conveys all expected facts in context without contradictions", question, answer, facts)
