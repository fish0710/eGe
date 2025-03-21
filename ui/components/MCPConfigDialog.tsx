"use client";

import { useState, useEffect } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "../components/ui/dialog";
import { Button } from "../components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "../components/ui/select";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { AlertCircle, ExternalLink, Plus, Trash } from "lucide-react";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "../components/ui/tabs";
import { Alert, AlertDescription } from "../components/ui/alert";
import { useMCPConfig, ConnectionType, StdioConfig, SSEConfig } from "../lib/hooks/use-mcp-config";
import { Badge } from "../components/ui/badge";

interface MCPConfigDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MCPConfigDialog({ open, onOpenChange }: MCPConfigDialogProps) {
  const { configs, addConfig, removeConfig, statistics } = useMCPConfig();
  
  const [serverName, setServerName] = useState("");
  const [connectionType, setConnectionType] = useState<ConnectionType>("sse");
  const [command, setCommand] = useState("");
  const [args, setArgs] = useState("");
  const [url, setUrl] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [editingServer, setEditingServer] = useState("");
  const [currentTab, setCurrentTab] = useState("servers");
  const [showAddForm, setShowAddForm] = useState(false);

  // 验证函数
  const isFormValid = () => {
    if (!serverName) return false;
    if (connectionType === "stdio" && !command) return false;
    if (connectionType === "sse" && !url) return false;
    return true;
  };

  // 清除表单
  const resetForm = () => {
    setServerName("");
    setCommand("");
    setArgs("");
    setUrl("");
    setIsEditing(false);
    setEditingServer("");
  };

  // 处理表单提交
  const handleSubmit = () => {
    if (!isFormValid()) return;

    const config = connectionType === "stdio"
      ? {
          command,
          args: args.split(" ").filter(arg => arg.trim() !== ""),
          transport: "stdio" as const,
        }
      : {
          url,
          transport: "sse" as const,
        };

    addConfig(serverName, config);
    resetForm();
    setShowAddForm(false);
  };

  // 处理编辑服务器
  const handleEdit = (name: string) => {
    const config = configs[name];
    setServerName(name);
    setConnectionType(config.transport);
    
    if (config.transport === "stdio") {
      const stdioConfig = config as StdioConfig;
      setCommand(stdioConfig.command);
      setArgs(stdioConfig.args.join(" "));
    } else {
      const sseConfig = config as SSEConfig;
      setUrl(sseConfig.url);
    }
    
    setIsEditing(true);
    setEditingServer(name);
    setShowAddForm(true);
  };

  // 处理删除服务器
  const handleDelete = (name: string) => {
    const confirmed = window.confirm(`是否确认删除服务器 "${name}"?`);
    if (confirmed) {
      removeConfig(name);
      if (editingServer === name) {
        resetForm();
        setShowAddForm(false);
      }
    }
  };

  // 添加服务器的表单
  const renderAddForm = () => (
    <div className="space-y-4 p-4 border rounded-md bg-gray-50">
      <div className="flex justify-between items-center">
        <h3 className="text-lg font-semibold">
          {isEditing ? "编辑服务器" : "添加新服务器"}
        </h3>
        <Button 
          variant="ghost" 
          size="sm"
          onClick={() => {
            resetForm();
            setShowAddForm(false);
          }}
        >
          取消
        </Button>
      </div>

      <div className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="server-name">服务器名称</Label>
          <Input
            id="server-name"
            placeholder="例如: 笔记服务, 数据处理"
            value={serverName}
            onChange={(e) => setServerName(e.target.value)}
            disabled={isEditing}
          />
        </div>

        <div className="space-y-2">
          <Label>连接类型</Label>
          <div className="flex space-x-4">
            <Label className="flex items-center space-x-2 cursor-pointer">
              <input
                type="radio"
                checked={connectionType === "stdio"}
                onChange={() => setConnectionType("stdio")}
                className="w-4 h-4"
              />
              <span>标准IO (STDIO)</span>
            </Label>
            <Label className="flex items-center space-x-2 cursor-pointer">
              <input
                type="radio"
                checked={connectionType === "sse"}
                onChange={() => setConnectionType("sse")}
                className="w-4 h-4"
              />
              <span>服务器发送事件 (SSE)</span>
            </Label>
          </div>
        </div>

        {connectionType === "stdio" ? (
          <>
            <div className="space-y-2">
              <Label htmlFor="command">命令</Label>
              <Input
                id="command"
                placeholder="例如: python, node"
                value={command}
                onChange={(e) => setCommand(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="args">参数</Label>
              <Input
                id="args"
                placeholder="例如: script.py --arg=value"
                value={args}
                onChange={(e) => setArgs(e.target.value)}
              />
            </div>
          </>
        ) : (
          <div className="space-y-2">
            <Label htmlFor="url">URL</Label>
            <Input
              id="url"
              placeholder="例如: http://localhost:8080/sse"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
            />
          </div>
        )}

        <div className="pt-2 flex justify-end">
          <Button 
            onClick={handleSubmit}
            disabled={!isFormValid()}
          >
            {isEditing ? "保存更改" : "添加服务器"}
          </Button>
        </div>
      </div>
    </div>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[800px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center">
            <svg
              xmlns="http://www.w3.org/2000/svg"
              className="h-6 w-6 mr-2 text-gray-700"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M5 12h14M5 12a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v4a2 2 0 01-2 2M5 12a2 2 0 00-2 2v4a2 2 0 002 2h14a2 2 0 002-2v-4a2 2 0 00-2-2m-2-4h.01M17 16h.01"
              />
            </svg>
            MCP 服务器配置
          </DialogTitle>
        </DialogHeader>

        <Tabs value={currentTab} onValueChange={setCurrentTab}>
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="servers">服务器列表</TabsTrigger>
            <TabsTrigger value="info">帮助信息</TabsTrigger>
          </TabsList>
          
          <TabsContent value="servers" className="space-y-4 py-4">
            {/* 服务器统计 */}
            <div className="grid grid-cols-3 gap-4">
              <div className="bg-white border rounded-md p-4">
                <div className="text-sm text-gray-500">总服务器</div>
                <div className="text-3xl font-bold">{statistics.totalServers}</div>
              </div>
              <div className="bg-white border rounded-md p-4">
                <div className="text-sm text-gray-500">STDIO 服务器</div>
                <div className="text-3xl font-bold">{statistics.stdioServers}</div>
              </div>
              <div className="bg-white border rounded-md p-4">
                <div className="text-sm text-gray-500">SSE 服务器</div>
                <div className="text-3xl font-bold">{statistics.sseServers}</div>
              </div>
            </div>
            
            {/* 添加服务器按钮 */}
            {!showAddForm && (
              <Button 
                className="w-full"
                onClick={() => {
                  resetForm();
                  setShowAddForm(true);
                }}
              >
                <Plus className="w-4 h-4 mr-2" />
                添加服务器
              </Button>
            )}
            
            {/* 添加/编辑表单 */}
            {showAddForm && renderAddForm()}
            
            {/* 服务器列表 */}
            <div className="space-y-4">
              <h3 className="text-lg font-semibold">已配置服务器</h3>
              
              {Object.keys(configs).length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  尚未配置任何服务器。点击&quot;添加服务器&quot;按钮开始配置。
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {Object.entries(configs).map(([name, config]) => (
                    <div key={name} className="border rounded-md p-4">
                      <div className="flex justify-between items-start">
                        <div>
                          <h4 className="font-medium">{name}</h4>
                          <Badge variant={config.transport === "stdio" ? "outline" : "secondary"} className="mt-1">
                            {config.transport.toUpperCase()}
                          </Badge>
                        </div>
                        <div className="flex space-x-2">
                          <Button 
                            variant="ghost" 
                            size="sm"
                            onClick={() => handleEdit(name)}
                          >
                            编辑
                          </Button>
                          <Button 
                            variant="ghost" 
                            size="sm"
                            onClick={() => handleDelete(name)}
                          >
                            <Trash className="w-4 h-4 text-red-500" />
                          </Button>
                        </div>
                      </div>
                      <div className="mt-2 text-sm text-gray-500">
                        {config.transport === "stdio" ? (
                          <>
                            <div>命令: {(config as StdioConfig).command}</div>
                            <div className="truncate">
                              参数: {(config as StdioConfig).args.join(" ")}
                            </div>
                          </>
                        ) : (
                          <div className="truncate">URL: {(config as SSEConfig).url}</div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
            
            {/* 外部MCP链接 */}
            <div className="mt-8 pt-4 border-t text-center text-sm text-gray-500">
              更多MCP服务器可在网络上获取，例如{" "}
              <a
                href="https://mcp.composio.dev/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-gray-700 hover:text-gray-900 inline-flex items-center mr-2"
              >
                mcp.composio.dev
                <ExternalLink className="w-3 h-3 ml-1" />
              </a>
              和{" "}
              <a
                href="https://www.mcp.run/"
                target="_blank"
                rel="noopener noreferrer"
                className="text-gray-700 hover:text-gray-900 inline-flex items-center"
              >
                mcp.run
                <ExternalLink className="w-3 h-3 ml-1" />
              </a>
            </div>
          </TabsContent>
          
          <TabsContent value="info" className="space-y-4 py-4">
            <Alert>
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                MCP (Machine Control Protocol) 是一种用于AI服务的标准协议。
              </AlertDescription>
            </Alert>
            
            <div className="space-y-2">
              <h3 className="text-lg font-semibold">什么是MCP?</h3>
              <p>
                Machine Control Protocol (MCP) 是一种允许AI助手与外部工具和服务交互的标准协议。
                通过配置MCP服务器，您可以扩展AI助手的能力，使其能够执行文件操作、数据库查询等特定任务。
              </p>
            </div>
            
            <div className="space-y-2">
              <h3 className="text-lg font-semibold">连接类型</h3>
              <ul className="list-disc list-inside space-y-2">
                <li>
                  <span className="font-medium">SSE (Server-Sent Events)</span> - 
                  基于HTTP的单向通信方式，适用于通过URL连接到远程MCP服务器。
                </li>
                <li>
                  <span className="font-medium">STDIO (Standard Input/Output)</span> - 
                  使用标准输入输出流来与本地运行的MCP服务器通信，通常通过命令行启动。
                </li>
              </ul>
            </div>
            
            <div className="space-y-2">
              <h3 className="text-lg font-semibold">相关链接</h3>
              <ul className="space-y-2">
                <li>
                  <a 
                    href="https://github.com/CopilotKit/mcp-client-langgraph" 
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center text-blue-600 hover:underline"
                  >
                    MCP Client GitHub 仓库
                    <ExternalLink className="w-3 h-3 ml-1" />
                  </a>
                </li>
                <li>
                  <a 
                    href="https://docs.copilotkit.ai/" 
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center text-blue-600 hover:underline"
                  >
                    CopilotKit 文档
                    <ExternalLink className="w-3 h-3 ml-1" />
                  </a>
                </li>
              </ul>
            </div>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
} 