-- Retain the existing authenticated RLS workflows. Server roles keep their grants.
SET LOCAL lock_timeout = '5s';

REVOKE ALL PRIVILEGES ON TABLE
  public.employees, public.leave_types, public.leave_balances,
  public.leave_requests, public.it_assets, public.tickets,
  public.departments, public.roles, public.audit_logs, public.ticket_comments
  FROM PUBLIC, anon, authenticated;

GRANT SELECT ON TABLE
  public.employees, public.leave_types, public.leave_balances,
  public.leave_requests, public.it_assets, public.tickets
  TO authenticated;

GRANT INSERT (employee_id, leave_type_id, start_date, end_date, total_days, reason)
  ON public.leave_requests TO authenticated;
GRANT INSERT (employee_id, title, description, category, priority)
  ON public.tickets TO authenticated;

-- Identity generation needs no direct client access to nextval or setval.
REVOKE ALL PRIVILEGES ON SEQUENCE public.tickets_ticket_number_seq
  FROM PUBLIC, anon, authenticated;

-- Require explicit grants in future application migrations.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON TABLES FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
  REVOKE ALL ON SEQUENCES FROM anon, authenticated;

-- Keep these tables server-only even if someone grants table privileges later.
-- Replace the corresponding restrictive policy before adding client workflows.
DO $policies$
DECLARE
  target text;
BEGIN
  FOREACH target IN ARRAY ARRAY['audit_logs','departments','roles','ticket_comments']
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', target);
    EXECUTE format('DROP POLICY IF EXISTS deskpilot_server_only ON public.%I', target);
    EXECUTE format(
      'CREATE POLICY deskpilot_server_only ON public.%I AS RESTRICTIVE
       FOR ALL TO anon, authenticated USING (false) WITH CHECK (false)', target);
  END LOOP;
END
$policies$;

DO $verify$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_class c CROSS JOIN (VALUES ('anon'), ('authenticated')) AS r(client)
    WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
      AND (NOT c.relrowsecurity OR has_table_privilege(
        r.client, c.oid, 'TRUNCATE, TRIGGER, REFERENCES, UPDATE, DELETE, INSERT'))
  ) THEN
    RAISE EXCEPTION 'Unexpected table privileges or missing RLS';
  END IF;
END
$verify$;
