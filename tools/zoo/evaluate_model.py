"""Use Zoo MCP's CAD engine once; never invoke Zookeeper or the Agent API."""

import argparse
import asyncio
import base64
from datetime import datetime
import json
import os
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from launch_mcp import load_local_token

ROOT = Path(__file__).resolve().parents[2]


async def evaluate(project: Path) -> None:
    if not load_local_token():
        raise SystemExit("Zoo token missing. Run tools\\zoo\\Set-ZooToken.cmd first.")
    if not project.is_file() or project.suffix.lower() != ".kcl":
        raise SystemExit("Provide an existing .kcl source file.")
    destination = ROOT / "output" / "zoo" / ("mcp_run_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    destination.mkdir(parents=True)
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "tools" / "zoo" / "launch_mcp.py")],
        cwd=str(ROOT),
    )
    with open(os.devnull, "w", encoding="utf-8") as quiet_server_logs:
        async with stdio_client(params, errlog=quiet_server_logs) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=180) as session:
                await session.initialize()
                result = await session.call_tool(
                    "evaluate_kcl",
                    {
                        "kcl_path": str(project),
                        "snapshot_request": {
                            "views": ["top", "front", "isometric"],
                            "highlight_edges": True,
                            "max_image_dimension": 1200,
                        },
                        "physical_properties_request": {
                            "properties": ["volume", "surface_area", "bounding_box"],
                            "unit_volume": "mm3",
                            "unit_area": "mm2",
                            "unit_length": "mm",
                        },
                        "exports": [
                            {"format": "step", "destination_dir": str(destination / "step")}
                        ],
                    },
                )
                data = result.structured_content or {}
                images = []
                for block in result.content:
                    if getattr(block, "type", "") != "image":
                        continue
                    image_bytes = block.data
                    if isinstance(image_bytes, str):
                        image_bytes = base64.b64decode(image_bytes)
                    elif not image_bytes.startswith(b"\x89PNG"):
                        image_bytes = base64.b64decode(image_bytes)
                    image_path = destination / ("cad_views_" + str(len(images) + 1) + ".png")
                    image_path.write_bytes(image_bytes)
                    images.append(str(image_path))
                report = {
                    "source": str(project),
                    "zookeeper_called": False,
                    "hosted_cad_engine_called": True,
                    "protocol_error": bool(result.is_error),
                    "result": data,
                    "images": images,
                }
                report_path = destination / "evaluation.json"
                report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps({
                    "report": str(report_path),
                    "execution_ok": data.get("ok", False),
                    "mock_preflight": data.get("mock_preflight", {}).get("status"),
                    "real_execution": data.get("real_execution", {}).get("status"),
                    "images": images,
                    "exports": data.get("exports", []),
                    "inspection": data.get("inspection", {}),
                }, ensure_ascii=False, indent=2))
                if result.is_error or not data.get("ok", False):
                    raise SystemExit("Zoo CAD evaluation failed. Inspect the saved report; no AI fallback was used.")


if __name__ == "__main__":
    raise SystemExit("Zoo API execution is disabled: use the fully local FreeCAD workflow.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    asyncio.run(evaluate(args.project.resolve()))
