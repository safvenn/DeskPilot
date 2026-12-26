"""Employee persistence. Callers own the transaction."""


def active_role(conn, user_id):
    return conn.execute(
        """
        SELECT r.name
        FROM public.employees AS e
        JOIN public.roles AS r ON r.id = e.role_id
        WHERE e.auth_user_id = %s AND e.is_active
        """,
        (user_id,),
    ).fetchone()


def insert_employee(conn, data, email):
    return conn.execute(
        """
        INSERT INTO public.employees
            (employee_code, full_name, email, department_id, role_id,
             designation, joining_date, manager_id)
        SELECT %s, %s, %s, %s, r.id, %s, %s, %s
        FROM public.roles AS r WHERE r.name = 'employee'
        RETURNING id
        """,
        (data.employee_code, data.full_name, email, data.department_id,
         data.designation, data.joining_date, data.manager_id),
    ).fetchone()


def link_login(conn, user_id, employee_id):
    return conn.execute(
        "UPDATE public.employees SET auth_user_id = %s WHERE id = %s",
        (user_id, employee_id),
    )
