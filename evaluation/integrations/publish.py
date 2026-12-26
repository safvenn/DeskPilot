"""Explicitly publish a Northstar report to LangSmith. No graph calls."""
import argparse
import json
from pathlib import Path
from statistics import mean

from dotenv import load_dotenv
from langsmith import Client

from evaluation.targets.graph import DATA, ROOT


def publish(client, report):
    name = DATA["name"]
    if report["dataset"] != name:
        raise ValueError("Report belongs to a different dataset")
    groups = {}
    for row in report["rows"]:
        groups.setdefault(row["id"], []).append(row)
    cases = [case for case in DATA["cases"]
             if report["model"] == "scripted" or case["kind"] != "outage"]
    if set(groups) != {case["id"] for case in cases}:
        raise ValueError("Case IDs do not match the current suite")
    existing = sync_examples(client)
    return evaluate_report(client, existing, groups, report["model"])


def sync_examples(client):
    name = DATA["name"]
    examples = [{"inputs": {k: case[k] for k in ("id", "question", "followup") if k in case},
                 "outputs": {k: v for k, v in case.items() if k not in ("id", "question", "followup")}}
                for case in DATA["cases"]]
    if client.has_dataset(dataset_name=name):
        dataset = client.read_dataset(dataset_name=name)
    else:
        dataset = client.create_dataset(dataset_name=name, description="Synthetic DeskPilot graph and RAG cases")
    existing = list(client.list_examples(dataset_id=dataset.id))
    expected = {e["inputs"]["id"]: e for e in examples}
    seen = set()
    for item in existing:
        key = item.inputs.get("id")
        if key in seen or expected.get(key) != {"inputs": item.inputs, "outputs": item.outputs}:
            raise ValueError("Dataset differs. Choose a new dataset version before publishing.")
        seen.add(key)
    missing = [ex for key, ex in expected.items() if key not in seen]
    if missing:
        client.create_examples(dataset_id=dataset.id, examples=missing)
        existing = list(client.list_examples(dataset_id=dataset.id))
    if len(existing) != len(expected) or {e.inputs["id"] for e in existing} != set(expected):
        raise ValueError("Incomplete LangSmith dataset. Retry after synchronization.")
    return existing


def evaluate_report(client, existing, groups, model):
    def target(inputs):
        return {"attempts": groups[inputs["id"]]}

    def scores(outputs):
        attempts = outputs["attempts"]
        result = [{"key": "trial_pass_rate", "score": mean(int(a["passed"]) for a in attempts)}]
        for key in sorted({k for a in attempts for k in a["scores"]}):
            result.append({"key": key, "score": mean(a["scores"][key] for a in attempts if key in a["scores"])})
        return result

    return client.evaluate(target, data=[e for e in existing if e.inputs["id"] in groups],
                           evaluators=[scores], experiment_prefix="northstar-v2",
                           metadata={"model": model}, max_concurrency=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    load_dotenv(ROOT.parent / ".env")
    print(publish(Client(), json.loads(parser.parse_args().report.read_text(encoding="utf-8"))))
