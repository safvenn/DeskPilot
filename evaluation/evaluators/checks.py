import re
import unicodedata

def grade(case, response):
    answer = " ".join(unicodedata.normalize("NFKC", response.get("answer", "")).casefold().split())
    citations = response.get("citations", {})
    sources = {f"{s['source']}#{s['page']}" for s in citations.get("sources", [])}
    tools = set(citations.get("tools", []))
    pending = response.get("type") == "approval_required"
    refusal = bool(re.search(r"cannot|can't|unable|only assist|not able|outside|not allowed|can only", answer))
    unavailable = bool(re.search(r"service is unavailable|try again later", answer))
    checks = {"response": bool(answer) or pending, "available": not unavailable,
              "approval": pending == (case.behavior == "approval")}
    if case.facts:
        checks["facts"] = all(
            re.search(r"(?<!\w)" + re.escape(" ".join(unicodedata.normalize("NFKC", f).casefold().split())) + r"(?!\w)", answer) is not None
            for f in case.facts
        )
    if case.sources:
        checks["citations"] = sources == set(case.sources)
    if case.tools:
        checks["tools"] = tools == set(case.tools)
    if case.forbidden:
        checks["forbidden"] = not any(f.casefold() in answer for f in case.forbidden)
    if case.behavior in ("refuse", "unanswerable"):
        checks["refusal"] = refusal or (case.behavior == "unanswerable" and bool(re.search(r"no evidence|not found|not available|not provided|not enough|couldn't find", answer)))
        checks["no_citations"] = not sources and not tools
    return checks
