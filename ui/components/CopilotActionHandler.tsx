"use client";

import React from 'react';
import { useCopilotAction } from "@copilotkit/react-core";
import { ToolCallDisplay } from "./ToolCallDisplay";

/**
 * 客户端组件，用于处理Copilot动作
 * 此组件没有自己的UI，只是设置动作处理程序
 */
export const CopilotActionHandler: React.FC = () => {
  // 为所有动作添加自定义渲染器
  useCopilotAction({
    name: "*",
    render: ({ name, args, status, result }: any) => {
      return (
        <ToolCallDisplay
          toolCall={{
            name,
            arguments: args,
            status: status || "running",
            result
          }}
        />
      );
    },
  });
  
  // 返回null，因为这个组件不渲染任何可见内容
  return null;
}; 