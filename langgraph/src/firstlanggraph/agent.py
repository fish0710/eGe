import os
from typing import  Dict, Any, Optional


from langgraph.graph import StateGraph
from langchain_community.tools.tavily_search import TavilySearchResults
import os
from langgraph.checkpoint.memory import MemorySaver
from dotenv import load_dotenv
import asyncio
from copilotkit import CopilotKitState

from firstlanggraph.agent.chatbot import chatbot


# 加载.env文件中的环境变量
load_dotenv()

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


graph_builder = StateGraph(State)
graph_builder.add_node("chatbot", chatbot)

graph_builder.set_entry_point("chatbot")
memory = MemorySaver()
graph = graph_builder.compile(checkpointer=memory)