# DeskPilot web frontend

This is a plain HTML, CSS and JavaScript client. The local server uses Node.js built-ins. No package installation or build step is needed to run the UI.

## Start locally

Use Node.js 22 or later. From the DeskPilot repository root in PowerShell, start the existing backend and MCP services if necessary. With a configured Docker Compose environment and the DeskPilot image built, run

```powershell
docker compose up -d backend mcp
node .\frontend2\server.mjs
```

Open [DeskPilot](http://127.0.0.1:8502). Keep the terminal open. Press Ctrl+C to stop the frontend.

The default backend is `http://127.0.0.1:8000`. If you already have FastAPI and MCP running, only the Node command is needed. To change the ports, set `$env:PORT` and `$env:DESKPILOT_API_URL` in the shell before starting Node. Use a trusted API origin without a path prefix.

The server binds to loopback and forwards the required `/api` routes to FastAPI. This keeps browser requests on one origin without changing backend CORS or Docker settings. Opening the HTML file directly only previews the interface. The local server is intended for development.

## Use the workspace

- Sign in with a work account. The frontend gets the role from `/auth/me`. The current tab stores the bearer token and email in session storage. Sign out to clear them. The password is never saved by the app.
- Use Enter to send on desktop, Shift+Enter for a new line, or tap the arrow on mobile. Open the prompt library for editable questions.
- Record a voice question with the microphone, stop to review it, then send or discard it. The plus menu also accepts audio files up to 10 MB. Allow microphone access on localhost. Playback controls are available if the browser blocks autoplay.
- Review, edit, approve or reject pending requests. A decision covers the full list. Edits return to review. Reloading checks the server for pending approvals.
- Search recent chats with Ctrl+K or Cmd+K. The transcript list lives in memory until refresh or sign-out. New chat starts a clean view. The backend retains one conversation per account.

## HR administration

Only `hr_admin` sees the two additional pages. FastAPI enforces permissions on each privileged request.

- **Knowledge base** accepts a PDF or CSV, one at a time. Keep the original file. Filter by title, filename or file type, inspect metadata and confirm deletions. Test retrieval searches indexed passages and shows returned scores, sources and metadata. The backend currently ignores the threshold parameter, so the controls cover candidate and result counts.
- **Register user** requires a department UUID. A manager's employee UUID is optional. Obtain these IDs from the existing employee directory or database. The current API provides no department or manager list. The server assigns the employee role.

## Verification

From the repository root, run the server checks with Node and the browser checks with Playwright and Chrome available. The browser test resolves the `playwright` package or a module directory specified in `PW_MODULE`. Playwright is only a test dependency.

```powershell
node --test .\frontend2\server.test.mjs
node .\frontend2\browser.test.cjs
```

The server tests use in-memory HTTP streams. The browser tests intercept requests, use synthetic account and policy data, and simulate microphone input. Neither suite writes to a live backend. A live integration check still requires the configured services and valid accounts.

