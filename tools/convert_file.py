"""Dify wrapper for the cheso MCP tool `convert_file`."""

from typing import Any, Generator

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.cheso_mcp import coerce_parameters, invoke_cheso_tool


class ConvertFileTool(Tool):
    def _invoke(
        self, tool_parameters: dict[str, Any]
    ) -> Generator[ToolInvokeMessage, None, None]:
        yield from invoke_cheso_tool(self, "convert_file", coerce_parameters(tool_parameters))
