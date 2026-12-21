from app.mcp_server.auth import authorized


def department_tools(mcp):
    @mcp.tool()
    def get_department_details(department_id: str) -> dict:
        """HR admins only. Look up a department name and description by department UUID."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT d.name AS department_name,
                       d.description AS department_description,
                       NULL::uuid AS department_manager_id
                FROM public.departments AS d
                WHERE d.id = %s
                """,
                (department_id,)
            ).fetchone()

        if result is None:
            return {"error": "Department not found"}

        return result
    

    @mcp.tool()
    def get_employees_by_department(department_id: str) -> list:
        """HR admins only. List employee codes, roles and contact details for a department UUID."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT e.employee_code, e.full_name, e.email, r.name AS role_name,
                       e.designation, e.joining_date, e.is_active
                FROM public.employees AS e
                LEFT JOIN public.roles AS r ON r.id = e.role_id
                WHERE e.department_id = %s
                """,
                (department_id,)
            ).fetchall()

        return result
