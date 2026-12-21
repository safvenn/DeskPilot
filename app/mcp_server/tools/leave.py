from contextlib import contextmanager
from datetime import date
from typing import Literal

from psycopg.rows import dict_row

from app.mcp_server.auth import authorized, self_service


@contextmanager
def leave_employee(mcp, employee_code):
    """Use row-level security for personal requests and check explicit codes."""
    if employee_code is None:
        with self_service(mcp) as (cur, employee):
            yield cur, employee["id"]
        return

    with authorized(mcp, employee_code=employee_code) as (conn, _):
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id FROM public.employees WHERE employee_code = %s", (employee_code,))
            employee = cur.fetchone()
            if not employee:
                raise ValueError("Employee not found")
            yield cur, employee["id"]


def leave_tools(mcp):
    @mcp.tool()
    def get_leave_history(employee_id: str | None = None) -> list:
        """List my leave dates, days, request IDs and statuses, newest first.
        Omit employee_id for yourself. HR can supply another employee's code.
        """
        with leave_employee(mcp, employee_id) as (cur, owner):
            cur.execute(
                """SELECT lr.id, lr.leave_type_id, t.name AS leave_type,
                          lr.start_date, lr.end_date, lr.total_days, lr.status
                   FROM public.leave_requests AS lr
                   LEFT JOIN public.leave_types AS t ON t.id = lr.leave_type_id
                   WHERE lr.employee_id = %s ORDER BY lr.created_at DESC""",
                (owner,),
            )
            return cur.fetchall()

    @mcp.tool()
    def get_leave_balance(employee_id: str | None = None) -> list:
        """Show remaining days by year and leave type. Use the requested year.
        Omit employee_id for yourself. HR can supply another employee's code.
        """
        with leave_employee(mcp, employee_id) as (cur, owner):
            cur.execute(
                """SELECT b.year, t.name AS leave_type, b.remaining_days AS balance
                   FROM public.leave_balances AS b
                   JOIN public.leave_types AS t ON t.id = b.leave_type_id
                   WHERE b.employee_id = %s ORDER BY b.year DESC, t.name""",
                (owner,),
            )
            return cur.fetchall()

    @mcp.tool()
    def get_leave_types() -> list:
        """List active leave types and their IDs for apply_leave."""
        with self_service(mcp) as (cur, _):
            cur.execute(
                """SELECT id, name AS leave_type, description
                   FROM public.leave_types WHERE is_active ORDER BY name"""
            )
            return cur.fetchall()

    @mcp.tool()
    def get_leave_status(employee_id: str) -> list:
        """Look up request IDs and statuses by employee UUID. For personal status questions use get_leave_history instead."""

        with authorized(mcp, employee_id=employee_id) as (conn, _):

            result = conn.execute(
                """
                SELECT lr.id, lr.status
                FROM public.leave_requests AS lr
                WHERE lr.employee_id = %s
                """,
                (employee_id,)
            ).fetchall()

        return result

    @mcp.tool()
    def get_leave_requests(status: Literal["pending", "approved", "rejected", "cancelled"]) -> list:
        """HR admins only. List employee requests by status. Use id as leave_id when reviewing a request."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT lr.id, e.employee_code, t.name AS leave_type,
                       lr.start_date, lr.end_date, lr.status
                FROM public.leave_requests AS lr
                JOIN public.employees AS e ON e.id = lr.employee_id
                JOIN public.leave_types AS t ON t.id = lr.leave_type_id
                WHERE lr.status = LOWER(%s)
                """,
                (status,)
            ).fetchall()

        return result

    @mcp.tool()
    def apply_leave(
        leave_type: str,
        start_date: date,
        end_date: date,
        reason: str | None = None,
        employee_id: str | None = None,
    ) -> dict:
        """Submit a leave request. Use the exact name or ID from get_leave_types.
        Supply YYYY-MM-DD dates. Both dates and weekends count. Use the same date
        twice for one day. Omit employee_id for yourself. HR can supply another
        employee's code. The returned status indicates whether approval is pending.
        """
        with leave_employee(mcp, employee_id) as (cur, owner):
            if end_date < start_date:
                raise ValueError("End date cannot precede start date")
            days = (end_date - start_date).days + 1
            cur.execute(
                """INSERT INTO public.leave_requests
                       (employee_id, leave_type_id, start_date, end_date, total_days, reason)
                   SELECT %s, t.id, %s, %s, %s, %s
                   FROM public.leave_types AS t
                   WHERE t.is_active AND (t.name = %s OR t.id::text = %s)
                   ORDER BY (t.id::text = %s) DESC LIMIT 1
                   RETURNING id AS leave_id, status, total_days""",
                (owner, start_date, end_date, days, reason, leave_type, leave_type, leave_type),
            )
            result = cur.fetchone()
            if not result:
                raise ValueError("Unknown or inactive leave type")
            return result

    @mcp.tool()
    def update_leave_status(leave_id: str, status: str) -> dict:
        """HR admins only. Use a request UUID from get_leave_requests. Set status to approved or rejected for a review."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                UPDATE public.leave_requests
                SET status = LOWER(%s)
                WHERE id = %s
                RETURNING id
                """,
                (status, leave_id)
            ).fetchone()

        if result is None:
            return {"error": "Unable to update leave status"}

        return {"message": "Leave status updated successfully", "leave_id": result["id"]}
