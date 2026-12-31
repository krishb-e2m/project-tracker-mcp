"use client";

import { useState } from "react";
import {
  DndContext,
  DragEndEvent,
  DragOverlay,
  DragStartEvent,
  KeyboardSensor,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { Calendar, GripVertical } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { NativeSelect } from "@/components/ui/select";
import {
  initialsFromName,
  OverdueBadge,
  STATUS_LABELS,
  StatusBadge,
  TASK_COLUMNS,
} from "@/components/status-badge";
import type { DueFilter, TaskItem, TaskStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

interface KanbanBoardProps {
  tasks: TaskItem[];
  today: string;
  dueFilter: DueFilter;
  canManage: boolean;
  disabled: boolean;
  savingTaskId: number | null;
  onStatusChange: (taskId: number, status: TaskStatus) => void;
  onOpenTask?: (task: TaskItem) => void;
}

function isTaskStatus(value: string): value is TaskStatus {
  return value === "todo" || value === "in_progress" || value === "qa" || value === "done";
}

function statusOptionsForTask(task: TaskItem): TaskStatus[] {
  return TASK_COLUMNS.map((c) => c.status).filter(
    (status) => status === task.status || task.allowed_statuses.includes(status)
  );
}

function KanbanCardContent({
  task,
  today,
  canManage,
  disabled,
  saving,
  onStatusChange,
  onOpenTask,
  dragHandleProps,
  isOverlay = false,
}: {
  task: TaskItem;
  today: string;
  canManage: boolean;
  disabled: boolean;
  saving: boolean;
  onStatusChange: (taskId: number, status: TaskStatus) => void;
  onOpenTask?: (task: TaskItem) => void;
  dragHandleProps?: React.HTMLAttributes<HTMLButtonElement>;
  isOverlay?: boolean;
}) {
  const isOverdue = task.due_date < today && task.status !== "done";
  const canMove = task.allowed_statuses.some((status) => status !== task.status);
  const options = statusOptionsForTask(task);

  return (
    <article
      className={cn(
        "flex flex-col gap-3 rounded-lg border border-border bg-card p-3 text-card-foreground transition-colors duration-150",
        isOverlay && "border-foreground/40 shadow-md"
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <button
          type="button"
          className="min-w-0 flex-1 text-left text-sm font-medium leading-snug text-foreground underline-offset-4 hover:underline"
          onClick={() => onOpenTask?.(task)}
        >
          {task.title}
        </button>
        {canMove && !disabled && !isOverlay && (
          <button
            type="button"
            className="shrink-0 cursor-grab rounded p-0.5 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground active:cursor-grabbing"
            aria-label={`Drag ${task.title}`}
            {...dragHandleProps}
          >
            <GripVertical className="size-4" />
          </button>
        )}
      </div>

      <p className="text-xs text-muted-foreground">
        {task.client} · {task.project}
        {canManage && task.team ? ` · ${task.team}` : ""}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <Avatar className="size-6">
            <AvatarFallback className="text-[10px]">
              {initialsFromName(task.owner)}
            </AvatarFallback>
          </Avatar>
          <span className="truncate text-xs text-muted-foreground">
            {task.owner ?? "Unassigned"}
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-xs tabular-nums">
          <Calendar className="size-3 text-muted-foreground" />
          <span className={isOverdue ? "font-semibold text-foreground" : "text-muted-foreground"}>
            {task.due_date}
          </span>
          {isOverdue && <OverdueBadge />}
        </div>
      </div>

      {!isOverlay && (
        <div className="flex items-center justify-between gap-2 border-t border-border pt-2.5">
          <label
            htmlFor={`kanban-status-${task.id}`}
            className="text-xs text-muted-foreground"
          >
            Status
          </label>
          {canMove ? (
            <div className="w-32">
              <NativeSelect
                id={`kanban-status-${task.id}`}
                className="h-8 text-xs"
                value={task.status}
                disabled={disabled}
                onChange={(event) => {
                  const value = event.target.value;
                  if (isTaskStatus(value)) {
                    onStatusChange(task.id, value);
                  }
                }}
              >
                {options.map((value) => (
                  <option key={value} value={value}>
                    {STATUS_LABELS[value]}
                  </option>
                ))}
              </NativeSelect>
            </div>
          ) : (
            <StatusBadge status={task.status} />
          )}
        </div>
      )}
      {saving && <span className="text-xs text-muted-foreground">Saving...</span>}
    </article>
  );
}

function DraggableKanbanCard(props: {
  task: TaskItem;
  today: string;
  canManage: boolean;
  disabled: boolean;
  saving: boolean;
  onStatusChange: (taskId: number, status: TaskStatus) => void;
  onOpenTask?: (task: TaskItem) => void;
}) {
  const canMove = props.task.allowed_statuses.some((status) => status !== props.task.status);
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `task-${props.task.id}`,
    data: { task: props.task },
    disabled: props.disabled || !canMove,
  });

  const style = transform
    ? {
        transform: CSS.Translate.toString(transform),
      }
    : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={cn(isDragging && "opacity-40")}
    >
      <KanbanCardContent
        {...props}
        dragHandleProps={{ ...attributes, ...listeners }}
      />
    </div>
  );
}

function DroppableKanbanColumn({
  status,
  label,
  tasks,
  activeTask,
  dueFilter,
  today,
  canManage,
  disabled,
  savingTaskId,
  onStatusChange,
  onOpenTask,
}: {
  status: TaskStatus;
  label: string;
  tasks: TaskItem[];
  activeTask: TaskItem | null;
  dueFilter: DueFilter;
  today: string;
  canManage: boolean;
  disabled: boolean;
  savingTaskId: number | null;
  onStatusChange: (taskId: number, status: TaskStatus) => void;
  onOpenTask?: (task: TaskItem) => void;
}) {
  const canDrop =
    activeTask !== null &&
    activeTask.status !== status &&
    activeTask.allowed_statuses.includes(status);

  const { isOver, setNodeRef } = useDroppable({
    id: status,
    disabled: !canDrop,
  });

  const excludesDone = status === "done" && dueFilter !== "all";

  return (
    <section
      ref={setNodeRef}
      aria-label={`${label}, ${tasks.length} tasks`}
      className={cn(
        "flex min-h-[220px] flex-col gap-2.5 rounded-xl border bg-muted/40 p-3 transition-colors duration-150",
        isOver && canDrop
          ? "border-foreground bg-accent"
          : canDrop
            ? "border-dashed border-foreground/40"
            : "border-border"
      )}
    >
      <div className="flex items-center justify-between px-1 pb-1">
        <span className="text-xs font-semibold text-foreground">{label}</span>
        <Badge variant="secondary" className="tabular-nums">
          {tasks.length}
        </Badge>
      </div>

      {tasks.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border px-3 py-6 text-center text-xs text-muted-foreground">
          {excludesDone
            ? "Done tasks are hidden under this filter."
            : "No tasks in this column."}
        </p>
      ) : (
        <div className="flex flex-col gap-2.5">
          {tasks.map((task) => (
            <DraggableKanbanCard
              key={task.id}
              task={task}
              today={today}
              canManage={canManage}
              disabled={disabled}
              saving={savingTaskId === task.id}
              onStatusChange={onStatusChange}
              onOpenTask={onOpenTask}
            />
          ))}
        </div>
      )}
    </section>
  );
}

export function KanbanBoard({
  tasks,
  today,
  dueFilter,
  canManage,
  disabled,
  savingTaskId,
  onStatusChange,
  onOpenTask,
}: KanbanBoardProps) {
  const [activeTask, setActiveTask] = useState<TaskItem | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor)
  );

  function handleDragStart(event: DragStartEvent) {
    const task = event.active.data.current?.task as TaskItem | undefined;
    setActiveTask(task ?? null);
  }

  function handleDragEnd(event: DragEndEvent) {
    const task = event.active.data.current?.task as TaskItem | undefined;
    const targetStatus = event.over?.id;
    setActiveTask(null);

    if (
      !task ||
      typeof targetStatus !== "string" ||
      !isTaskStatus(targetStatus) ||
      task.status === targetStatus ||
      !task.allowed_statuses.includes(targetStatus)
    ) {
      return;
    }
    onStatusChange(task.id, targetStatus);
  }

  return (
    <DndContext
      sensors={sensors}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
      onDragCancel={() => setActiveTask(null)}
    >
      <div className="w-full overflow-x-auto pb-2">
        <div className="grid min-w-[920px] grid-cols-4 gap-4 lg:min-w-0">
          {TASK_COLUMNS.map((column) => (
            <DroppableKanbanColumn
              key={column.status}
              status={column.status}
              label={column.label}
              tasks={tasks.filter((task) => task.status === column.status)}
              activeTask={activeTask}
              dueFilter={dueFilter}
              today={today}
              canManage={canManage}
              disabled={disabled}
              savingTaskId={savingTaskId}
              onStatusChange={onStatusChange}
              onOpenTask={onOpenTask}
            />
          ))}
        </div>
      </div>
      <DragOverlay>
        {activeTask ? (
          <KanbanCardContent
            task={activeTask}
            today={today}
            canManage={canManage}
            disabled={false}
            saving={false}
            onStatusChange={onStatusChange}
            isOverlay
          />
        ) : null}
      </DragOverlay>
    </DndContext>
  );
}
