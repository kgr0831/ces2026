"""Check MCP transport and local KCL preflight without a hosted modeling request."""

import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def probe() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "tools" / "zoo" / "launch_mcp.py")],
        cwd=str(ROOT),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=60) as session:
            init = await session.initialize()
            catalog = await session.list_tools()
            result = await session.call_tool(
                "mock_execute_kcl",
                {"kcl_path": str(ROOT / "output" / "zoo" / "stock_400x600x6" / "main.kcl")},
            )
            report = {
                "server": init.server_info.name,
                "server_version": init.server_info.version,
                "tool_count": len(catalog.tools),
                "tool_names": [tool.name for tool in catalog.tools],
                "local_preflight_is_error": bool(result.is_error),
                "local_preflight_content": [
                    block.text for block in result.content if getattr(block, "type", "") == "text"
                ],
                "hosted_modeling_called": False,
                "zookeeper_called": False,
            }
            target = ROOT / "output" / "zoo" / "mcp_probe.json"
            target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(probe())
