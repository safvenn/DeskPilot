-- Empty Supabase projects only. Run within scripts.init_database's transaction.
CREATE TABLE public.departments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text UNIQUE NOT NULL, description text
);
CREATE TABLE public.roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text UNIQUE NOT NULL
);
CREATE TABLE public.employees (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    auth_user_id uuid UNIQUE REFERENCES auth.users(id) ON DELETE SET NULL,
    employee_code varchar(20) UNIQUE NOT NULL, full_name text NOT NULL,
    email text UNIQUE NOT NULL,
    department_id uuid NOT NULL REFERENCES public.departments,
    role_id uuid NOT NULL REFERENCES public.roles,
    designation text NOT NULL, joining_date date NOT NULL,
    manager_id uuid REFERENCES public.employees,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.leave_types (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), name text UNIQUE NOT NULL,
    description text, is_active boolean NOT NULL DEFAULT true
);
CREATE TABLE public.leave_balances (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees,
    leave_type_id uuid NOT NULL REFERENCES public.leave_types,
    year integer NOT NULL, remaining_days numeric(7,2) NOT NULL,
    UNIQUE(employee_id, leave_type_id, year)
);
CREATE TABLE public.leave_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees,
    leave_type_id uuid NOT NULL REFERENCES public.leave_types,
    start_date date NOT NULL, end_date date NOT NULL CHECK(end_date >= start_date),
    total_days integer NOT NULL CHECK(total_days = end_date - start_date + 1),
    reason text, status text NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','approved','rejected','cancelled')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.it_assets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), asset_code text UNIQUE NOT NULL,
    asset_name text NOT NULL, asset_type text NOT NULL, assigned_to uuid REFERENCES public.employees,
    assigned_at timestamptz, status text NOT NULL
);
CREATE TABLE public.tickets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_number bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    employee_id uuid NOT NULL REFERENCES public.employees, title text NOT NULL,
    description text NOT NULL, category text NOT NULL CHECK(category IN ('HR','IT')),
    priority text NOT NULL DEFAULT 'medium' CHECK(priority IN ('low','medium','high','critical')),
    status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','in_progress','resolved','closed')),
    created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.ticket_comments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), ticket_id uuid NOT NULL REFERENCES public.tickets,
    author_id uuid NOT NULL REFERENCES public.employees, message text NOT NULL,
    is_internal boolean NOT NULL DEFAULT false, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), employee_id uuid REFERENCES public.employees,
    action text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO public.roles(name) VALUES ('employee'), ('manager'), ('hr_admin'), ('it_admin');
INSERT INTO public.leave_types(name) VALUES ('Annual Leave'), ('Sick Leave'), ('Casual Leave');

-- Role and direct-report checks must not depend on client access to roles or employee lists.
CREATE SCHEMA deskpilot_access;
REVOKE ALL ON SCHEMA deskpilot_access FROM PUBLIC;
GRANT USAGE ON SCHEMA deskpilot_access TO authenticated;
CREATE FUNCTION deskpilot_access.can_read(target uuid, resource text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.employees e JOIN public.roles r ON e.role_id = r.id
        WHERE e.auth_user_id = (SELECT auth.uid()) AND e.is_active AND (
            e.id = target
            OR (resource = 'IT' AND r.name = 'it_admin')
            OR (resource = 'leave' AND (
                r.name = 'hr_admin' OR (r.name = 'manager' AND EXISTS (
                    SELECT 1 FROM public.employees report
                    WHERE report.id = target AND report.manager_id = e.id
                ))
            ))
        )
    )
$$;
REVOKE ALL ON FUNCTION deskpilot_access.can_read(uuid,text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION deskpilot_access.can_read(uuid,text) TO authenticated;

ALTER TABLE public.employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leave_types ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leave_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leave_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.it_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tickets ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_profile ON public.employees FOR SELECT TO authenticated
    USING (auth_user_id = (SELECT auth.uid()) AND is_active);
CREATE POLICY active_types ON public.leave_types FOR SELECT TO authenticated
    USING (is_active AND EXISTS (SELECT 1 FROM public.employees));
CREATE POLICY own_balance ON public.leave_balances FOR SELECT TO authenticated
    USING (employee_id IN (SELECT id FROM public.employees));
CREATE POLICY own_assets ON public.it_assets FOR SELECT TO authenticated
    USING (assigned_to IN (SELECT id FROM public.employees));
CREATE POLICY visible_requests ON public.leave_requests FOR SELECT TO authenticated
    USING (deskpilot_access.can_read(employee_id, 'leave'));
CREATE POLICY request_leave ON public.leave_requests FOR INSERT TO authenticated
    WITH CHECK (employee_id IN (SELECT id FROM public.employees)
        AND leave_type_id IN (SELECT id FROM public.leave_types) AND status = 'pending');
CREATE POLICY visible_tickets ON public.tickets FOR SELECT TO authenticated
    USING (deskpilot_access.can_read(employee_id, category));
CREATE POLICY open_ticket ON public.tickets FOR INSERT TO authenticated
    WITH CHECK (employee_id IN (SELECT id FROM public.employees) AND status = 'open');
