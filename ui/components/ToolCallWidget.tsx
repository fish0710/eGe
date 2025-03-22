import React, { useState, useRef, useEffect } from 'react';
import { Wrench } from 'lucide-react';

interface ToolCallProps {
  name: string;
  args: Record<string, any>;
  result?: string | Record<string, any>;
  status?: string;
}

export const ToolCallWidget: React.FC<ToolCallProps> = ({ 
  name, 
  args, 
  result,
  status = "running" 
}) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const widgetRef = useRef<HTMLDivElement>(null);
  
  useEffect(() => {
    // 创建滚动效果
    if (widgetRef.current) {
      widgetRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, []);

  const toggleExpand = () => {
    setIsExpanded(!isExpanded);
  };

  // 格式化JSON显示
  const formatJSON = (obj: any) => {
    try {
      return JSON.stringify(obj, null, 2);
    } catch {
      return String(obj);
    }
  };

  // 状态颜色映射
  const statusColors: Record<string, string> = {
    running: "text-yellow-600 bg-yellow-50",
    success: "text-green-600 bg-green-50",
    error: "text-red-600 bg-red-50",
    pending: "text-blue-600 bg-blue-50",
  };

  const statusColor = statusColors[status.toLowerCase()] || "text-muted-foreground bg-muted";

  return (
    <div ref={widgetRef} className="mb-2 rounded-lg border border-border overflow-hidden shadow-sm">
      {/* 头部 - 始终可见 */}
      <div 
        className="flex items-center justify-between p-3 bg-muted/20 cursor-pointer hover:bg-muted/30 transition-colors"
        onClick={toggleExpand}
      >
        <div className="flex items-center space-x-2">
          <Wrench className="h-4 w-4 text-primary" />
          <div className="font-medium text-primary">{name}</div>
          <div className={`text-xs px-2 py-1 rounded-full ${statusColor}`}>
            {status}
          </div>
        </div>
        <div 
          className="text-muted-foreground transition-transform transform"
          aria-label={isExpanded ? "折叠" : "展开"}
        >
          <svg 
            className={`h-5 w-5 transition-transform ${isExpanded ? "rotate-180" : ""}`} 
            xmlns="http://www.w3.org/2000/svg" 
            viewBox="0 0 20 20" 
            fill="currentColor"
          >
            <path fillRule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clipRule="evenodd" />
          </svg>
        </div>
      </div>

      {/* 详情 - 展开时可见 */}
      {isExpanded && (
        <div className="p-3 border-t border-border">
          {/* 参数部分 */}
          {args && Object.keys(args).length > 0 && (
            <div className="mb-3">
              <div className="text-xs font-medium text-muted-foreground mb-1">参数:</div>
              <pre className="text-xs bg-card p-2 rounded overflow-x-auto max-h-40">
                {formatJSON(args)}
              </pre>
            </div>
          )}

          {/* 结果部分 - 仅当有结果时显示 */}
          {result && (
            <div>
              <div className="text-xs font-medium text-muted-foreground mb-1">结果:</div>
              <pre className="text-xs bg-card p-2 rounded overflow-x-auto max-h-40">
                {typeof result === 'string' ? result : formatJSON(result)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}; 