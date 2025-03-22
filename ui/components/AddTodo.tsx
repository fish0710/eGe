import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { useState } from "react";
import { useTasks } from "@/lib/hooks/use-tasks";
import { PlusIcon } from "lucide-react";

export function AddTodo() {
  const [title, setTitle] = useState("");
  const { addTask } = useTasks();

  const handleAddTask = () => {
    addTask(title);
    setTitle("");
  };

  return (
    <form onSubmit={(e) => e.preventDefault()}>
      <div className="flex items-center mb-4">
        <Input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          type="text"
          placeholder="添加新的待办事项..."
          className="flex-1 mr-2 bg-secondary text-secondary-foreground rounded-full px-4 py-2"
        />
        <Button 
          type="submit" 
          disabled={!title} 
          onClick={handleAddTask}
          className="rounded-full bg-primary hover:bg-primary/90"
        >
          <PlusIcon className="w-4 h-4 mr-1" />
          添加
        </Button>
      </div>
    </form>
  );
}
