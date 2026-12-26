# Supabase development setup

Use a private Supabase project and a direct or session-pooled PostgreSQL connection as the database owner. Put the connection string in the ignored root `.env` as `DATABASE_URL`. The script requires TLS. The API uses Supabase Auth and the server-side key for account registration. Never expose this key to browser code.

## First installation

1. For a demo, use a fresh project. In Supabase Authentication, create and confirm two test users, `deskpilot.hr@example.com` and `deskpilot.employee@example.com`. Choose unique passwords and use the admin confirmation option. These fictional addresses cannot receive email.
2. Run `python -m scripts.init_database --seed-demo`. Without demo accounts, run `python -m scripts.init_database` for an empty schema and link your own authorized employees separately.
3. The [baseline](supabase/baseline.sql) creates roles, departments, employees, leave types, balances, requests, IT assets, tickets, comments and audit logs. The script applies the access-control and document migrations in the same transaction. It stops on a partial baseline. It leaves existing employee rows alone and rejects demo seeding on previously installed projects.
4. The [optional seed](supabase/seed_demo.sql) links the confirmed logins to synthetic employees H101 (HR administrator) and E102 (analyst with 20 annual leave days left for 2026). If either login is missing, the transaction rolls back. No passwords or access tokens are seeded.
5. Run [the access checks](tests/supabase_rls.sql) as the database owner in the SQL editor. Each role should report `pass = true`. Both truncate counts should be zero.

## Run the demo

Run `python -m evaluation.utils.build_astervale` and upload the three PDFs under `evaluation/reports/astervale/` through the HR account. Use a dedicated empty Qdrant collection for this demo. Confirm the employee sees their own balance and the HR account can request E102 by code.

For the authenticated benchmark, obtain a short-lived token with `POST /auth/login` using the synthetic employee email and password. Save it as `DESKPILOT_EVAL_TOKEN` in the ignored `.env`. Never paste a password or token into a chat prompt, issue or screenshot.

## Access model

The server verifies the bearer token and the linked active employee. Self-service tools set the authenticated role and claims for one transaction. The baseline limits profiles, assets and balances to the employee. Managers can read direct reports' leave requests, HR can review leave requests, and IT administrators can read IT tickets. Role checks for privileged MCP operations run separately on the server. Checkpoints use the separate `deskpilot_memory` schema.

The installer targets Supabase with its existing Auth schema and built-in roles. Review the migrations before applying them to any shared project. Existing complete baselines keep their own row policies. Never use production data as test fixtures.
