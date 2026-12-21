from app.mcp_server.auth import self_service


def asset_tools(mcp):
    @mcp.tool()
    def list_it_assets() -> list:
        """List my assigned equipment, including asset codes and status. No arguments needed."""
        with self_service(mcp) as (cur, employee):
            cur.execute(
                """SELECT id, asset_code, asset_name, asset_type, assigned_at, status
                   FROM public.it_assets WHERE assigned_to = %s ORDER BY asset_code""",
                (employee["id"],),
            )
            return cur.fetchall()
