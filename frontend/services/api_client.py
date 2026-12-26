import os

import httpx


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def request(method, path, *, token=None, **kwargs):
    base = os.getenv("DESKPILOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = httpx.request(method, base + path, headers=headers,
                                 timeout=httpx.Timeout(210, connect=5), **kwargs)
    except (httpx.HTTPError, httpx.InvalidURL):
        raise ApiError(0, "Could not reach DeskPilot. Check the result before retrying.") from None
    status = response.status_code
    if not response.is_success:
        errors = {
            400: "Check the submitted information and try again.",
            401: "Your session expired. Sign in again." if token else "Incorrect email or password.",
            403: "An active account with the required permissions is needed.",
            404: "The requested resource was not found.",
            409: "This request has changed or was already handled. Refresh to check its status.",
            413: "The upload is too large.",
            415: "Choose a PDF or CSV document.",
            422: "Check all required fields and their formats.",
            429: "Too many requests. Please wait before trying again.",
            503: "This service is temporarily unavailable.",
        }
        if path == "/auth/register":
            errors.update({409: "An employee already uses this code or email.",
                           422: "Check the department, manager and password requirements."})
        if path == "/file/upload":
            errors.update({400: "Indexing failed. Check that the file contains readable text.",
                           409: "A document with this name already exists."})
        if path == "/voice/chat":
            errors.update({400: "No speech detected. Try a new recording.",
                           502: "Voice processing failed. Try typing your question."})
        raise ApiError(status, errors.get(status, "DeskPilot could not complete the request."))
    try:
        return response.json()
    except ValueError:
        raise ApiError(502, "DeskPilot returned an unreadable response.") from None
