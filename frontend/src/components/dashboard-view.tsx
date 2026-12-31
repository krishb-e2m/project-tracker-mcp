"use client";

import { useMemo } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FolderKanban,
  ListTodo,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { DashboardSkeleton } from "@/components/skeleton-rows";
import { OverdueBadge, StatusBadge } from "@/components/status-badge";
import type {
  ClientItem,
  ProjectItem,
  TaskItem,
  TaskListResponse,
  UserRole,
} from "@/lib/api";

interface DashboardViewProps {
  role: UserRole;
  taskData: TaskListResponse | null;
  clients: ClientItem[];
  projects: ProjectItem[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onOpenBoard: (clientName?: string) => void;
  onOpenReview: () => void;
}

const CHART_SHADES = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
];

export function DashboardView({
  role,
  taskData,
  clients,
  projects,
  loading,
  error,
  onRetry,
  onOpenBoard,
  onOpenReview,
}: DashboardViewProps) {
  const stats = useMemo(() => {
    const items = taskData?.items ?? [];
    const today = taskData?.today ?? "";
    const todo = items.filter((t) => t.status === "todo").length;
    const inProgress = items.filter((t) => t.status === "in_progress").length;
    const qa = items.filter((t) => t.status === "qa").length;
    const done = items.filter((t) => t.status === "done").length;
    const active = todo + inProgress + qa;
    const overdue = items.filter((t) => t.due_date < today && t.status !== "done").length;

    const byStatus = [
      { name: "To do", count: todo },
      { name: "In progress", count: inProgress },
      { name: "QA", count: qa },
      { name: "Done", count: done },
    ];

    const byClientMap = new Map<string, number>();
    for (const [name, count] of Object.entries(taskData?.counts_per_client ?? {})) {
      byClientMap.set(name, count);
    }
    const byClient = Array.from(byClientMap.entries())
      .map(([name, count]) => ({
        name: name.length > 16 ? `${name.slice(0, 15)}…` : name,
        fullName: name,
        count,
      }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 6);

    const projectMap = new Map<string, { client: string; project: string; done: number; total: number }>();
    for (const task of items) {
      const key = `${task.client}::${task.project}`;
      const existing = projectMap.get(key) ?? {
        client: task.client,
        project: task.project,
        done: 0,
        total: 0,
      };
      existing.total += 1;
      if (task.status === "done") existing.done += 1;
      projectMap.set(key, existing);
    }
    const projectProgress = Array.from(projectMap.values())
      .sort((a, b) => b.total - a.total)
      .slice(0, 6);

    const attentionTasks: TaskItem[] = items
      .filter((t) => t.status !== "done")
      .sort((a, b) => a.due_date.localeCompare(b.due_date))
      .slice(0, 6);

    return {
      totalTasks: taskData?.total ?? 0,
      todo,
      inProgress,
      qa,
      done,
      active,
      overdue,
      byStatus,
      byClient,
      projectProgress,
      attentionTasks,
      today,
    };
  }, [taskData]);

  if (loading) return <DashboardSkeleton />;

  if (error) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-foreground bg-card p-4 text-sm">
        <span className="flex items-center gap-2">
          <AlertCircle className="size-4 shrink-0" />
          {error}
        </span>
        <Button variant="outline" size="sm" onClick={onRetry}>
          Retry
        </Button>
      </div>
    );
  }

  const projectCount =
    role === "admin" ? projects.length : stats.projectProgress.length;
  const canReview = role !== "ai_intern";

  return (
    <div className="space-y-6">
      {taskData?.truncated && (
        <div className="rounded-lg border border-dashed border-foreground/40 bg-muted/50 px-4 py-2.5 text-xs text-muted-foreground">
          Showing counts from the first {taskData.items.length} of {taskData.total} matching
          tasks (API limit 200).
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="gap-2 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <span>{role === "admin" ? "Total projects" : "Active projects"}</span>
            <FolderKanban className="size-4" />
          </div>
          <div className="text-2xl font-semibold tabular-nums tracking-tight">
            {projectCount}
          </div>
          <p className="text-xs text-muted-foreground tabular-nums">
            {role === "admin"
              ? `${clients.length} ${clients.length === 1 ? "client" : "clients"} tracked`
              : "With visible tasks"}
          </p>
        </Card>

        <Card className="gap-2 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <span>Active tasks</span>
            <ListTodo className="size-4" />
          </div>
          <div className="text-2xl font-semibold tabular-nums tracking-tight">
            {stats.active}
          </div>
          <p className="text-xs text-muted-foreground tabular-nums">
            {stats.todo} to do · {stats.inProgress} in progress
          </p>
        </Card>

        <Card className="gap-2 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <span>Completed tasks</span>
            <CheckCircle2 className="size-4" />
          </div>
          <div className="text-2xl font-semibold tabular-nums tracking-tight">
            {stats.done}
          </div>
          <p className="text-xs text-muted-foreground tabular-nums">
            {stats.totalTasks > 0
              ? `${Math.round((stats.done / stats.totalTasks) * 100)}% of loaded tasks`
              : "No tasks loaded"}
          </p>
        </Card>

        <Card className="gap-2 p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <span>Pending QA / overdue</span>
            <Clock className="size-4" />
          </div>
          <div className="text-2xl font-semibold tabular-nums tracking-tight">
            {stats.qa}
          </div>
          <p className="text-xs text-muted-foreground tabular-nums">
            {stats.overdue} overdue across visible tasks
          </p>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="gap-4 p-5">
          <CardHeader>
            <CardTitle className="text-sm font-semibold">Tasks by status</CardTitle>
            <CardDescription className="text-xs">
              Distribution across To do, In progress, QA, and Done.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={stats.byStatus}
                margin={{ top: 8, right: 8, left: -20, bottom: 0 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke="var(--border)"
                />
                <XAxis
                  dataKey="name"
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                  axisLine={{ stroke: "var(--border)" }}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                  axisLine={false}
                  tickLine={false}
                />
                <RechartsTooltip
                  cursor={{ fill: "var(--muted)" }}
                  contentStyle={{
                    backgroundColor: "var(--popover)",
                    borderColor: "var(--border)",
                    borderRadius: "8px",
                    fontSize: "12px",
                    color: "var(--popover-foreground)",
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]} maxBarSize={52}>
                  {stats.byStatus.map((entry, idx) => (
                    <Cell
                      key={entry.name}
                      fill={CHART_SHADES[idx % CHART_SHADES.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="gap-4 p-5">
          <CardHeader>
            <CardTitle className="text-sm font-semibold">Tasks by client</CardTitle>
            <CardDescription className="text-xs">
              Top clients ordered by matching task count.
            </CardDescription>
          </CardHeader>
          <CardContent className="h-64 w-full min-w-0">
            {stats.byClient.length === 0 ? (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                No task data available yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={stats.byClient}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 16, bottom: 0 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    horizontal={false}
                    stroke="var(--border)"
                  />
                  <XAxis
                    type="number"
                    allowDecimals={false}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                    axisLine={{ stroke: "var(--border)" }}
                    tickLine={false}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={110}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <RechartsTooltip
                    cursor={{ fill: "var(--muted)" }}
                    contentStyle={{
                      backgroundColor: "var(--popover)",
                      borderColor: "var(--border)",
                      borderRadius: "8px",
                      fontSize: "12px",
                      color: "var(--popover-foreground)",
                    }}
                  />
                  <Bar
                    dataKey="count"
                    fill="var(--chart-1)"
                    radius={[0, 6, 6, 0]}
                    barSize={18}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="gap-4 p-5 lg:col-span-1">
          <CardHeader className="flex-row items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-semibold">Project progress</CardTitle>
              <CardDescription className="text-xs">
                Completion across visible projects.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {stats.projectProgress.length === 0 ? (
              <p className="text-sm text-muted-foreground">No project tasks yet.</p>
            ) : (
              stats.projectProgress.map((proj) => {
                const pct = proj.total > 0 ? Math.round((proj.done / proj.total) * 100) : 0;
                return (
                  <div key={`${proj.client}-${proj.project}`} className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <button
                        type="button"
                        className="truncate text-left font-medium text-foreground underline-offset-4 hover:underline"
                        onClick={() => onOpenBoard(role === "admin" ? proj.client : undefined)}
                      >
                        {proj.project}
                        <span className="font-normal text-muted-foreground">
                          {" "}
                          · {proj.client}
                        </span>
                      </button>
                      <span className="shrink-0 text-muted-foreground tabular-nums">
                        {proj.done}/{proj.total} ({pct}%)
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                      <div
                        className="h-full rounded-full bg-primary transition-all duration-150"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        <Card className="gap-4 p-5 lg:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm font-semibold">Upcoming & overdue</CardTitle>
              <CardDescription className="text-xs">
                Open tasks sorted by earliest due date (today IST: {stats.today || "—"}).
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              {canReview && stats.qa > 0 && (
                <Button variant="outline" size="sm" onClick={onOpenReview}>
                  Review QA ({stats.qa})
                </Button>
              )}
              <Button size="sm" onClick={() => onOpenBoard()}>
                Open board
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {stats.attentionTasks.length === 0 ? (
              <p className="text-sm text-muted-foreground">No open tasks right now.</p>
            ) : (
              <Table>
                <TableCaption>Upcoming and overdue tasks</TableCaption>
                <TableHeader>
                  <TableRow>
                    <TableHead>Task</TableHead>
                    <TableHead>Client</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Due</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {stats.attentionTasks.map((task) => {
                    const isOverdue = task.due_date < stats.today && task.status !== "done";
                    return (
                      <TableRow key={task.id}>
                        <TableCell className="font-medium">{task.title}</TableCell>
                        <TableCell className="text-muted-foreground">{task.client}</TableCell>
                        <TableCell>
                          <StatusBadge status={task.status} />
                        </TableCell>
                        <TableCell className="whitespace-nowrap tabular-nums">
                          <div className="flex items-center gap-2">
                            <span className={isOverdue ? "font-semibold" : "text-muted-foreground"}>
                              {task.due_date}
                            </span>
                            {isOverdue && <OverdueBadge />}
                          </div>
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
