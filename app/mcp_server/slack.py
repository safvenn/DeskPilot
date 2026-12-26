"""Optional notification after the database transaction commits."""
import http.client
import json
import os
import re


def notify_ticket(number: int, category: str, priority: str) -> str:
    url = os.getenv("SLACK_TICKET_WEBHOOK_URL", "").strip()
    if not url:
        return "disabled"
    match = re.fullmatch(r"https://hooks\.slack\.com(/services/[\w-]+/[\w-]+/[\w-]+)", url)
    if not match:
        return "invalid_configuration"

    # No free text, names, identifiers of employees, or log output containing the webhook.
    body = json.dumps({"text": f"DeskPilot | {category} ticket #{number} | {priority} priority\n"
                               "Open the authorized ticket queue to review this request."})
    connection = http.client.HTTPSConnection("hooks.slack.com", timeout=4)
    try:
        connection.request("POST", match[1], body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        return "sent" if response.status == 200 and response.read(32).strip() == b"ok" else "failed"
    except (OSError, http.client.HTTPException):
        # A notification problem must never trigger another ticket insert.
        return "failed"
    finally:
        connection.close()
