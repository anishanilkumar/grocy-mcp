"""An MCPServer whose tool errors the model can read.

mcp 2.x passes a tool's error message to the client only when the tool raises
`ToolError`; any other exception reaches the model as a bare "Error executing
tool <name>". These tools (and the apps built on this package) raise ordinary
exceptions with messages written for the model to act on ("No product matches
'milk'. Call search_products first."), as mcp 1.x passed every message on. This
subclass keeps that: an unexpected exception's message is returned as a
`ToolError`, so the model still reads what went wrong and what to do next.
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import Context, MCPServer as _MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError


class MCPServer(_MCPServer):
    async def call_tool(self, name: str, arguments: dict[str, Any], context: Context | None = None) -> Any:
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError as exc:
            cause = exc.__cause__
            if cause is None or isinstance(cause, ToolError):
                raise
            raise ToolError(f"Error executing tool {name}: {cause}") from cause
