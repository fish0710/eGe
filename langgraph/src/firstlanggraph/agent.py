import os
import json
from typing import Annotated, Dict, Any, Optional, List, Union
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


from langchain_mcp_adapters.client import MultiServerMCPClient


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

# MCP客户端类 - 参考SSEMCP/client.py实现
class MCPClient:
    def __init__(self, server_name: str, server_url: str):
        """
        初始化MCP客户端
        
        Args:
            server_name: 服务器名称，用于生成工具名
            server_url: SSE服务器URL，例如 http://localhost:8080/sse
        """
        self.server_name = server_name
        self.server_url = server_url
        self.session = None
        self._streams_context = None
        self._session_context = None
        self.tools = []
        
    async def connect(self):
        """连接到MCP服务器并获取工具"""
        if not HAS_MCP:
            print(f"无法连接到MCP服务器 {self.server_name}：MCP库未安装")
            return False
            
        try:
            # 先确保关闭任何已存在的连接
            await self.cleanup()
            
            print(f"正在连接到MCP服务器 {self.server_name}，URL: {self.server_url}")
            
            # 使用SSE客户端连接
            self._streams_context = sse_client(url=self.server_url)
            streams = await self._streams_context.__aenter__()
            
            # 创建会话
            self._session_context = ClientSession(*streams)
            self.session = await self._session_context.__aenter__()
            
            # 初始化
            await self.session.initialize()
            
            # 获取可用工具
            print(f"正在从MCP服务器 {self.server_name} 获取工具列表...")
            response = await self.session.list_tools()
            mcp_tools = response.tools
            
            # 创建工具
            for mcp_tool in mcp_tools:
                tool_obj = self._create_tool(mcp_tool)
                if tool_obj:
                    self.tools.append(tool_obj)
                
            print(f"成功连接到MCP服务器 {self.server_name}，获取了 {len(mcp_tools)} 个工具")
            if self.tools:
                print(f"工具列表: {', '.join([tool.name for tool in self.tools])}")
            return True
        except Exception as e:
            print(f"连接到MCP服务器 {self.server_name} 时出错: {str(e)}")
            import traceback
            print(traceback.format_exc())
            # 确保清理所有资源
            await self.cleanup()
            return False
            
    def _create_tool(self, mcp_tool):
        """将MCP工具转换为langchain工具"""
        # 创建工具函数
        async def _tool_async_function(**kwargs):
            if not self.session:
                return f"错误: 与MCP服务器 {self.server_name} 的连接已断开"
            try:
                result = await self.session.call_tool(mcp_tool.name, kwargs)
                return str(result.content)
            except Exception as e:
                return f"调用MCP工具时出错: {str(e)}"
                
        # 创建一个同步版本的工具函数，方便在同步环境中使用
        def _tool_sync_function(**kwargs):
            loop = ensure_event_loop()
            if threading.current_thread() is threading.main_thread():
                # 在主线程中可以直接运行
                future = asyncio.run_coroutine_threadsafe(_tool_async_function(**kwargs), loop)
                return future.result()
            else:
                # 在其他线程中通过事件循环调用
                try:
                    future = asyncio.run_coroutine_threadsafe(_tool_async_function(**kwargs), loop)
                    return future.result(timeout=30)  # 30秒超时
                except Exception as e:
                    return f"在线程中调用MCP工具时出错: {str(e)}"
                
        # 创建langchain工具 - 修正tool装饰器的使用方式
        tool_name = f"{mcp_tool.name}"
        
        # 优先使用同步函数，确保兼容性
        @tool
        def mcp_tool_wrapper(**kwargs):
            """使用MCP服务器的工具执行操作"""
            return _tool_sync_function(**kwargs)
            
        # 手动设置工具名称和描述，而不是通过装饰器参数
        mcp_tool_wrapper.name = tool_name
        mcp_tool_wrapper.description = mcp_tool.description or f"使用{self.server_name}服务器的{mcp_tool.name}工具"
        return mcp_tool_wrapper
        
    async def cleanup(self):
        """清理会话和连接"""
        try:
            if self.session is not None:
                # 记录日志
                print(f"正在断开与MCP服务器 {self.server_name} 的连接...")
                
            if self._session_context is not None:
                try:
                    await self._session_context.__aexit__(None, None, None)
                except Exception as e:
                    print(f"关闭会话上下文时出错: {str(e)}")
                self._session_context = None
                
            if self._streams_context is not None:
                try:
                    await self._streams_context.__aexit__(None, None, None)
                except Exception as e:
                    print(f"关闭流上下文时出错: {str(e)}")
                self._streams_context = None
                
            self.session = None
            if self.tools:
                print(f"已断开与MCP服务器 {self.server_name} 的连接，并清理了 {len(self.tools)} 个工具")
                self.tools = []
        except Exception as e:
            print(f"断开MCP服务器 {self.server_name} 连接时出错: {str(e)}")
            self._session_context = None
            self._streams_context = None
            self.session = None
            self.tools = []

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

# MCP客户端管理器
class MCPClientManager:
    def __init__(self):
        self.clients = {}
        self.tools = []
        
    async def setup_clients(self, mcp_config: Dict[str, Dict[str, Any]]):
        """设置所有MCP客户端"""
        if not mcp_config:
            print("未提供MCP配置，跳过MCP客户端设置")
            return
            
        # 清理现有客户端
        await self.cleanup_clients()
        
        # 创建新客户端
        success_count = 0
        for server_name, server_config in mcp_config.items():
            try:
                # 检查配置类型 - 同时支持新旧两种格式
                server_type = server_config.get("serverType", server_config.get("transport", "sse"))
                
                if server_type == "stdio":
                    # STDIO 配置
                    command = server_config.get("command", "")
                    args = server_config.get("args", [])
                    
                    print(f"正在创建STDIO MCP客户端: {server_name}, 命令: {command} {' '.join(args) if args else ''}")
                    
                    # 创建STDIO客户端
                    client = StdioMCPClient(server_name, command, args)
                    if await client.connect():
                        self.clients[server_name] = client
                        self.tools.extend(client.tools)
                        success_count += 1
                    else:
                        print(f"STDIO MCP客户端 {server_name} 连接失败")
                else:
                    # SSE 配置 - 同时支持新旧两种格式
                    server_url = server_config.get("serverUrl", server_config.get("url", ""))
                    
                    print(f"正在创建SSE MCP客户端: {server_name}, URL: {server_url}")
                    
                    # 创建SSE客户端
                    client = MCPClient(server_name, server_url)
                    if await client.connect():
                        self.clients[server_name] = client
                        self.tools.extend(client.tools)
                        success_count += 1
                    else:
                        print(f"SSE MCP客户端 {server_name} 连接失败")
            except Exception as e:
                print(f"创建MCP客户端 {server_name} 时出错: {str(e)}")
                import traceback
                print(traceback.format_exc())
                    
        print(f"MCP客户端设置完成: 尝试连接 {len(mcp_config)} 个客户端，成功 {success_count} 个，获取了 {len(self.tools)} 个工具")
        if self.tools:
            print(f"所有可用的MCP工具: {', '.join([tool.name for tool in self.tools])}")
        
    async def cleanup_clients(self):
        """清理所有客户端"""
        if not self.clients:
            return
            
        print(f"正在清理 {len(self.clients)} 个MCP客户端...")
        cleanup_errors = []
        
        for server_name, client in list(self.clients.items()):
            try:
                await client.cleanup()
            except Exception as e:
                error_msg = f"清理MCP客户端 {server_name} 时出错: {str(e)}"
                print(error_msg)
                cleanup_errors.append(error_msg)
                
        self.clients = {}
        tool_count = len(self.tools)
        self.tools = []
        
        if cleanup_errors:
            print(f"清理过程中发生了 {len(cleanup_errors)} 个错误")
        else:
            print(f"成功清理了所有MCP客户端和 {tool_count} 个工具")
        
    def get_tools(self):
        """获取所有工具"""
        return self.tools

# 全局MCP客户端管理器实例
mcp_manager = MCPClientManager()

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

# async def chatbot(state: State):
#     model = ChatOpenAI(
#     model=os.getenv("MODEL", "qwen-plus"),
#     openai_api_base=os.getenv("OPENAI_API_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
#     openai_api_key=os.getenv("OPENAI_API_KEY"),
#     timeout=60,
#     max_retries=3
#     )

#     # 获取MCP工具（如果有）
#     all_tools = tools.copy()
    
#     # 如果存在MCP配置，则连接并获取MCP工具
#     if state.get("mcp_config"):
#         async with MultiServerMCPClient(state.get("mcp_config")) as mcp_client:
#         # Get the tools
#             mcp_tools = mcp_client.get_tools()
#         # try:
#         #     mcp_config = state.get("mcp_config", {})
#         #     print("===== MCP配置信息 =====")
#         #     print(f"配置数据: {json.dumps(mcp_config, ensure_ascii=False, indent=2)}")
            
#         #     # 使用MCPClientManager设置MCP客户端
#         #     await mcp_manager.setup_clients(mcp_config)
            
#         #     # 获取MCP工具
#         #     mcp_tools = mcp_manager.get_tools()
#         #     if mcp_tools:
#         #         print(f"===== 添加 {len(mcp_tools)} 个MCP工具到模型 =====")
#         #         for i, tool in enumerate(mcp_tools):
#         #             print(f"  {i+1}. {tool.name}: {tool.description}")
                
#         #         # 添加工具到模型
#         #         all_tools.extend(mcp_tools)
#         #         print(f"模型现在共有 {len(all_tools)} 个工具")
#         #     else:
#         #         print("警告: 未找到任何可用的MCP工具，模型将只使用内置工具")
#         # except Exception as e:
#             # 如果连接失败，记录错误并继续使用内置工具
#             # print(f"===== MCP工具加载错误 =====")
#             # print(f"错误信息: {str(e)}")
#             # import traceback
#             # print(traceback.format_exc())
#             # print("将仅使用内置工具继续")
    
#     # 使用所有工具创建模型
#     try:
#         print('mymcp_tools', mcp_tools)
#         model_with_tools = model.bind_tools(tools=all_tools)
#         print("===== 模型工具绑定成功 =====")
#         return {"messages": [model_with_tools.invoke(state["messages"])]}
#     except Exception as e:
#         print(f"===== 模型工具绑定或调用失败 =====")
#         print(f"错误信息: {str(e)}")
#         import traceback
#         print(traceback.format_exc())
        
#         # 降级策略：仅使用内置工具
#         print("降级策略：仅使用内置工具")
#         try:
#             model_with_builtin_tools = model.bind_tools(tools)
#             return {"messages": [model_with_builtin_tools.invoke(state["messages"])]}
#         except Exception as e2:
#             print(f"降级尝试也失败: {str(e2)}")
#             # 最后的后备方案：使用无工具模型
#             return {"messages": [model.invoke(state["messages"])]}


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
    mcp_config = state.get("mcp_config")
    async with MultiServerMCPClient(mcp_config) as mcp_client:

        mcp_tools = mcp_client.get_tools()
        react_agent = create_react_agent(model, [*mcp_tools, *tools])
        agent_input = {
            "messages": state["messages"]
        }
        
        # Run the react agent subgraph with our input
        agent_response = await react_agent.ainvoke(agent_input)
        
        # Update the state with the new messages
        updated_messages = state["messages"] + agent_response.get("messages", [])
        
        # End the graph with the updated messages
        return Command(
            goto=END,
            update={"messages": updated_messages},
        )
    # 如果存在MCP配置，则连接并获取MCP工具
    # if state.get("mcp_config"):
    #     async with MultiServerMCPClient(state.get("mcp_config")) as mcp_client:
        # Get the tools
        # try:
        #     mcp_config = state.get("mcp_config", {})
        #     print("===== MCP配置信息 =====")
        #     print(f"配置数据: {json.dumps(mcp_config, ensure_ascii=False, indent=2)}")
            
        #     # 使用MCPClientManager设置MCP客户端
        #     await mcp_manager.setup_clients(mcp_config)
            
        #     # 获取MCP工具
        #     mcp_tools = mcp_manager.get_tools()
        #     if mcp_tools:
        #         print(f"===== 添加 {len(mcp_tools)} 个MCP工具到模型 =====")
        #         for i, tool in enumerate(mcp_tools):
        #             print(f"  {i+1}. {tool.name}: {tool.description}")
                
        #         # 添加工具到模型
        #         all_tools.extend(mcp_tools)
        #         print(f"模型现在共有 {len(all_tools)} 个工具")
        #     else:
        #         print("警告: 未找到任何可用的MCP工具，模型将只使用内置工具")
        # except Exception as e:
            # 如果连接失败，记录错误并继续使用内置工具
            # print(f"===== MCP工具加载错误 =====")
            # print(f"错误信息: {str(e)}")
            # import traceback
            # print(traceback.format_exc())
            # print("将仅使用内置工具继续")
    
    # 使用所有工具创建模型
    # try:
    #     print('mymcp_tools', mcp_tools)
    #     model_with_tools = model.bind_tools(tools=all_tools)
    #     print("===== 模型工具绑定成功 =====")
    #     return {"messages": [model_with_tools.invoke(state["messages"])]}
    # except Exception as e:
    #     print(f"===== 模型工具绑定或调用失败 =====")
    #     print(f"错误信息: {str(e)}")
    #     import traceback
    #     print(traceback.format_exc())
        
    #     # 降级策略：仅使用内置工具
    #     print("降级策略：仅使用内置工具")
    #     try:
    #         model_with_builtin_tools = model.bind_tools(tools)
    #         return {"messages": [model_with_builtin_tools.invoke(state["messages"])]}
    #     except Exception as e2:
    #         print(f"降级尝试也失败: {str(e2)}")
    #         # 最后的后备方案：使用无工具模型
    #         return {"messages": [model.invoke(state["messages"])]}



graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)

# 创建工具节点 - 需要确保能处理动态添加的MCP工具
# def get_dynamic_tools():
#     """获取当前所有可用工具，包括基础工具和MCP工具"""
#     all_tools = tools.copy()
#     mcp_tools = mcp_manager.get_tools()
#     if mcp_tools:
#         all_tools.extend(mcp_tools)
#     return all_tools

# # 动态工具节点 - 每次执行时获取最新工具列表
# class DynamicToolNode(ToolNode):
#     def __init__(self, *args, **kwargs):
#         super().__init__(*args, **kwargs)
        
#     async def invoke(self, state, config):
#         # 在执行工具前更新工具列表
#         updated_tools = get_dynamic_tools()
#         self.tools = updated_tools
#         return await super().invoke(state, config)

# 创建动态工具节点
# dynamic_tool_node = DynamicToolNode(tools=get_dynamic_tools())
# graph_builder.add_node("tools", dynamic_tool_node)

# graph_builder.add_conditional_edges(
#     "chatbot",
#     tools_condition,
# )
# graph_builder.add_edge("tools", "chatbot")
graph_builder.set_entry_point("chatbot")
memory = MemorySaver()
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