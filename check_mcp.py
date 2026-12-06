import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent


async def main():
    parameters = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "mcp_server.py")],
        cwd=str(ROOT),
    )

    async with stdio_client(parameters) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            discovery = await session.list_tools()
            names = [tool.name for tool in discovery.tools]
            assert names == ["list_validated_tickets"], names
            print("PASS — only the read-only ticket tool is exposed.")

            result = await session.call_tool(
                "list_validated_tickets",
                arguments={"limit": 10},
            )
            assert not result.isError, result
            # Inspect text blocks without depending on their formatting.
            text = "\n".join(
                block.text
                for block in result.content
                if block.type == "text"
            )
            assert "TKT-9001" in text, "Expected saved fictional ticket."
            print("PASS — ticket retrieved through the MCP protocol.")

            invalid = await session.call_tool(
                "list_validated_tickets",
                arguments={"limit": 101},
            )
            assert invalid.isError, "Invalid limit unexpectedly accepted."
            print("PASS — out-of-range MCP request rejected.")


if __name__ == "__main__":
    asyncio.run(main())
