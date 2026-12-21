from app.mcp_server.auth import authorized, self_service


def employee_tools(mcp):
    @mcp.tool()
    def get_employee_details(employee_id: str | None = None, email: str | None = None) -> dict:
        """Omit employee_id for my profile. Supply an employee code for role and
        department details. Only HR admins can look up other employees.
        The optional email must match the selected employee."""
        if employee_id is None:
            with self_service(mcp) as (_, employee):
                if email and employee["email"] != email:
                    return {"error": "Employee not found"}
                return employee

        with authorized(mcp, employee_code=employee_id) as (conn, _):
            result = conn.execute(
                """
                SELECT e.employee_code, e.full_name, e.email,
                       d.name AS department_name, r.name AS role_name,
                       e.designation, e.joining_date, e.is_active
                FROM public.employees AS e
                LEFT JOIN public.departments AS d ON d.id = e.department_id
                LEFT JOIN public.roles AS r ON r.id = e.role_id
                WHERE e.employee_code = %s AND (%s::text IS NULL OR e.email = %s)
                """,
                (employee_id, email or None, email or None),
            ).fetchone()

        if result is None:
            return {"error": "Employee not found"}

        return result
    

