"use client";

import { AddTodo } from "../components/AddTodo";
import { Task } from "../components/Task";
import { useTasks } from "../lib/hooks/use-tasks";
import { TaskStatus } from "../lib/tasks.types";
import { AnimatePresence } from "framer-motion";

export function TasksList() {
  const { tasks } = useTasks();
  return (
    <div className="info-card w-full">
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">✍️ 我的待办事项</h1>
        <p className="text-muted-foreground mb-4">在这里管理您的任务和待办事项。</p>
        <AddTodo />

        <AnimatePresence>
          {tasks
            .sort((a, b) => {
              if (a.status === b.status) {
                return a.id - b.id;
              }
              return a.status === TaskStatus.todo ? -1 : 1;
            })
            .map((task) => (
              <Task key={task.id} task={task} />
            ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
