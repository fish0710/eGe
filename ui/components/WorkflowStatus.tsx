import React from 'react';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from './ui/card';
import { Badge } from './ui/badge';
import { Check, Circle, RefreshCw, Search, Code, BrainCircuit, ListChecks, UserCog } from 'lucide-react';

// 智能体类型和状态定义
export type AgentType = 'coordinator' | 'planner' | 'supervisor' | 'researcher' | 'coder';

export interface WorkflowState {
  currentAgent?: AgentType;
  taskStatus?: {
    status?: string;
    assigned_to?: string;
  };
  taskPlan?: { step: number; description: string }[];
}

// 智能体图标映射
const agentIcons = {
  coordinator: UserCog,
  planner: ListChecks,
  supervisor: BrainCircuit,
  researcher: Search,
  coder: Code,
};

// 状态徽章颜色映射
const statusColors: Record<string, string> = {
  active: 'bg-green-500',
  waiting: 'bg-yellow-500',
  completed: 'bg-blue-500',
  default: 'bg-gray-500',
};

// 获取智能体显示状态
const getAgentStatus = (
  agentType: AgentType,
  workflowState: WorkflowState
): 'active' | 'waiting' | 'completed' => {
  if (workflowState.currentAgent === agentType) return 'active';

  const taskStatus = workflowState.taskStatus?.status || '';
  
  if (agentType === 'coordinator' && taskStatus.includes('routed_to_planner')) {
    return 'completed';
  }
  
  if (agentType === 'planner' && taskStatus.includes('planned')) {
    return 'completed';
  }
  
  if (agentType === 'researcher' && taskStatus.includes('research_completed')) {
    return 'completed';
  }
  
  if (agentType === 'coder' && taskStatus.includes('coding_completed')) {
    return 'completed';
  }
  
  // 如果主管分配给了特定智能体
  if (workflowState.taskStatus?.assigned_to === agentType) {
    return 'waiting';
  }
  
  return 'waiting';
};

// 工作流状态组件
export const WorkflowStatus: React.FC<{ 
  workflowState: WorkflowState; 
}> = ({ workflowState }) => {
  // 定义所有智能体
  const agents: AgentType[] = ['coordinator', 'planner', 'supervisor', 'researcher', 'coder'];
  
  return (
    <Card>
      <CardHeader>
        <CardTitle>工作流状态</CardTitle>
        <CardDescription>
          多智能体协作处理复杂任务
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {/* 智能体状态列表 */}
          <div className="flex flex-col space-y-3">
            {agents.map((agent) => {
              const status = getAgentStatus(agent, workflowState);
              const AgentIcon = agentIcons[agent] || Circle;
              
              return (
                <div key={agent} className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <AgentIcon className="h-5 w-5 text-muted-foreground" />
                    <span className="capitalize">{agent}智能体</span>
                  </div>
                  
                  <Badge className={statusColors[status] || statusColors.default}>
                    {status === 'active' && (
                      <RefreshCw className="h-3 w-3 mr-1 animate-spin" />
                    )}
                    {status === 'completed' && (
                      <Check className="h-3 w-3 mr-1" />
                    )}
                    {status === 'active' && '处理中'}
                    {status === 'waiting' && '等待中'}
                    {status === 'completed' && '已完成'}
                  </Badge>
                </div>
              );
            })}
          </div>
          
          {/* 当前任务计划 */}
          {workflowState.taskPlan && workflowState.taskPlan.length > 0 && (
            <div className="mt-4 pt-4 border-t">
              <h4 className="font-medium mb-2">任务计划</h4>
              <ul className="space-y-2 text-sm">
                {workflowState.taskPlan.map((step) => (
                  <li key={step.step} className="flex items-start">
                    <span className="font-medium mr-2">{step.step}.</span>
                    <span className="text-muted-foreground">{step.description}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}; 