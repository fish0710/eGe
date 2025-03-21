import os
import json
from typing import Annotated, Dict, Any, Optional, List, Union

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

# 加载.env文件中的环境变量
load_dotenv()

# MCP工具支持
class MultiServerMCPClient:
    def __init__(self, mcp_config: Dict[str, Dict[str, Any]]):
        """
        初始化多服务器MCP客户端
        
        Args:
            mcp_config: MCP配置字典，配置格式可以是:
                1. SSE格式: {server_name: {url: url, transport: "sse"}} 或 {server_name: {name: server_name, serverUrl: url, serverType: "sse"}}
                2. STDIO格式: {server_name: {command: cmd, args: [], transport: "stdio"}} 或 {server_name: {name: server_name, serverType: "stdio", command: cmd, args: []}}
        """
        self.mcp_config = mcp_config
        self.tools = []
    
    async def __aenter__(self):
        """连接到MCP服务器并获取工具"""
        if not self.mcp_config:
            return self
        
        # 在实际环境中，这里会连接到MCP服务器并获取工具
        # 为演示目的，我们创建模拟工具
        for server_name, server_config in self.mcp_config.items():
            # 检查配置类型 - 同时支持新旧两种格式
            server_type = server_config.get("serverType", server_config.get("transport", "sse"))
            
            if server_type == "stdio":
                # STDIO 配置
                command = server_config.get("command", "")
                args = server_config.get("args", [])
                
                # 创建代表STDIO MCP服务器工具的模拟工具
                @tool
                def stdio_mcp_tool(query: str, server_name=server_name, command=command, args=args) -> str:
                    """使用STDIO MCP服务器处理查询."""
                    args_str = " ".join(args) if args else ""
                    return f"从 {server_name} ({command} {args_str}) 服务器处理查询: {query}"
                
                stdio_mcp_tool.name = f"{server_name}_tool"
                self.tools.append(stdio_mcp_tool)
            else:
                # SSE 配置 - 同时支持新旧两种格式
                server_url = server_config.get("serverUrl", server_config.get("url", ""))
                
                @tool
                def sse_mcp_tool(query: str, server_name=server_name, server_url=server_url) -> str:
                    """使用SSE MCP服务器处理查询."""
                    return f"从 {server_name} ({server_url}) 服务器处理查询: {query}"
                
                sse_mcp_tool.name = f"{server_name}_tool"
                self.tools.append(sse_mcp_tool)
        
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """关闭MCP连接"""
        # 在实际环境中，这里会关闭到MCP服务器的连接
        self.tools = []
    
    def get_tools(self):
        """获取MCP工具列表"""
        return self.tools


@tool
def human_assistance(query: str) -> str:
    """Request assistance from a human."""
    human_response = interrupt({"query": query})
    return human_response["data"]


toolSearch = TavilySearchResults(max_results=2, tavily_api_key=os.getenv("TAVILY_API_KEY"))
tools = [toolSearch, human_assistance]


class State(TypedDict):
    # Messages have the type "list". The `add_messages` function
    # in the annotation defines how this state key should be updated
    # (in this case, it appends messages to the list, rather than overwriting them)
    messages: Annotated[list, add_messages]
    # MCP配置，可选
    mcp_config: Optional[Dict[str, Dict[str, Any]]]

async def chatbot(state: State):
    model = ChatOpenAI(
    model=os.getenv("MODEL", "qwen-plus"),
    openai_api_base=os.getenv("OPENAI_API_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    timeout=60,
    max_retries=3
    )

    # 获取MCP工具（如果有）
    all_tools = tools.copy()
    
    # 如果存在MCP配置，则连接并获取MCP工具
    if state.get("mcp_config"):
        try:
            mcp_config = state.get("mcp_config", {})
            print(f"检测到MCP配置: {json.dumps(mcp_config, ensure_ascii=False)}")
            
            # 打印配置类型信息
            for name, config in mcp_config.items():
                transport = config.get("transport", "")
                server_type = config.get("serverType", transport)
                
                if server_type == "stdio":
                    command = config.get("command", "")
                    args = config.get("args", [])
                    args_str = " ".join(args) if args else ""
                    print(f"  - {name}: STDIO 类型, 命令: {command} {args_str}")
                else:
                    url = config.get("url", config.get("serverUrl", ""))
                    print(f"  - {name}: SSE 类型, URL: {url}")
            
            async with MultiServerMCPClient(mcp_config) as mcp_client:
                # 获取MCP工具
                mcp_tools = mcp_client.get_tools()
                all_tools.extend(mcp_tools)
                print(f"成功添加 {len(mcp_tools)} 个MCP工具")
                
                # 打印工具名称列表，便于调试
                if mcp_tools:
                    print(f"MCP工具列表: {', '.join([tool.name for tool in mcp_tools])}")
        except Exception as e:
            # 如果连接失败，记录错误并继续使用内置工具
            print(f"无法连接到MCP服务器: {str(e)}")
            import traceback
            print(traceback.format_exc())
    
    # 使用所有工具创建模型
    model_with_tools = model.bind_tools(all_tools)

    return {"messages": [model_with_tools.invoke(state["messages"])]}



graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)
tool_node = ToolNode(tools=tools)
graph_builder.add_node("tools", tool_node)
graph_builder.add_conditional_edges(
    "chatbot",
    tools_condition,
)
graph_builder.add_edge("tools", "chatbot")
graph_builder.set_entry_point("chatbot")
memory = MemorySaver()
config = {"configurable": {"thread_id": "1"}}
graph = graph_builder.compile(checkpointer=memory)

# def stream_graph_updates(user_input: str):
#     for event in graph.stream({"messages": [{"role": "user", "content": user_input}]}, config):
#         for value in event.values():
#             print("Assistant:", value["messages"][-1].content)


# while True:
#     try:
#         user_input = input("User: ")
#         if user_input.lower() in ["quit", "exit", "q"]:
#             print("Goodbye!")
#             break

#         stream_graph_updates(user_input)
#     except:
#         # fallback if input() is not available
#         user_input = "What do you know about LangGraph?"
#         print("User: " + user_input)
#         stream_graph_updates(user_input)
#         break