"""Verify the local FreeCAD MCP and build the initial stock model."""
import asyncio
import json
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def run():
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "tools/freecad/launch_mcp.py"), "--host", "127.0.0.1"],
        cwd=str(ROOT),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=180) as session:
            init = await session.initialize()
            catalog = await session.list_tools()
            health = await session.call_tool("get_rpc_status", {})
            assert not health.is_error, "FreeCAD RPC health check failed"
            code = (ROOT / "tools/freecad/create_stock.py").read_text(encoding="utf-8")
            result = await session.call_tool("execute_code", {"code": code, "include_screenshot": False, "timeout": 120})
            report = {
                "server": init.server_info.name,
                "tool_names": [tool.name for tool in catalog.tools],
                "health": [block.text for block in health.content if getattr(block, "type", "") == "text"],
                "execution_is_error": bool(result.is_error),
                "execution": [block.text for block in result.content if getattr(block, "type", "") == "text"],
                "hosted_api_used": False,
            }
            (ROOT / "output/freecad/mcp_probe.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            assert not result.is_error, "FreeCAD execution failed"


if __name__ == "__main__":
    asyncio.run(run())
