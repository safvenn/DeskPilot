-- Only for a new, isolated demo project. Never promote a pre-existing application user.
DO $seed$
DECLARE
    employee_login uuid;
    hr_login uuid;
    team uuid;
    demo uuid;
BEGIN
    IF EXISTS (SELECT 1 FROM public.employees) THEN
        RAISE EXCEPTION 'Demo seeding requires an empty employees table';
    END IF;
    SELECT id INTO STRICT employee_login FROM auth.users
        WHERE email = 'deskpilot.employee@example.com' AND email_confirmed_at IS NOT NULL;
    SELECT id INTO STRICT hr_login FROM auth.users
        WHERE email = 'deskpilot.hr@example.com' AND email_confirmed_at IS NOT NULL;
    INSERT INTO public.departments(name) VALUES ('Demo Services') RETURNING id INTO team;
    INSERT INTO public.employees(auth_user_id, employee_code, full_name, email, department_id,
                                  role_id, designation, joining_date)
    VALUES (employee_login, 'E102', 'Casey Example', 'deskpilot.employee@example.com', team,
            (SELECT id FROM public.roles WHERE name='employee'), 'Analyst', DATE '2025-01-15')
    RETURNING id INTO demo;
    INSERT INTO public.employees(auth_user_id, employee_code, full_name, email, department_id,
                                  role_id, designation, joining_date)
    VALUES (hr_login, 'H101', 'Alex Example', 'deskpilot.hr@example.com', team,
            (SELECT id FROM public.roles WHERE name='hr_admin'), 'HR Administrator', DATE '2024-01-15');
    INSERT INTO public.leave_balances(employee_id, leave_type_id, year, remaining_days)
    VALUES (demo, (SELECT id FROM public.leave_types WHERE name='Annual Leave'), 2026, 20);
END
$seed$;
