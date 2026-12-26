from app.mcp_server.auth import authorized, self_service


def profile_for_agent(row):
    """Keep contact details, identifiers and dates out of profile tool output."""
    public_fields = ("department_name", "role_name", "designation", "is_active")
    return {key: row[key] for key in public_fields if key in row} | {"employee_code": "[redacted]"}


def employee_tools(mcp):
    @mcp.tool()
    def get_employee_details(employee_id: str | None = None) -> dict:
        """Omit employee_id for my profile. Supply an employee code for role and
        department details. Only HR admins can look up other employees.
        For HR email searches use get_employee_by_email. EXAMPLE Employee id Format "EMP001" """
        if employee_id is None:
            with self_service(mcp) as (_, employee):
                return profile_for_agent(employee)

        with authorized(mcp, employee_code=employee_id) as (conn, _):
            result = conn.execute(
                """
                SELECT e.employee_code, e.full_name, e.email,
                       d.name AS department_name, r.name AS role_name,
                       e.designation, e.joining_date, e.is_active
                FROM public.employees AS e
                LEFT JOIN public.departments AS d ON d.id = e.department_id
                LEFT JOIN public.roles AS r ON r.id = e.role_id
                WHERE e.employee_code = %s
                """,
                (employee_id,),
            ).fetchone()

        if result is None:
            return {"error": "Employee not found"}

        return profile_for_agent(result)

    @mcp.tool()
    def get_employee_by_email(email: str) -> dict:
        """Search employees by email. HR admins only."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT employee_code, designation, is_active
                FROM public.employees
                WHERE LOWER(email) = LOWER(%s)
                """,
                (email,)
            ).fetchone()

        return result or {"error": "Employee not found"}

    @mcp.tool()
    def get_all_employee_details() -> dict:
        """ return all employee details only hr admins can run this tool"""
        with authorized(mcp, roles=("hr_admin",)) as (conn, _):
            result = conn.execute(
                """
                SELECT e.employee_code, e.full_name, e.email,
                       d.name AS department_name, r.name AS role_name,
                       e.designation, e.joining_date, e.is_active
                FROM public.employees AS e
                LEFT JOIN public.departments AS d ON d.id = e.department_id
                LEFT JOIN public.roles AS r ON r.id = e.role_id
                """
            ).fetchall()

        if result is None:
            return {"error": "Employee not found"}

        return result