# FirstLangGraph

一个基于LangGraph和LangChain构建的智能对话系统，支持工具调用和人类辅助功能。

## 项目简介

本项目使用LangGraph构建了一个智能对话系统，具有以下特点：

- 基于LangGraph的状态图实现对话流程管理
- 集成Tavily搜索工具，支持实时网络搜索
- 内置人类辅助功能，允许AI在需要时请求人类帮助
- 使用LangChain与大语言模型（如Qwen）集成
- 支持对话状态的持久化存储

## 安装

### 前提条件

- Python 3.12+
- Poetry（推荐的依赖管理工具）

### 安装步骤

1. 克隆仓库

```bash
git clone <repository-url>
cd myLanggraph
```

2. 使用Poetry安装依赖

```bash
poetry install
```

3. 创建.env文件并配置必要的环境变量

```
OPENAI_API_KEY=your_openai_api_key
OPENAI_API_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
MODEL=qwen-plus
TAVILY_API_KEY=your_tavily_api_key
```

## 使用方法

### 启动LangGraph开发服务器

使用以下命令启动LangGraph开发服务器：

```bash
poetry run langgraph dev --host localhost --port 8000
```

### 代码示例

以下是如何使用该项目的核心组件的示例：

```python
from firstlanggraph.agent import graph

# 初始化对话
user_input = "What do you know about LangGraph?"
response = graph.invoke({"messages": [{"role": "user", "content": user_input}]})

# 获取助手回复
assistant_message = response["messages"][-1]
print(f"Assistant: {assistant_message.content}")
```

## 项目结构

```
.
├── src/
│   └── firstlanggraph/
│       ├── __init__.py
│       ├── agent.py      # 核心对话代理实现
│       └── tool.py       # 工具定义
├── tests/
│   └── __init__.py
├── .env                  # 环境变量配置
├── pyproject.toml        # 项目依赖和配置
└── README.md             # 项目文档
```

## 核心功能

### 对话代理

项目的核心是基于LangGraph的对话代理，它使用状态图来管理对话流程：

- `chatbot` 节点：处理用户输入并生成回复
- `tools` 节点：处理工具调用（如网络搜索和人类辅助）

### 工具集成

项目集成了以下工具：

- **Tavily搜索**：允许AI助手搜索网络获取最新信息
- **人类辅助**：允许AI在遇到复杂问题时请求人类帮助

## 许可证

[添加许可证信息]

## 贡献指南

[添加贡献指南]