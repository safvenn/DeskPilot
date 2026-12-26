from langchain_mcp_adapters.client import MultiServerMCPClient

import os
async def get_mcp_tools(access_token: str):

    client = MultiServerMCPClient({
        "deskpilot": {
            "url": os.getenv(
    "MCP_SERVER_URL",
    "http://localhost:8001/mcp"
),
            "transport": "streamable_http",
            "headers": {
                "Authorization": f"Bearer {access_token}"
            }
        }
    })

    return await client.get_tools()
