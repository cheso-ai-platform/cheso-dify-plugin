"""Dify wrapper for the cheso MCP tool `create_task`."""

from typing import Any, Generator

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.cheso_mcp import coerce_parameters, invoke_cheso_tool


class CreateTaskTool(Tool):
    def _invoke(
        self, tool_parameters: dict[str, Any]
    ) -> Generator[ToolInvokeMessage, None, None]:
        yield from invoke_cheso_tool(self, "create_task", coerce_parameters(tool_parameters))
