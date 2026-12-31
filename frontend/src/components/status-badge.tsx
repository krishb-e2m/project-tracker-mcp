import {
  AlertCircle,
  CheckCircle2,
  Circle,
  CircleDot,
  Clock,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { TaskStatus, UserRole } from "@/lib/api";

export const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  qa: "QA",
  done: "Done",
};

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: "Admin",
  ai_engineer: "AI Engineer",
  associate_ai_engineer: "Associate AI Engineer",
  ai_intern: "AI Intern",
};

export const ROLE_OPTIONS: UserRole[] = [
  "ai_intern",
  "associate_ai_engineer",
  "ai_engineer",
  "admin",
];

export const TASK_COLUMNS: { status: TaskStatus; label: string }[] = [
  { status: "todo", label: "To do" },
  { status: "in_progress", label: "In progress" },
  { status: "qa", label: "QA" },
  { status: "done", label: "Done" },
];

export function initialsFromName(name: string | null | undefined): string {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].charAt(0).toUpperCase();
  return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase();
}

export function StatusBadge({ status }: { status: TaskStatus }) {
  if (status === "todo") {
    return (
      <Badge variant="outline">
        <Circle className="size-3" />
        {STATUS_LABELS.todo}
      </Badge>
    );
  }
  if (status === "in_progress") {
    return (
      <Badge variant="secondary">
        <CircleDot className="size-3" />
        {STATUS_LABELS.in_progress}
      </Badge>
    );
  }
  if (status === "qa") {
    return (
      <Badge variant="dashed">
        <Clock className="size-3" />
        {STATUS_LABELS.qa}
      </Badge>
    );
  }
  return (
    <Badge variant="default">
      <CheckCircle2 className="size-3" />
      {STATUS_LABELS.done}
    </Badge>
  );
}

export function OverdueBadge() {
  return (
    <Badge variant="overdue">
      <AlertCircle className="size-3" />
      Overdue
    </Badge>
  );
}
