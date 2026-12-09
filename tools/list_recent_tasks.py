"""Dify wrapper for the cheso MCP tool `list_recent_tasks`."""

from typing import Any, Generator

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.cheso_mcp import invoke_cheso_tool


class ListRecentTasksTool(Tool):
    def _invoke(
        self, tool_parameters: dict[str, Any]
    ) -> Generator[ToolInvokeMessage, None, None]:
        yield from invoke_cheso_tool(self, "list_recent_tasks", tool_parameters)
