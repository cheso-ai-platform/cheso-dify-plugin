"""Dify wrapper for the cheso MCP tool `translate_file`."""

from typing import Any, Generator

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.cheso_mcp import coerce_parameters, invoke_cheso_tool


class TranslateFileTool(Tool):
    def _invoke(
        self, tool_parameters: dict[str, Any]
    ) -> Generator[ToolInvokeMessage, None, None]:
        yield from invoke_cheso_tool(self, "translate_file", coerce_parameters(tool_parameters))
