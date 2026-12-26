from evaluation.evaluators.judge import judge

def relevancy(model, question, answer):
    return judge(model, "Answer directly addresses the question without irrelevant material", question, answer, None)
