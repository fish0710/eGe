"use client";

import { useState, useEffect } from "react";
import { TasksList } from "../components/TasksList";
import { TasksProvider } from "../lib/hooks/use-tasks";
import { MCPConfigDialog } from "../components/MCPConfigDialog";
import { CopilotChat } from "@copilotkit/react-ui"; 
import "@copilotkit/react-ui/styles.css"; 
import { Settings, ListChecks, Info, BookOpen, LayoutDashboard } from "lucide-react";
import { Button } from "../components/ui/button";
import { useCopilotAction } from "@copilotkit/react-core";
import { createRoot } from 'react-dom/client';
import { ToolCallWidget } from "../components/ToolCallWidget";
import { CopilotActionHandler } from "../components/CopilotActionHandler";

export default function Home() {
  const [mcpDialogOpen, setMcpDialogOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<string>("welcome");
  
  // 使用copilot钩子共享数据和操作
  useCopilotAction({
    name: "setActiveSection",
    description: "设置当前显示的页面区域",
    parameters: [
      {
        name: "section",
        type: "string",
        description: "要显示的区域ID: welcome, about, features, todo",
      }
    ],
    handler: ({ section }) => {
      setActiveSection(section);
      return `已切换到${section}区域`;
    }
  });
  
  // 在DOM挂载后，自定义聊天组件样式
  useEffect(() => {
    // 创建监听DOM变化的观察者
    const observer = new MutationObserver((mutations) => {
      // 添加自定义样式和工具调用显示
      customizeChatUI();
    });
    
    // 首次调用
    customizeChatUI();
    
    // 开始观察body元素的变化，包括子树
    observer.observe(document.body, { childList: true, subtree: true });
    
    // 清理函数
    return () => observer.disconnect();
  }, []);
  
  // 自定义聊天UI
  const customizeChatUI = () => {
    // 查找AI消息元素
    const aiMessages = document.querySelectorAll('.copilotkit-chat-message-ai');
    
    aiMessages.forEach(message => {
      // 如果已经处理过，则跳过
      if (message.getAttribute('data-processed')) return;
      
      // 尝试找到消息上的数据
      const messageEl = message.querySelector('.copilotkit-chat-message-bubble');
      if (!messageEl) return;
      
      try {
        // 尝试检查是否有工具调用数据
        const toolCallsAttr = messageEl.getAttribute('data-tool-calls');
        const serviceType = messageEl.getAttribute('data-service-type') || 'serviceAdapter';
        const agentName = messageEl.getAttribute('data-agent-name');
        
        // 创建服务提示元素
        const serviceInfo = document.createElement('div');
        serviceInfo.className = 'text-xs text-muted-foreground mb-1 px-2';
        
        if (serviceType === 'serviceAdapter') {
          serviceInfo.textContent = '💬 使用 serviceAdapter (qwen-plus)';
        } else if (agentName) {
          serviceInfo.textContent = `🤖 使用 agent: ${agentName}`;
        } else {
          serviceInfo.textContent = '💬 AI回复';
        }
        
        // 插入到消息之前
        message.parentNode?.insertBefore(serviceInfo, message);
        
        // 如果有工具调用，添加工具调用组件
        if (toolCallsAttr) {
          try {
            const toolCalls = JSON.parse(toolCallsAttr);
            if (Array.isArray(toolCalls) && toolCalls.length > 0) {
              // 创建工具调用容器
              const toolCallsContainer = document.createElement('div');
              toolCallsContainer.className = 'mb-2';
              
              // 为每个工具调用创建组件
              toolCalls.forEach((toolCall, index) => {
                const toolCallRoot = document.createElement('div');
                toolCallsContainer.appendChild(toolCallRoot);
                
                // 获取工具调用状态
                const status = toolCall.status || (toolCall.result ? 'success' : 'running');
                
                // 使用React渲染工具调用组件
                const root = createRoot(toolCallRoot);
                root.render(
                  <ToolCallWidget 
                    name={toolCall.name} 
                    args={toolCall.arguments || {}} 
                    result={toolCall.result} 
                    status={status}
                  />
                );
              });
              
              // 插入到消息之前
              message.parentNode?.insertBefore(toolCallsContainer, message);
            }
          } catch (error) {
            console.error('解析工具调用数据失败:', error);
          }
        }
        
        // 标记为已处理
        message.setAttribute('data-processed', 'true');
      } catch (error) {
        console.error('处理消息元数据失败:', error);
      }
    });
  };
  
  return (
    <div className="flex flex-col h-screen overflow-hidden">
      <CopilotActionHandler />
      
      <div className="flex items-center justify-between p-4 border-b bg-white">
        <h1 className="text-xl font-bold text-primary">AI智能助手</h1>
        <Button variant="ghost" size="icon" onClick={() => setMcpDialogOpen(true)}>
          <Settings className="h-5 w-5" />
        </Button>
      </div>
      
      <div className="flex flex-1">
        {/* 侧边栏 */}
        <div className="w-48 border-r bg-card p-4 flex flex-col gap-2">
          <Button
            variant={activeSection === "welcome" ? "default" : "ghost"}
            className="justify-start"
            onClick={() => setActiveSection("welcome")}
          >
            <LayoutDashboard className="h-4 w-4 mr-2" />
            <span>欢迎</span>
          </Button>
          <Button
            variant={activeSection === "about" ? "default" : "ghost"}
            className="justify-start"
            onClick={() => setActiveSection("about")}
          >
            <Info className="h-4 w-4 mr-2" />
            <span>关于AI助手</span>
          </Button>
          <Button
            variant={activeSection === "features" ? "default" : "ghost"}
            className="justify-start"
            onClick={() => setActiveSection("features")}
          >
            <BookOpen className="h-4 w-4 mr-2" />
            <span>主要功能</span>
          </Button>
          <Button
            variant={activeSection === "todo" ? "default" : "ghost"}
            className="justify-start"
            onClick={() => setActiveSection("todo")}
          >
            <ListChecks className="h-4 w-4 mr-2" />
            <span>待办事项</span>
          </Button>
        </div>
        
        {/* 内容区域 */}
        <div className="flex-1 overflow-y-auto p-6 bg-background">
          <div className="max-w-full mx-auto">
            {activeSection === "welcome" && (
              <div className="info-card mb-6">
                <h2 className="text-xl font-semibold mb-4">欢迎使用AI智能助手</h2>
                <p className="text-muted-foreground mb-4">基于先进的人工智能技术，为您提供智能、即时的交互体验</p>
              </div>
            )}
            
            {activeSection === "about" && (
              <div className="info-card">
                <h2 className="text-xl font-semibold mb-4">关于我们的AI助手</h2>
                <p className="text-muted-foreground mb-4">我们的AI助手采用最新的大型语言模型技术，能够理解您的需求，提供准确的回答和建议。无论是日常问题咨询、工作辅助还是创意灵感，它都能成为您的得力助手。</p>
                
                <h2 className="text-xl font-semibold mt-6 mb-4">交互示例</h2>
                <div className="flex items-start mb-4 p-3 bg-secondary rounded-lg">
                  <div className="w-8 h-8 bg-primary text-white flex items-center justify-center rounded-full mr-3 flex-shrink-0">用</div>
                  <div className="flex-1">
                    <p className="text-foreground">&ldquo;今天北京的天气怎么样？&rdquo;</p>
                  </div>
                </div>
                <div className="flex items-start mb-4 p-3 bg-secondary rounded-lg">
                  <div className="w-8 h-8 bg-primary text-white flex items-center justify-center rounded-full mr-3 flex-shrink-0">AI</div>
                  <div className="flex-1">
                    <p className="text-foreground">根据最新数据，今天北京天气晴朗，气温18-25°C，空气质量良好，是个适合外出活动的好天气。</p>
                  </div>
                </div>
              </div>
            )}
            
            {activeSection === "features" && (
              <div className="info-card">
                <h2 className="text-xl font-semibold mb-4">主要功能</h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 bg-secondary rounded-lg">
                    <h3 className="font-medium mb-2">智能问答</h3>
                    <p className="text-sm text-muted-foreground">回答各类问题，提供准确信息和专业知识</p>
                  </div>
                  <div className="p-4 bg-secondary rounded-lg">
                    <h3 className="font-medium mb-2">个性化推荐</h3>
                    <p className="text-sm text-muted-foreground">根据您的兴趣和需求，推荐相关内容和服务</p>
                  </div>
                  <div className="p-4 bg-secondary rounded-lg">
                    <h3 className="font-medium mb-2">实时翻译</h3>
                    <p className="text-sm text-muted-foreground">支持多语言即时翻译，打破语言障碍</p>
                  </div>
                  <div className="p-4 bg-secondary rounded-lg">
                    <h3 className="font-medium mb-2">内容创作</h3>
                    <p className="text-sm text-muted-foreground">协助您创作文案、邮件、报告等各类内容</p>
                  </div>
                </div>
              </div>
            )}
            
            {activeSection === "todo" && (
              <TasksProvider>
                <TasksList />
              </TasksProvider>
            )}
          </div>
        </div>
        
        {/* 聊天窗口 */}
        <div className="w-1/2 border-l border-border bg-card p-6">
          <MCPConfigDialog 
            open={mcpDialogOpen} 
            onOpenChange={setMcpDialogOpen} 
          />
          <div className="flex flex-col h-full rounded-xl overflow-hidden shadow-md border border-border">
            <div className="p-3 border-b flex items-center">
              <div className="w-8 h-8 bg-primary text-white flex items-center justify-center rounded-full mr-3">
                AI
              </div>
              <div>
                <h3 className="font-medium text-sm">智能助手</h3>
                <p className="text-xs text-muted-foreground">在线 • 随时为您服务</p>
              </div>
            </div>
            <CopilotChat
              instructions={`你是智能对话助手，请根据用户的问题给出最合适的回答。你还可以帮助用户切换页面区域，比如'请显示待办事项列表'。当前显示的页面区域是: ${activeSection}`}
              labels={{
                title: "",
                initial: "您好！我是您的AI助手，有什么我可以帮助您的吗？",
                placeholder: "输入您的问题...",
              }}
              className="flex-1 rounded-none border-none"
            />
          </div>
        </div>
      </div>
    </div>
  );
}
