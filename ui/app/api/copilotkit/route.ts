import {
    CopilotRuntime,
    copilotRuntimeNextJSAppRouterEndpoint,
    OpenAIAdapter,
    langGraphPlatformEndpoint,
    ExperimentalEmptyAdapter
  } from '@copilotkit/runtime';
  import OpenAI from 'openai';
  import { NextRequest } from 'next/server';
   
  const openai = new OpenAI({
    apiKey: process.env.OPENAI_API_KEY,
    baseURL: process.env.OPENAI_API_BASE,
    fetch: (url, init) => {
      if (!init?.body) {
        return fetch(url, init);
      }
      const body = JSON.parse(init?.body?.toString() || '{}')
      body?.messages?.forEach((message: any) => {
        if (message?.role === 'developer') {
            message.role = 'system';
        }
      });
       // 将修改后的body转换为字符串
       const modifiedBody = JSON.stringify(body);
      
       const newInit = {
        ...init,
        body: modifiedBody,
        headers: new Headers(init.headers) // 创建新的 Headers 对象
      };
      
      // 设置正确的 Content-Length
      newInit.headers.set('Content-Length', Buffer.byteLength(modifiedBody).toString());
      return fetch(url, newInit);
    },
  });
  const serviceAdapter = new OpenAIAdapter({
    openai,
    model: 'qwen-plus',
  });
  // const serviceAdapter = new ExperimentalEmptyAdapter();
  const runtime = new CopilotRuntime({
    remoteEndpoints:[
        // {
        //     // url:'http://localhost:8000'
        // }
        langGraphPlatformEndpoint({
            deploymentUrl: "http://localhost:8000",
            langsmithApiKey: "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",
            agents: [ // List any agents available under "graphs" list in your langgraph.json file; give each a description explaining when it should be called.
              {
                name: 'agent', 
                description: 'A helpful LLM agent.',
                assistantId: 'agent', // optional, but recommended!
                // @ts-ignore - 我们需要扩展LangGraphPlatformAgent类型以支持此字段
                getInputFromInitialAssessment: (initialAssessment: any) => {
                  // 提取MCP配置数据
                  let mcpConfig = {};
                  
                  try {
                    // 查找包含MCP配置的对话上下文
                    const mcpConfigContext = initialAssessment.context.find(
                      (ctx: any) => ctx.description === "The MCP server configurations"
                    );
                    
                    if (mcpConfigContext && mcpConfigContext.value) {
                      mcpConfig = JSON.parse(mcpConfigContext.value);
                    }
                  } catch (error) {
                    console.error("解析MCP配置出错:", error);
                  }
                  
                  // 返回包含用户消息和MCP配置的输入
                  return {
                    messages: initialAssessment.messages,
                    mcp_config: mcpConfig
                  };
                }
              }
            ]
          }),
      
    ]
  });
   
  export const POST = async (req: NextRequest) => {
    const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
      runtime,
      serviceAdapter,
      endpoint: '/api/copilotkit',
    });
   
    return handleRequest(req);
  };