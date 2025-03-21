"use client";

import { useState } from "react";
import { TasksList } from "../components/TasksList";
import { TasksProvider } from "../lib/hooks/use-tasks";
import { MCPConfigDialog } from "../components/MCPConfigDialog";
import { CopilotSidebar } from "@copilotkit/react-ui"; 
import "@copilotkit/react-ui/styles.css"; 
import { Settings } from "lucide-react";
import { Button } from "../components/ui/button";

export default function Home() {
  const [mcpDialogOpen, setMcpDialogOpen] = useState(false);
  
  return (
   <>
     <div className="flex items-center justify-between p-4 border-b">
       <h1 className="text-xl font-bold">智能对话助手</h1>
       <Button variant="ghost" size="icon" onClick={() => setMcpDialogOpen(true)}>
         <Settings className="h-5 w-5" />
       </Button>
     </div>
     <MCPConfigDialog 
       open={mcpDialogOpen} 
       onOpenChange={setMcpDialogOpen} 
     />
     <TasksProvider>
      <TasksList />
     </TasksProvider>
     <CopilotSidebar />
   </>
  );
}
