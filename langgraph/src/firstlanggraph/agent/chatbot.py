import os
from typing import Dict, Any, Literal, Optional

from langgraph.types import Command
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import ToolNode, create_react_agent
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.tools import StructuredTool
from copilotkit import CopilotKitState
from langchain_mcp_adapters.client import MultiServerMCPClient


# 全局工具初始化
toolSearch = TavilySearchResults(max_results=2, tavily_api_key=os.getenv("TAVILY_API_KEY"))
tools = [toolSearch]


async def chatbot(state: CopilotKitState) -> Command[Literal["__end__"]]:
    """
    聊天机器人函数，处理用户请求并通过LLM生成响应
    
    Args:
        state: 当前状态，包含消息历史和MCP配置
        
    Returns:
        Command: 包含下一步操作的命令
    """
    model = ChatOpenAI(
        model=os.getenv("MODEL", "qwen-plus"),
        openai_api_base=os.getenv("OPENAI_API_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        timeout=60,
        max_retries=3
    )
    actions = state.get("copilotkit", {}).get("actions", [])
    for tool in actions:
        print("fe_tool", tool)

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
        react_agent = create_react_agent(model, tools)
        agent_input = {
            "messages": state["messages"]
        }
        
        # Run the react agent subgraph with our input
        agent_response = await react_agent.ainvoke(agent_input)
        print("agent_response", agent_response)
        # Update the state with the new messages
        updated_messages = state["messages"] + agent_response.get("messages", [])
        
        # End the graph with the updated messages
        return Command(
            goto="__end__",
            update={"messages": updated_messages},
        ) 