# DeskPilot database schema

This file documents application table names only. Do not put live rows, employee details, access tokens, or provider credentials in this repository.

## Tables

- `departments`
- `roles`
- `employees`
- `leave_types`
- `leave_balances`
- `leave_requests`
- `it_assets`
- `tickets`
- `ticket_comments`
- `audit_logs`
- `documents`

The migration in `supabase/migrations/20261221105226_harden_deskpilot_access.sql` changes access controls on the existing HR and IT tables. It is not a baseline schema migration. The RAG documents table is defined in `supabase/migrations/20261225120000_rag_documents.sql`.

For a clean setup, provision the application tables and synthetic users in a private development database before applying the access-control migration. Never commit database exports or production data.
