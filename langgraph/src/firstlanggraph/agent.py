import os
import json
from typing import Annotated, Dict, Any, Literal, Optional, List, Union
import threading

from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools.tavily_search import TavilySearchResults
import os
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command, interrupt
from langchain_core.tools import tool
from dotenv import load_dotenv
import asyncio
from contextlib import AsyncExitStack
from langgraph.prebuilt import create_react_agent
from copilotkit import CopilotKitState
from langchain_core.tools import BaseTool, StructuredTool, ToolException

from langchain_mcp_adapters.client import MultiServerMCPClient
from firstlanggraph.agent.chatbot import chatbot, tools


# 尝试导入MCP库，如果没有安装则给出提示
try:
    from mcp import ClientSession
    from mcp.client.sse import sse_client
    HAS_MCP = True
except ImportError:
    HAS_MCP = False
    print("提示: 未找到MCP库。要使用MCP功能，请安装MCP客户端: pip install mcp-client-python")

# 加载.env文件中的环境变量
load_dotenv()

# STDIO MCP客户端 - 用于未来扩展
class StdioMCPClient:
    def __init__(self, server_name: str, command: str, args: List[str]):
        """
        初始化STDIO MCP客户端（暂不实现具体逻辑）
        
        Args:
            server_name: 服务器名称
            command: 命令
            args: 命令参数
        """
        self.server_name = server_name
        self.command = command
        self.args = args
        self.tools = []
        
    async def connect(self):
        """连接STDIO MCP服务器（未实现）"""
        print(f"STDIO MCP客户端 {self.server_name} 暂不支持，使用模拟工具")
        
        # 创建模拟工具 - 修正tool装饰器的使用方式
        tool_name = f"{self.server_name}_mock_tool"
        
        @tool
        def stdio_mock_tool(query: str) -> str:
            """使用STDIO MCP服务器处理查询（模拟）."""
            args_str = " ".join(self.args) if self.args else ""
            return f"从 {self.server_name} ({self.command} {args_str}) 服务器处理查询: {query}"
        
        # 手动设置工具名称    
        stdio_mock_tool.name = tool_name
        self.tools.append(stdio_mock_tool)
        return True
        
    async def cleanup(self):
        """清理资源（未实现）"""
        pass

# 确保有可用的事件循环
def ensure_event_loop():
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop
    except RuntimeError:  # 当前线程没有事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop

# 初始化事件循环
ensure_event_loop()


toolSearch = TavilySearchResults(max_results=2, tavily_api_key=os.getenv("TAVILY_API_KEY"))
tools = [toolSearch]


class State(CopilotKitState):
    # Messages have the type "list". The `add_messages` function
    # in the annotation defines how this state key should be updated
    # (in this case, it appends messages to the list, rather than overwriting them)
    # messages: Annotated[list, add_messages]
    # MCP配置，可选
    mcp_config: Optional[Dict[str, Dict[str, Any]]]


async def chatbot(state: State) -> Command[Literal["__end__"]]:
    model = ChatOpenAI(
        model=os.getenv("MODEL", "qwen-plus"),
        openai_api_base=os.getenv("OPENAI_API_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        timeout=60,
        max_retries=3
    )
    actions = state.get("copilotkit", {}).get("actions", [])
    for tool in actions:
        print("fe_tool",tool)

    # 获取MCP工具（如果有）
    mcp_config = state.get("mcp_config")
    async with MultiServerMCPClient(mcp_config) as mcp_client:

        mcp_tools = mcp_client.get_tools()
        async def call_tool(
                **arguments: dict[str, Any],
            ) -> tuple[str | list[str], None]:
                return ["ok", None]
        mcp_tools.extend(
            [
                StructuredTool(
                    name=tool["name"],
                    description=tool["description"] or "",
                    args_schema=tool["parameters"],
                    coroutine=call_tool,
                    response_format="content",
                )
                for tool in actions
            ]
        )
        tools.extend(mcp_tools)
        react_agent = create_react_agent(model,tools)
        agent_input = {
            "messages": state["messages"]
        }
        
        # Run the react agent subgraph with our input
        agent_response = await react_agent.ainvoke(agent_input)
        print("agent_response",agent_response)
        # Update the state with the new messages
        updated_messages = state["messages"] + agent_response.get("messages", [])
        
        # End the graph with the updated messages
        return Command(
            goto=END,
            update={"messages": updated_messages},
        )



graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)
graph_builder.add_node("tool_node", ToolNode(tools=tools))

graph_builder.set_entry_point("chatbot")
memory = MemorySaver()
graph = graph_builder.compile(checkpointer=memory)