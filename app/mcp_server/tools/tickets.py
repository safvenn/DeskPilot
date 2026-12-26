from typing import Literal

from app.mcp_server.slack import notify_ticket
from app.mcp_server.auth import authorized, self_service


def ticket_tools(mcp):
    @mcp.tool()
    def get_all_tickets() -> list:
        """HR admins only. List all tickets across categories without comments."""

        with authorized(mcp, roles=("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT t.id AS ticket_id, t.ticket_number, t.category, t.priority,
                       t.title, t.description, t.status,
                       e.full_name AS employee_name, d.name AS department_name,
                       t.created_at, t.updated_at
                FROM public.tickets AS t
                JOIN public.employees AS e ON e.id = t.employee_id
                JOIN public.departments AS d ON d.id = e.department_id
                """,
            ).fetchall()

        return result

    @mcp.tool()
    def get_my_tickets(include_comments: bool = True) -> list:
        """List my tickets, including those without comments. Set include_comments
        to false for one row per ticket. Otherwise group public replies by ticket_id.
        """
        if not include_comments:
            with self_service(mcp) as (cur, employee):
                cur.execute(
                    """SELECT id AS ticket_id, ticket_number, title, description, category,
                              priority, status, created_at, updated_at
                       FROM public.tickets WHERE employee_id = %s ORDER BY created_at DESC""",
                    (employee["id"],),
                )
                return cur.fetchall()

        with authorized(mcp) as (conn, employee):

            result = conn.execute(
                """
                SELECT t.id AS ticket_id, t.ticket_number, t.category, t.priority,
                       t.title, t.description, t.status,
                       e.full_name AS employee_name, d.name AS department_name,
                       t.created_at, t.updated_at, c.message AS comment_message,
                       c.created_at AS commented_at, c.is_internal, c.author_id
                FROM public.tickets AS t
                JOIN public.employees AS e ON e.id = t.employee_id
                JOIN public.departments AS d ON d.id = e.department_id
                LEFT JOIN public.ticket_comments AS c ON c.ticket_id = t.id AND NOT c.is_internal
                WHERE e.auth_user_id = %s
                """,
                (employee["auth_user_id"],)
            ).fetchall()

        return result

    @mcp.tool()
    def get_by_category(category: Literal["IT", "HR"]) -> list:
        """List tickets and comments for a team. IT admins can request IT only. HR admins can request IT or HR."""

        with authorized(mcp, roles=("hr_admin", "it_admin") if category == "IT" else ("hr_admin",)) as (conn, _):

            result = conn.execute(
                """
                SELECT t.id AS ticket_id, t.ticket_number, t.category, t.priority,
                       t.title, t.description, t.status,
                       e.full_name AS employee_name, d.name AS department_name,
                       t.created_at, t.updated_at, c.message AS comment_message,
                       c.created_at AS commented_at, c.is_internal, c.author_id
                FROM public.tickets AS t
                JOIN public.employees AS e ON e.id = t.employee_id
                JOIN public.departments AS d ON d.id = e.department_id
                LEFT JOIN public.ticket_comments AS c ON c.ticket_id = t.id
                WHERE t.category = %s
                """,
                (category,)
            ).fetchall()

        return result

    @mcp.tool()
    def create_ticket(
        title: str, description: str, category: Literal["IT", "HR"],
        priority: Literal["low", "medium", "high", "critical"] = "medium",
    ) -> dict:
        """Open a new IT or HR ticket for the signed-in user. Use a short title and
        describe the problem. Priority defaults to medium. Return the ticket_id."""
        with self_service(mcp) as (cur, employee):
            cur.execute(
                """INSERT INTO public.tickets (employee_id, title, description, category, priority)
                   VALUES (%s, %s, %s, %s, %s)
                   RETURNING id AS ticket_id, ticket_number, title, description, category, priority,
                             status, created_at, updated_at""",
                (employee["id"], title, description, category, priority),
            )
            ticket = cur.fetchone()
        ticket["slack_notification"] = notify_ticket(ticket["ticket_number"], category, priority)
        return ticket

    @mcp.tool()
    def update_ticket_status(ticket_id: str, status: Literal["open", "in_progress", "resolved", "closed"]) -> dict:
        """Change a ticket using its ticket_id UUID. IT admins can update IT tickets only. HR admins can update either category."""

        with authorized(mcp, roles=("hr_admin", "it_admin")) as (conn, employee):

            result = conn.execute(
                """
                UPDATE public.tickets
                SET status = %s, updated_at = NOW()
                WHERE id = %s AND (category = 'IT' OR %s = 'hr_admin')
                RETURNING id AS ticket_id, title, description, category,
                          status, created_at, updated_at
                """,
                (status, ticket_id, employee["role"])
            ).fetchone()

        if result is None:
            return {"error": "Ticket not found or failed to update"}

        return result

        
