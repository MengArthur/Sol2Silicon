"""Thin MCP client used by the inspection system to talk to the hardware-acceleration subsystem.

The MCP server (hw/mcp_server.py) is started as a subprocess over stdio, or reached over HTTP when
SOLAR_MCP_URL is set (e.g. http://localhost:8765/mcp).
"""
import asyncio
import json
import os
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "hw" / "mcp_server.py"


async def _call(tool, args):
    from mcp import ClientSession
    url = os.environ.get("SOLAR_MCP_URL")
    if url:
        from mcp.client.streamable_http import streamablehttp_client
        ctx = streamablehttp_client(url)
    else:
        from mcp import StdioServerParameters
        from mcp.client.stdio import stdio_client
        ctx = stdio_client(StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=dict(os.environ)),
                           **({"errlog": _ERRLOG["f"]} if _ERRLOG["f"] else {}))
    async with ctx as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            res = await s.call_tool(tool, args or {})
            if res.isError:
                return {"error": " ".join(getattr(c, "text", "") for c in res.content)}
            if getattr(res, "structuredContent", None) is not None:
                sc = res.structuredContent
                return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
            texts = [c.text for c in res.content if getattr(c, "type", "") == "text"]
            try:
                parsed = [json.loads(t) for t in texts]
            except ValueError:
                return {"text": "\n".join(texts)}
            return parsed[0] if len(parsed) == 1 else parsed


def _flat(e):
    """The real errors inside an anyio/asyncio ExceptionGroup."""
    subs = getattr(e, "exceptions", None)
    return [x for s in subs for x in _flat(s)] if subs else [e]


def call_tool(tool, args=None):
    """Blocking call of one MCP tool; returns the decoded result, or {"error": ...} with the real reason
    (also the MCP server's own stderr) instead of letting the web page fail with HTTP 500."""
    import tempfile
    log = Path(tempfile.gettempdir()) / "solar_mcp_stderr.txt"
    try:
        with open(log, "w", encoding="utf-8") as errlog:
            _ERRLOG["f"] = errlog
            return asyncio.run(_call(tool, args))
    except Exception as e:                       # noqa: BLE001
        why = "；".join(f"{type(x).__name__}: {x}" for x in _flat(e))
        tail = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-6:] if log.exists() else []
        return {"error": f"加速器服務（MCP）呼叫失敗：{why}" + (("｜" + " / ".join(tail)) if tail else "")}
    finally:
        _ERRLOG["f"] = None


_ERRLOG = {"f": None}


if __name__ == "__main__":
    print(json.dumps(call_tool(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}), indent=1)[:3000])
