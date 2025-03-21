"use client";

import { useState, useCallback, useEffect } from "react";
import { useCoAgent } from "@copilotkit/react-core";
import { useLocalStorage } from "./useLocalStorage";

// 定义连接类型
export type ConnectionType = "stdio" | "sse";

// 定义STDIO配置结构
export interface StdioConfig {
  command: string;
  args: string[];
  transport: "stdio";
}

// 定义SSE配置结构
export interface SSEConfig {
  url: string;
  transport: "sse";
}

// 服务器配置联合类型
export type ServerConfig = StdioConfig | SSEConfig;

// 为状态定义一个通用类型
interface AgentState {
  mcp_config: Record<string, ServerConfig>;
}

// 本地存储键
const STORAGE_KEY = "mcp-agent-state";

export function useMCPConfig() {
  // 使用localStorage持久化存储
  const [savedConfigs, setSavedConfigs] = useLocalStorage<
    Record<string, ServerConfig>
  >(STORAGE_KEY, {});

  // 初始化Agent状态
  const { state: agentState, setState: setAgentState } = useCoAgent<AgentState>(
    {
      name: "agent",
      initialState: {
        mcp_config: savedConfigs,
      },
    }
  );

  // 简单获取器
  const configs = agentState?.mcp_config || {};

  // 简单设置器
  const setConfigs = useCallback((newConfigs: Record<string, ServerConfig>) => {
    setAgentState({ ...agentState, mcp_config: newConfigs });
    setSavedConfigs(newConfigs);
  }, [agentState, setAgentState, setSavedConfigs]);

  // 添加配置
  const addConfig = useCallback((name: string, config: ServerConfig) => {
    if (!name) return;
    
    setConfigs({
      ...configs,
      [name]: config,
    });
  }, [configs, setConfigs]);

  // 移除配置
  const removeConfig = useCallback((name: string) => {
    const newConfigs = { ...configs };
    delete newConfigs[name];
    setConfigs(newConfigs);
  }, [configs, setConfigs]);

  // 获取配置统计信息
  const statistics = {
    totalServers: Object.keys(configs).length,
    stdioServers: Object.values(configs).filter(
      (config) => config.transport === "stdio"
    ).length,
    sseServers: Object.values(configs).filter(
      (config) => config.transport === "sse"
    ).length,
  };

  // 为langgraph agent准备的MCP配置格式
  const getLangGraphMCPConfig = useCallback(() => {
    const result: Record<string, any> = {};
    
    Object.entries(configs).forEach(([key, config]) => {
      if (config.transport === "sse") {
        // 转换为langgraph agent期望的格式
        result[key] = {
          name: key,
          serverUrl: (config as SSEConfig).url,
          serverType: "sse"
        };
      } else if (config.transport === "stdio") {
        // 转换stdio配置为langgraph可理解的格式
        result[key] = {
          name: key,
          serverType: "stdio",
          command: (config as StdioConfig).command,
          args: (config as StdioConfig).args
        };
      }
    });
    
    return result;
  }, [configs]);

  // 同步到Agent状态
  useEffect(() => {
    if (Object.keys(savedConfigs).length > 0 && !agentState?.mcp_config) {
      setAgentState({ ...agentState, mcp_config: savedConfigs });
    }
  }, [savedConfigs, agentState, setAgentState]);

  return {
    configs,
    setConfigs,
    addConfig,
    removeConfig,
    statistics,
    getLangGraphMCPConfig,
  };
} 