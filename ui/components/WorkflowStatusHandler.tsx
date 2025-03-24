import React, { useEffect } from 'react';
import { useCopilotMessagesContext } from '@copilotkit/react-core';
import { WorkflowState, AgentType } from './WorkflowStatus';

interface WorkflowStatusHandlerProps {
  onStatusUpdate: (status: WorkflowState) => void;
}

// 消息类型定义
interface CopilotMessage {
  role: string;
  content: string;
  tool_call_id?: string;
}

export const WorkflowStatusHandler: React.FC<WorkflowStatusHandlerProps> = ({ 
  onStatusUpdate 
}) => {
  const { messages } = useCopilotMessagesContext();

  // 处理工作流状态更新
  const processWorkflowState = (workflowState: any) => {
    if (!workflowState) return;
    
    try {
      onStatusUpdate({
        currentAgent: workflowState.currentAgent as AgentType || undefined,
        taskStatus: {
          status: workflowState.taskStatus?.status || '',
          assigned_to: workflowState.taskStatus?.assigned_to || ''
        },
        taskPlan: workflowState.taskPlan || []
      });
    } catch (error) {
      console.error("处理工作流状态时出错:", error);
    }
  };

  // 监听消息并提取工作流状态
  useEffect(() => {
    if (!messages || messages.length === 0) return;

    // 检查最新消息
    const latestMessages = messages.slice(-5); // 获取最新的5条消息
    
    for (const msg of latestMessages) {
      const message = msg as unknown as CopilotMessage;
      
      // 检查是否包含工作流状态信息
      if (message.role === 'assistant' && 
          message.content && 
          typeof message.content === 'string' && 
          message.content.includes('workflowState')) {
        try {
          // 尝试从消息中提取JSON
          const match = message.content.match(/\{[\s\S]*"workflowState"[\s\S]*\}/);
          if (match) {
            const jsonData = JSON.parse(match[0]);
            if (jsonData.workflowState) {
              processWorkflowState(jsonData.workflowState);
            }
          }
        } catch (error) {
          console.error("解析工作流状态时出错:", error);
        }
      }
      
      // 检查是否为工具消息
      if (message.role === 'tool' && message.tool_call_id === 'workflow_status') {
        try {
          const statusData = JSON.parse(message.content);
          if (statusData.workflowState) {
            processWorkflowState(statusData.workflowState);
          }
        } catch (error) {
          console.error("解析工作流状态工具消息时出错:", error);
        }
      }
    }
  }, [messages, onStatusUpdate]);

  // 这是一个无UI组件
  return null;
}; 