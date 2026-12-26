from langchain_mcp_adapters.client import MultiServerMCPClient


async def get_mcp_tools(access_token: str):

    client = MultiServerMCPClient({
        "deskpilot": {
            "url": "http://localhost:8001/mcp",
            "transport": "streamable_http",
            "headers": {
                "Authorization": f"Bearer {access_token}"
            }
        }
    })

    return await client.get_tools()
