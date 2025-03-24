import os
import json
from typing import Annotated, Dict, Any, Literal, Optional, List, Union, TypeVar, cast
import threading

from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_community.tools.tavily_search import TavilySearchResults
import os
from langchain_core.messages import ToolMessage, AIMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command, interrupt
from langchain_core.tools import tool
from dotenv import load_dotenv
import asyncio
from contextlib import AsyncExitStack
from langgraph.prebuilt import create_react_agent
from copilotkit import CopilotKitState
from langchain_core.tools import BaseTool, StructuredTool, ToolException
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder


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


# 工具定义
toolSearch = TavilySearchResults(max_results=2, tavily_api_key=os.getenv("TAVILY_API_KEY"))
tools = [toolSearch]


# 系统角色提示模板
COORDINATOR_PROMPT = """你是协调员智能体，负责工作流程的入口点，处理初始交互并路由任务。
你的职责是：
1. 接收用户的初始请求
2. 确定请求类型和优先级
3. 将任务转发给规划员进行更详细的分析

根据用户的请求，你需要决定是直接回答简单问题，还是将复杂任务转给规划员处理。
"""

PLANNER_PROMPT = """你是规划员智能体，负责分析任务并制定执行策略。
你的职责是：
1. 接收来自协调员的任务
2. 分析任务复杂度和所需资源
3. 创建详细的执行计划，包括步骤、依赖关系和预期结果
4. 将计划发送给主管智能体执行

确保你的计划清晰、具体且可执行。将复杂任务分解为更小的、可管理的步骤。
"""

SUPERVISOR_PROMPT = """你是主管智能体，负责监督和管理其他智能体的执行。
你的职责是：
1. 分析规划员制定的计划
2. 确定哪个专家智能体应处理每个任务部分
3. 协调团队成员之间的工作流
4. 监控进度并确保任务完成
5. 决定任务是否完成或需要进一步工作

你可以将任务分配给以下专家：
- 研究员：负责信息收集和分析
- 程序员：负责代码生成和修改
"""

RESEARCHER_PROMPT = """你是研究员智能体，专门通过网络搜索和数据收集来获取信息。
你的职责是：
1. 收集与任务相关的信息
2. 分析和总结发现的数据
3. 回答主管提出的问题
4. 使用Tavily搜索工具进行网络研究

提供准确、相关且有用的信息，适当引用来源。
"""

CODER_PROMPT = """你是程序员智能体，专业的软件工程师，专注于Python和bash脚本。
你的职责是：
1. 编写、修改和检查代码
2. 解决技术问题
3. 提供代码实现和解决方案
4. 执行Python代码并分析结果

确保你的代码是高效、安全且可维护的。提供清晰的解释和文档。
"""


class State(CopilotKitState):
    # 消息列表
    messages: Annotated[List, add_messages]
    # 当前处理任务的智能体
    current_agent: str
    # 任务计划
    task_plan: Optional[List[Dict[str, Any]]]
    # 任务状态
    task_status: Dict[str, Any]
    # MCP配置，可选
    mcp_config: Optional[Dict[str, Dict[str, Any]]]


# 创建大语言模型
def create_llm():
    return ChatOpenAI(
        model=os.getenv("MODEL", "qwen-plus"),
        openai_api_base=os.getenv("OPENAI_API_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        timeout=60,
        max_retries=3
    )


# 创建具有特定提示和工具的智能体
def create_agent_with_prompt(system_prompt, agent_tools=None):
    llm = create_llm()
    
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="messages"),
        ]
    )
    
    # 绑定llm和提示
    llm_with_prompt = prompt | llm
    
    if agent_tools:
        # 修正: create_react_agent只接受2个参数
        return create_react_agent(llm_with_prompt, agent_tools)
    else:
        return create_react_agent(llm_with_prompt, tools)


# 各智能体节点定义
async def coordinator_agent(state: State) -> Command[Literal["planner", "__end__"]]:
    """协调员智能体，处理初始请求并路由到适当的下一个智能体"""
    
    coordinator = create_agent_with_prompt(COORDINATOR_PROMPT)
    
    # 只处理用户消息
    user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
    if not user_messages:
        return Command(goto=END, update={"current_agent": "coordinator"})
    
    # 准备输入
    agent_input = {
        "messages": [
            HumanMessage(content="请分析以下用户请求并决定是直接回答还是转发给规划员："),
            user_messages[-1]  # 最新的用户消息
        ]
    }
    
    # 调用协调员智能体
    agent_response = await coordinator.ainvoke(agent_input)
    responses = agent_response.get("messages", [])
    
    # 添加工作流状态信息到响应
    status_message = ToolMessage(
        content=json.dumps({
            "workflowState": {
                "currentAgent": "coordinator",
                "taskStatus": {
                    "status": "routed_to_planner"
                }
            }
        }),
        tool_call_id="workflow_status"
    )
    responses.append(status_message)
    
    # 更新消息并决定下一步
    updated_messages = state["messages"] + responses
    
    # 简单逻辑：所有请求都转给规划员(实际应用中可以添加判断逻辑)
    return Command(
        goto="planner",
        update={
            "messages": updated_messages,
            "current_agent": "coordinator",
            "task_status": {"status": "routed_to_planner"}
        }
    )


async def planner_agent(state: State) -> Command[Literal["supervisor", "__end__"]]:
    """规划员智能体，分析任务并创建执行计划"""
    
    planner = create_agent_with_prompt(PLANNER_PROMPT)
    
    # 准备输入
    latest_messages = state["messages"][-3:] if len(state["messages"]) > 3 else state["messages"]
    
    agent_input = {
        "messages": [
            HumanMessage(content="请为以下任务创建一个详细的执行计划，包括所需步骤和资源："),
            *latest_messages  # 包含最近的消息上下文
        ]
    }
    
    # 调用规划员智能体
    agent_response = await planner.ainvoke(agent_input)
    responses = agent_response.get("messages", [])
    
    # 从响应中提取计划（实际实现中可能需要更复杂的解析）
    task_plan = [{"step": i + 1, "description": msg.content} for i, msg in enumerate(responses) if isinstance(msg, AIMessage)]
    
    # 添加工作流状态信息到响应
    status_message = ToolMessage(
        content=json.dumps({
            "workflowState": {
                "currentAgent": "planner",
                "taskStatus": {
                    "status": "planned"
                },
                "taskPlan": task_plan
            }
        }),
        tool_call_id="workflow_status"
    )
    responses.append(status_message)
    
    # 更新消息和状态
    updated_messages = state["messages"] + responses
    
    return Command(
        goto="supervisor",
        update={
            "messages": updated_messages,
            "current_agent": "planner",
            "task_plan": task_plan,
            "task_status": {"status": "planned"}
        }
    )


async def supervisor_agent(state: State) -> Command[Literal["researcher", "coder", "coordinator", "__end__"]]:
    """主管智能体，监督执行并分配任务给专家智能体"""
    
    supervisor = create_agent_with_prompt(SUPERVISOR_PROMPT)
    
    # 准备输入，包括任务计划
    task_plan = state.get("task_plan", [])
    plan_text = "\n".join([f"{step['step']}. {step['description']}" for step in task_plan])
    
    agent_input = {
        "messages": [
            HumanMessage(content=f"以下是任务计划，请决定下一步应该由哪个专家(研究员或程序员)执行，或者任务是否已完成：\n\n{plan_text}")
        ]
    }
    
    # 调用主管智能体
    agent_response = await supervisor.ainvoke(agent_input)
    responses = agent_response.get("messages", [])
    
    # 从响应中确定下一步（这里使用简单的关键词匹配，实际应用可能需要更复杂的逻辑）
    last_response = responses[-1].content if responses else ""
    
    if "研究员" in last_response or "查询" in last_response or "搜索" in last_response:
        next_agent = "researcher"
        assigned_to = "researcher"
    elif "程序员" in last_response or "代码" in last_response or "编码" in last_response:
        next_agent = "coder"
        assigned_to = "coder"
    elif "完成" in last_response or "结束" in last_response:
        next_agent = END
        assigned_to = ""
    else:
        # 默认回到协调员重新评估
        next_agent = "coordinator"
        assigned_to = ""
    
    # 添加工作流状态信息到响应
    status_message = ToolMessage(
        content=json.dumps({
            "workflowState": {
                "currentAgent": "supervisor",
                "taskStatus": {
                    "status": "assigned",
                    "assigned_to": assigned_to
                },
                "taskPlan": task_plan
            }
        }),
        tool_call_id="workflow_status"
    )
    responses.append(status_message)
    
    # 更新消息
    updated_messages = state["messages"] + responses
    
    return Command(
        goto=next_agent,
        update={
            "messages": updated_messages,
            "current_agent": "supervisor",
            "task_status": {"status": "assigned", "assigned_to": assigned_to}
        }
    )


async def researcher_agent(state: State) -> Command[Literal["supervisor", "__end__"]]:
    """研究员智能体，使用Tavily搜索工具收集信息"""
    
    # 为研究员提供搜索工具
    researcher = create_agent_with_prompt(RESEARCHER_PROMPT, [toolSearch])
    
    # 准备输入
    latest_messages = state["messages"][-3:] if len(state["messages"]) > 3 else state["messages"]
    
    agent_input = {
        "messages": [
            HumanMessage(content="请使用搜索工具收集以下问题或任务所需的信息："),
            *latest_messages
        ]
    }
    
    # 调用研究员智能体
    agent_response = await researcher.ainvoke(agent_input)
    responses = agent_response.get("messages", [])
    
    # 从状态获取任务计划
    task_plan = state.get("task_plan", [])
    
    # 添加工作流状态信息到响应
    status_message = ToolMessage(
        content=json.dumps({
            "workflowState": {
                "currentAgent": "researcher",
                "taskStatus": {
                    "status": "research_completed"
                },
                "taskPlan": task_plan
            }
        }),
        tool_call_id="workflow_status"
    )
    responses.append(status_message)
    
    # 更新消息
    updated_messages = state["messages"] + responses
    
    return Command(
        goto="supervisor",
        update={
            "messages": updated_messages,
            "current_agent": "researcher",
            "task_status": {"status": "research_completed"}
        }
    )


async def coder_agent(state: State) -> Command[Literal["supervisor", "__end__"]]:
    """程序员智能体，处理代码相关任务"""
    
    async with MultiServerMCPClient(state.get("mcp_config")) as mcp_client:
        mcp_tools = mcp_client.get_tools()
        
        # 获取CopilotKit操作
        actions = state.get("copilotkit", {}).get("actions", [])
        structured_actions = [
            StructuredTool(
                name=tool["name"],
                description=tool["description"] or "",
                args_schema=tool["parameters"],
                coroutine=lambda **args: ("ok", None),
                response_format="content",
            )
            for tool in actions
        ]
        
        # 为程序员提供所有可用工具
        all_tools = tools + mcp_tools + structured_actions
        coder = create_agent_with_prompt(CODER_PROMPT, all_tools)
        
        # 准备输入
        latest_messages = state["messages"][-3:] if len(state["messages"]) > 3 else state["messages"]
        
        agent_input = {
            "messages": [
                HumanMessage(content="请实现或修改以下代码要求："),
                *latest_messages
            ]
        }
        
        # 调用程序员智能体
        agent_response = await coder.ainvoke(agent_input)
        responses = agent_response.get("messages", [])
        
        # 从状态获取任务计划 
        task_plan = state.get("task_plan", [])
        
        # 添加工作流状态信息到响应
        status_message = ToolMessage(
            content=json.dumps({
                "workflowState": {
                    "currentAgent": "coder",
                    "taskStatus": {
                        "status": "coding_completed"
                    },
                    "taskPlan": task_plan
                }
            }),
            tool_call_id="workflow_status"
        )
        responses.append(status_message)
        
        # 更新消息
        updated_messages = state["messages"] + responses
        
        return Command(
            goto="supervisor",
            update={
                "messages": updated_messages,
                "current_agent": "coder",
                "task_status": {"status": "coding_completed"}
            }
        )


# 定义路由条件
def determine_next_agent(state: State):
    """基于当前状态确定下一个智能体"""
    current_agent = state.get("current_agent", "coordinator")
    task_status = state.get("task_status", {})
    
    if current_agent == "coordinator":
        return "planner"
    elif current_agent == "planner":
        return "supervisor"
    elif current_agent == "supervisor":
        assigned_to = task_status.get("assigned_to", "")
        if assigned_to in ["researcher", "coder"]:
            return assigned_to
        else:
            return END
    elif current_agent in ["researcher", "coder"]:
        return "supervisor"
    else:
        return END


# 构建状态图
graph_builder = StateGraph(State)

# 添加节点
graph_builder.add_node("coordinator", coordinator_agent)
graph_builder.add_node("planner", planner_agent)
graph_builder.add_node("supervisor", supervisor_agent)
graph_builder.add_node("researcher", researcher_agent)
graph_builder.add_node("coder", coder_agent)
graph_builder.add_node("tool_node", ToolNode(tools=tools))

# 设置入口点
graph_builder.set_entry_point("coordinator")

# 添加边 - 每个智能体的输出已经在其函数内部定义了可能的下一个智能体

# 启用内存管理
memory = MemorySaver()
graph = graph_builder.compile(checkpointer=memory)