"""Run a checked-in CAD script through the free local FreeCAD MCP bridge."""
import asyncio
import json
import sys
import argparse
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]

async def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('script')
    parser.add_argument('--headless',action='store_true')
    parser.add_argument('--timeout',type=float,default=120)
    args=parser.parse_args()
    script = (ROOT / args.script).resolve()
    if not script.is_relative_to(ROOT / "tools/freecad"):
        raise ValueError("Expected a project FreeCAD script")
    headless = args.headless
    extra = ['--freecadcmd','C:/Users/kimga/AppData/Local/Programs/FreeCADPortable/FreeCAD_1.1.4-Windows-x86_64-py311/bin/freecadcmd.exe'] if headless else []
    params = StdioServerParameters(command=sys.executable,
        args=[str(ROOT / "tools/freecad/launch_mcp.py"), "--host", "127.0.0.1"]+extra, cwd=str(ROOT))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=args.timeout+30) as session:
            await session.initialize()
            if not headless:
                health = await session.call_tool("get_rpc_status", {})
                if health.is_error:raise RuntimeError("Start FreeCAD with Start-FreeCAD.cmd first")
            arguments={"code":script.read_text(encoding='utf-8'),"timeout":args.timeout}
            if not headless:arguments['include_screenshot']=False
            result = await session.call_tool('execute_code_headless' if headless else 'execute_code',arguments)
            for block in result.content:
                if getattr(block, "type", "") == "text":
                    print(block.text)
            if result.is_error:
                raise RuntimeError("FreeCAD script failed")

if __name__ == "__main__":
    asyncio.run(main())
