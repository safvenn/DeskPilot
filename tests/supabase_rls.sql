-- Run as postgres in the Supabase SQL editor. Compares exact row IDs, reports only counts.
-- Assumes active accounts, self-service reads, direct reports for managers,
-- all leave requests for HR, and IT-category tickets for IT admins.
DO $check$
DECLARE
  actor record;
  expected jsonb;
  actual jsonb;
  target text;
  ids jsonb;
  readable boolean;
  report jsonb := '[]';
BEGIN
  FOR actor IN
    SELECT e.id, e.auth_user_id, r.name AS kind
    FROM public.employees e JOIN public.roles r ON r.id = e.role_id
    WHERE e.is_active AND e.auth_user_id IS NOT NULL
    UNION ALL SELECT NULL, NULL, 'anon'
  LOOP
    SELECT jsonb_build_object(
      'employees', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.employees WHERE actor.kind <> 'anon' AND (id = actor.id)),
      'leave_balances', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.leave_balances WHERE actor.kind <> 'anon' AND (employee_id = actor.id)),
      'it_assets', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.it_assets WHERE actor.kind <> 'anon' AND (assigned_to = actor.id)),
      'leave_requests', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.leave_requests WHERE actor.kind <> 'anon' AND (employee_id = actor.id OR actor.kind = 'hr_admin'
          OR (actor.kind = 'manager' AND employee_id IN
              (SELECT id FROM public.employees WHERE manager_id = actor.id)))),
      'tickets', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.tickets WHERE actor.kind <> 'anon' AND (employee_id = actor.id OR (actor.kind = 'it_admin' AND category = 'IT'))),
      'leave_types', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]')
        FROM public.leave_types WHERE actor.kind <> 'anon' AND (is_active)),
      'roles', '[]'::jsonb,
      'departments', '[]'::jsonb,
      'ticket_comments', '[]'::jsonb,
      'audit_logs', '[]'::jsonb
    ) INTO expected;

    PERFORM set_config('request.jwt.claims', jsonb_build_object(
      'sub', actor.auth_user_id, 'role', CASE WHEN actor.kind = 'anon' THEN 'anon' ELSE 'authenticated' END
    )::text, true);
    IF actor.kind = 'anon' THEN
      SET LOCAL ROLE anon;
    ELSE
      SET LOCAL ROLE authenticated;
    END IF;
    actual := '{}';
    FOR target IN SELECT jsonb_object_keys(expected)
    LOOP
      readable := actor.kind <> 'anon' AND target NOT IN
        ('roles', 'departments', 'audit_logs', 'ticket_comments');
      IF has_table_privilege(format('public.%I', target), 'SELECT') <> readable
        OR has_table_privilege(format('public.%I', target),
          'UPDATE, DELETE, INSERT, TRUNCATE, TRIGGER, REFERENCES') THEN
        RAISE EXCEPTION 'Unexpected table grants for % on %', current_user, target;
      END IF;
      IF readable THEN
        EXECUTE format('SELECT coalesce(jsonb_agg(id ORDER BY id), ''[]'')
          FROM public.%I', target) INTO ids;
      ELSE
        IF has_any_column_privilege(format('public.%I', target), 'SELECT, INSERT, UPDATE') THEN
          RAISE EXCEPTION 'Unexpected column grants for % on %', current_user, target;
        END IF;
        ids := '[]';
      END IF;
      actual := actual || jsonb_build_object(target, ids);
    END LOOP;
    RESET ROLE;

    report := report || jsonb_build_object('role', actor.kind, 'pass', actual = expected,
      'visible', (SELECT jsonb_object_agg(key, jsonb_array_length(value)) FROM jsonb_each(actual)));
  END LOOP;
  PERFORM set_config('deskpilot.results', report::text, true);
END
$check$;

SELECT current_setting('deskpilot.results')::jsonb AS checks,
  (SELECT count(*) FROM pg_tables WHERE schemaname = 'public'
    AND has_table_privilege('anon', format('%I.%I', schemaname, tablename), 'TRUNCATE')) AS anon_truncate,
  (SELECT count(*) FROM pg_tables WHERE schemaname = 'public'
    AND has_table_privilege('authenticated', format('%I.%I', schemaname, tablename), 'TRUNCATE')) AS authenticated_truncate,
  (SELECT jsonb_object_agg(table_name, cols) FROM (
    SELECT table_name, string_agg(column_name, ',') AS cols
    FROM information_schema.column_privileges
    WHERE table_schema = 'public' AND grantee = 'authenticated'
      AND privilege_type = 'INSERT' AND table_name IN ('tickets','leave_requests')
    GROUP BY table_name
  ) AS grants) AS insert_columns;
