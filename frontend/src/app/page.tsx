"use client";

import {
  FormEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  AlertCircle,
  ArrowRight,
  Calendar,
  Check,
  Copy,
  KeyRound,
  LayoutGrid,
  Plus,
  RefreshCw,
  Search,
  Table2,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { AppScreen, AppShell } from "@/components/app-shell";
import { DashboardView } from "@/components/dashboard-view";
import { KanbanBoard } from "@/components/kanban-board";
import { TableSkeleton } from "@/components/skeleton-rows";
import {
  initialsFromName,
  OverdueBadge,
  ROLE_LABELS,
  ROLE_OPTIONS,
  STATUS_LABELS,
  StatusBadge,
  TASK_COLUMNS,
} from "@/components/status-badge";
import { ThemeToggle } from "@/components/theme-toggle";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { TooltipProvider } from "@/components/ui/tooltip";
import {
  ApiError,
  clearStoredToken,
  ClientItem,
  createClient,
  createProject,
  createTask,
  createTeamMember,
  CurrentUser,
  deleteClient,
  deleteProject,
  deleteTask,
  DueFilter,
  fetchClients,
  fetchCurrentUser,
  fetchMcpKeyStatus,
  fetchProjects,
  fetchTasks,
  fetchTeamMembers,
  fetchTeams,
  generateMcpKey,
  getStoredToken,
  login,
  MCP_SERVER_URL,
  McpKeyStatus,
  ProjectItem,
  revokeMcpKey,
  TaskItem,
  TaskListResponse,
  TaskStatus,
  TeamItem,
  TeamMemberItem,
  UNAUTHORIZED_EVENT,
  updateTaskDueDate,
  updateTaskOwner,
  updateTaskStatus,
  updateTeamMember,
  UnauthorizedError,
  UserRole,
} from "@/lib/api";

type TaskView = "table" | "kanban";

type DeleteTarget = {
  kind: "task" | "project" | "client";
  id: number;
  label: string;
  context: string;
  counts?: { projects?: number; tasks: number };
};

function isTaskStatus(value: string): value is TaskStatus {
  return value === "todo" || value === "in_progress" || value === "qa" || value === "done";
}

function isUserRole(value: string): value is UserRole {
  return (
    value === "admin" ||
    value === "ai_engineer" ||
    value === "associate_ai_engineer" ||
    value === "ai_intern"
  );
}

function statusOptionsForTask(task: TaskItem): TaskStatus[] {
  return TASK_COLUMNS.map((c) => c.status).filter(
    (status) => status === task.status || task.allowed_statuses.includes(status)
  );
}

export default function HomePage() {
  const [authenticated, setAuthenticated] = useState(false);
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const [screen, setScreen] = useState<AppScreen>("dashboard");
  const [searchQuery, setSearchQuery] = useState("");

  const [clients, setClients] = useState<ClientItem[]>([]);
  const [clientsLoading, setClientsLoading] = useState(false);
  const [clientsError, setClientsError] = useState<string | null>(null);
  const [createClientOpen, setCreateClientOpen] = useState(false);
  const [newClientName, setNewClientName] = useState("");
  const [creatingClient, setCreatingClient] = useState(false);
  const [createClientError, setCreateClientError] = useState<string | null>(null);

  const [selectedClient, setSelectedClient] = useState("");
  const [selectedTeam, setSelectedTeam] = useState("");
  const [dueFilter, setDueFilter] = useState<DueFilter>("all");
  const [taskView, setTaskView] = useState<TaskView>("table");
  const [taskData, setTaskData] = useState<TaskListResponse | null>(null);
  const [tasksLoading, setTasksLoading] = useState(false);
  const [tasksError, setTasksError] = useState<string | null>(null);
  const [statusUpdateError, setStatusUpdateError] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [savingStatusTaskId, setSavingStatusTaskId] = useState<number | null>(null);
  const savingStatusTaskIdRef = useRef<number | null>(null);

  const [reviewData, setReviewData] = useState<TaskListResponse | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

  const [teams, setTeams] = useState<TeamItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [teamMembers, setTeamMembers] = useState<TeamMemberItem[]>([]);
  const [optionsLoading, setOptionsLoading] = useState(false);
  const [optionsError, setOptionsError] = useState<string | null>(null);

  const [createProjectOpen, setCreateProjectOpen] = useState(false);
  const [newProjectClient, setNewProjectClient] = useState("");
  const [newProjectName, setNewProjectName] = useState("");
  const [creatingProject, setCreatingProject] = useState(false);
  const [createProjectError, setCreateProjectError] = useState<string | null>(null);

  const [createTaskOpen, setCreateTaskOpen] = useState(false);
  const [newTaskProjectId, setNewTaskProjectId] = useState("");
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [newTaskDueDate, setNewTaskDueDate] = useState("");
  const [newTaskOwner, setNewTaskOwner] = useState("");
  const [newTaskStatus, setNewTaskStatus] = useState<TaskStatus>("todo");
  const [creatingTask, setCreatingTask] = useState(false);
  const [createTaskError, setCreateTaskError] = useState<string | null>(null);

  const [detailTaskId, setDetailTaskId] = useState<number | null>(null);
  const [updatingTaskId, setUpdatingTaskId] = useState<number | null>(null);
  const [dueDateDrafts, setDueDateDrafts] = useState<Record<number, string>>({});

  const [teamMembersLoading, setTeamMembersLoading] = useState(false);
  const [teamMembersError, setTeamMembersError] = useState<string | null>(null);
  const [createMemberOpen, setCreateMemberOpen] = useState(false);
  const [newMemberName, setNewMemberName] = useState("");
  const [newMemberEmail, setNewMemberEmail] = useState("");
  const [newMemberPassword, setNewMemberPassword] = useState("");
  const [newMemberRole, setNewMemberRole] = useState<UserRole>("ai_intern");
  const [newMemberTeamId, setNewMemberTeamId] = useState("");
  const [creatingMember, setCreatingMember] = useState(false);
  const [createMemberError, setCreateMemberError] = useState<string | null>(null);
  const [updatingMemberId, setUpdatingMemberId] = useState<number | null>(null);

  const [mcpKeyStatus, setMcpKeyStatus] = useState<McpKeyStatus | null>(null);
  const [mcpKeyLoading, setMcpKeyLoading] = useState(false);
  const [mcpKeyError, setMcpKeyError] = useState<string | null>(null);
  const [mcpKeySaving, setMcpKeySaving] = useState(false);
  const [newlyIssuedKey, setNewlyIssuedKey] = useState<string | null>(null);
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);

  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const handleUnauthorized = useCallback((message: string) => {
    clearStoredToken();
    setAuthenticated(false);
    setCurrentUser(null);
    setClients([]);
    setTeams([]);
    setTaskData(null);
    setReviewData(null);
    setProjects([]);
    setTeamMembers([]);
    setStatusNotice(null);
    setScreen("dashboard");
    setLoginError(message);
  }, []);

  const loadClients = useCallback(async () => {
    setClientsLoading(true);
    setClientsError(null);
    try {
      setClients(await fetchClients());
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setClientsError(err instanceof Error ? err.message : "Failed to load clients");
      }
    } finally {
      setClientsLoading(false);
    }
  }, [handleUnauthorized]);

  const loadTasks = useCallback(
    async (clientName: string, due: DueFilter, teamName?: string) => {
      setTasksLoading(true);
      setTasksError(null);
      setStatusUpdateError(null);
      try {
        setTaskData(
          await fetchTasks({
            client: clientName || undefined,
            team: teamName || undefined,
            due,
          })
        );
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          handleUnauthorized(err.message);
        } else {
          setTasksError(err instanceof Error ? err.message : "Failed to load tasks");
        }
      } finally {
        setTasksLoading(false);
      }
    },
    [handleUnauthorized]
  );

  const loadReviewQueue = useCallback(
    async (teamName?: string) => {
      setReviewLoading(true);
      setReviewError(null);
      try {
        setReviewData(
          await fetchTasks({
            pendingReview: true,
            team: teamName || undefined,
          })
        );
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          handleUnauthorized(err.message);
        } else {
          setReviewError(err instanceof Error ? err.message : "Failed to load review queue");
        }
      } finally {
        setReviewLoading(false);
      }
    },
    [handleUnauthorized]
  );

  const loadBoardOptions = useCallback(async () => {
    setOptionsLoading(true);
    setOptionsError(null);
    try {
      const [projectList, memberList, teamList] = await Promise.all([
        fetchProjects(),
        fetchTeamMembers(),
        fetchTeams(),
      ]);
      setProjects(projectList);
      setTeamMembers(memberList);
      setTeams(teamList);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setOptionsError(err instanceof Error ? err.message : "Failed to load form options");
      }
    } finally {
      setOptionsLoading(false);
    }
  }, [handleUnauthorized]);

  const loadTeamMembers = useCallback(async () => {
    setTeamMembersLoading(true);
    setTeamMembersError(null);
    try {
      const [memberList, teamList] = await Promise.all([
        fetchTeamMembers(),
        fetchTeams(),
      ]);
      setTeamMembers(memberList);
      setTeams(teamList);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setTeamMembersError(err instanceof Error ? err.message : "Failed to load team members");
      }
    } finally {
      setTeamMembersLoading(false);
    }
  }, [handleUnauthorized]);

  const loadMcpKeyStatus = useCallback(async () => {
    setMcpKeyLoading(true);
    setMcpKeyError(null);
    try {
      setMcpKeyStatus(await fetchMcpKeyStatus());
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setMcpKeyError(err instanceof Error ? err.message : "Failed to load MCP key status");
      }
    } finally {
      setMcpKeyLoading(false);
    }
  }, [handleUnauthorized]);

  useEffect(() => {
    const onUnauthorized = () => handleUnauthorized("Session expired. Please sign in again.");
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [handleUnauthorized]);

  useEffect(() => {
    let cancelled = false;
    async function restoreSession() {
      if (!getStoredToken()) {
        setCheckingSession(false);
        return;
      }
      try {
        const user = await fetchCurrentUser();
        if (cancelled) return;
        setCurrentUser(user);
        setAuthenticated(true);
        setSessionError(null);
        setScreen("dashboard");
      } catch (err) {
        if (err instanceof UnauthorizedError) {
          handleUnauthorized(err.message);
        } else {
          setSessionError(err instanceof Error ? err.message : "Failed to verify your account");
        }
      } finally {
        if (!cancelled) setCheckingSession(false);
      }
    }
    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, [handleUnauthorized]);

  useEffect(() => {
    if (!authenticated || !currentUser) return;
    if (screen === "dashboard") {
      const run = Promise.resolve().then(() => {
        void loadTasks("", "all", "");
        if (currentUser.role === "admin") {
          void loadClients();
          void loadBoardOptions();
        }
      });
      void run;
    } else if (screen === "clients" && currentUser.role === "admin") {
      const run = Promise.resolve().then(() => loadClients());
      void run;
    } else if (screen === "board" || screen === "my-tasks") {
      const client = screen === "my-tasks" ? "" : selectedClient;
      const team = screen === "board" ? selectedTeam : "";
      const run = Promise.resolve().then(() => {
        void loadTasks(client, dueFilter, team);
        if (screen === "board" && currentUser.role === "admin") {
          void loadClients();
          void loadBoardOptions();
        }
      });
      void run;
    } else if (screen === "review") {
      const team = currentUser.role === "admin" ? selectedTeam : "";
      const run = Promise.resolve().then(() => {
        void loadReviewQueue(team);
        if (currentUser.role === "admin") void loadBoardOptions();
      });
      void run;
    } else if (screen === "team" && currentUser.role === "admin") {
      const run = Promise.resolve().then(() => loadTeamMembers());
      void run;
    } else if (screen === "connect-mcp") {
      const run = Promise.resolve().then(() => loadMcpKeyStatus());
      void run;
    }
  }, [
    authenticated,
    currentUser,
    screen,
    selectedClient,
    selectedTeam,
    dueFilter,
    loadClients,
    loadTasks,
    loadBoardOptions,
    loadReviewQueue,
    loadTeamMembers,
    loadMcpKeyStatus,
  ]);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setLoginError(null);
    setSessionError(null);
    try {
      await login(email, password);
      const user = await fetchCurrentUser();
      setPassword("");
      setCurrentUser(user);
      setAuthenticated(true);
      setScreen("dashboard");
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    clearStoredToken();
    setAuthenticated(false);
    setCurrentUser(null);
    setClients([]);
    setTeams([]);
    setTaskData(null);
    setReviewData(null);
    setProjects([]);
    setTeamMembers([]);
    setSelectedClient("");
    setSelectedTeam("");
    setSearchQuery("");
    setDueFilter("all");
    setTaskView("table");
    setStatusNotice(null);
    setMcpKeyStatus(null);
    setNewlyIssuedKey(null);
    setCopiedLabel(null);
    setLoginError(null);
  }

  function openBoard(clientName = "") {
    setSelectedClient(clientName);
    setNewProjectClient(clientName);
    setNewTaskProjectId("");
    setSearchQuery("");
    setScreen(currentUser?.role === "admin" ? "board" : "my-tasks");
  }

  function handleNavigate(nextScreen: AppScreen) {
    setStatusNotice(null);
    setSearchQuery("");
    if (nextScreen === "board") {
      setSelectedClient("");
      setNewProjectClient("");
      setNewTaskProjectId("");
    }
    setScreen(nextScreen);
  }

  async function handleCreateClient(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingClient(true);
    setCreateClientError(null);
    try {
      const created = await createClient(newClientName);
      setNewClientName("");
      setCreateClientOpen(false);
      toast.success(`Client "${created.name}" created`);
      await loadClients();
    } catch (err) {
      setCreateClientError(err instanceof Error ? err.message : "Failed to create client");
    } finally {
      setCreatingClient(false);
    }
  }

  async function handleCreateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingProject(true);
    setCreateProjectError(null);
    try {
      const created = await createProject(selectedClient || newProjectClient, newProjectName);
      setNewProjectName("");
      setCreateProjectOpen(false);
      toast.success(`Project "${created.name}" created`);
      await Promise.all([loadBoardOptions(), loadTasks(selectedClient, dueFilter, selectedTeam)]);
    } catch (err) {
      setCreateProjectError(err instanceof Error ? err.message : "Failed to create project");
    } finally {
      setCreatingProject(false);
    }
  }

  async function handleCreateTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingTask(true);
    setCreateTaskError(null);
    try {
      const created = await createTask({
        project_id: Number(newTaskProjectId),
        title: newTaskTitle,
        due_date: newTaskDueDate,
        owner: newTaskOwner || null,
        status: newTaskStatus,
      });
      setNewTaskTitle("");
      setNewTaskDueDate("");
      setNewTaskOwner("");
      setNewTaskStatus("todo");
      setCreateTaskOpen(false);
      toast.success(`Task "${created.title}" created`);
      await loadTasks(selectedClient, dueFilter, selectedTeam);
    } catch (err) {
      setCreateTaskError(err instanceof Error ? err.message : "Failed to create task");
    } finally {
      setCreatingTask(false);
    }
  }

  async function handleTaskStatusChange(taskId: number, status: TaskStatus) {
    if (savingStatusTaskIdRef.current !== null || updatingTaskId !== null) return;
    const task =
      taskData?.items.find((item) => item.id === taskId) ??
      reviewData?.items.find((item) => item.id === taskId);
    if (!task || task.status === status || !task.allowed_statuses.includes(status)) return;

    savingStatusTaskIdRef.current = taskId;
    setSavingStatusTaskId(taskId);
    setStatusUpdateError(null);
    setStatusNotice(null);
    try {
      const result = await updateTaskStatus(taskId, status);
      if (result.redirected_to_qa && result.message) {
        setStatusNotice(result.message);
        toast(result.message);
      } else {
        toast.success(`Status updated to ${STATUS_LABELS[result.new_status]}`);
      }
      if (screen === "review") {
        await loadReviewQueue(currentUser?.role === "admin" ? selectedTeam : "");
      } else {
        await loadTasks(
          screen === "my-tasks" ? "" : selectedClient,
          dueFilter,
          screen === "board" ? selectedTeam : ""
        );
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to update task status";
      setStatusUpdateError(msg);
      toast.error(msg);
    } finally {
      savingStatusTaskIdRef.current = null;
      setSavingStatusTaskId(null);
    }
  }

  async function handleTaskDueDateChange(event: FormEvent<HTMLFormElement>, taskId: number) {
    event.preventDefault();
    const nextDate = dueDateDrafts[taskId];
    if (!nextDate) return;
    setUpdatingTaskId(taskId);
    setTasksError(null);
    try {
      await updateTaskDueDate(taskId, nextDate);
      setDueDateDrafts((current) => {
        const next = { ...current };
        delete next[taskId];
        return next;
      });
      toast.success("Due date updated");
      await loadTasks(selectedClient, dueFilter, selectedTeam);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to update task due date";
      toast.error(msg);
      setTasksError(msg);
    } finally {
      setUpdatingTaskId(null);
    }
  }

  async function handleTaskOwnerChange(taskId: number, value: string) {
    if (value === "__keep_current__") return;
    setUpdatingTaskId(taskId);
    setTasksError(null);
    try {
      await updateTaskOwner(taskId, value ? Number(value) : null);
      toast.success("Task owner updated");
      await loadTasks(selectedClient, dueFilter, selectedTeam);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to update task owner";
      toast.error(msg);
      setTasksError(msg);
    } finally {
      setUpdatingTaskId(null);
    }
  }

  async function handleCreateTeamMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingMember(true);
    setCreateMemberError(null);
    try {
      const created = await createTeamMember({
        name: newMemberName,
        email: newMemberEmail,
        password: newMemberPassword,
        role: newMemberRole,
        team_id: newMemberRole === "admin" ? null : Number(newMemberTeamId),
      });
      setNewMemberName("");
      setNewMemberEmail("");
      setNewMemberPassword("");
      setNewMemberRole("ai_intern");
      setNewMemberTeamId("");
      setCreateMemberOpen(false);
      toast.success(`Added ${created.name}`);
      await loadTeamMembers();
    } catch (err) {
      setCreateMemberError(err instanceof Error ? err.message : "Failed to add team member");
    } finally {
      setCreatingMember(false);
    }
  }

  async function handleTeamMemberActiveChange(member: TeamMemberItem) {
    setUpdatingMemberId(member.id);
    setTeamMembersError(null);
    try {
      const updated = await updateTeamMember(member.id, { is_active: !member.is_active });
      setTeamMembers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      );
      toast.success(
        `${updated.name} ${updated.is_active ? "reactivated" : "deactivated"}`
      );
    } catch (err) {
      setTeamMembersError(err instanceof Error ? err.message : "Failed to update team member");
    } finally {
      setUpdatingMemberId(null);
    }
  }

  async function handleTeamMemberRoleChange(member: TeamMemberItem, role: UserRole) {
    setUpdatingMemberId(member.id);
    setTeamMembersError(null);
    try {
      const fallbackTeamId = member.team_id ?? (teams.length > 0 ? teams[0].id : null);
      const updated = await updateTeamMember(member.id, {
        role,
        team_id: role === "admin" ? null : fallbackTeamId,
      });
      setTeamMembers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      );
      toast.success(`Updated role for ${updated.name}`);
    } catch (err) {
      setTeamMembersError(err instanceof Error ? err.message : "Failed to update role");
    } finally {
      setUpdatingMemberId(null);
    }
  }

  async function handleTeamMemberTeamChange(member: TeamMemberItem, teamId: number) {
    setUpdatingMemberId(member.id);
    setTeamMembersError(null);
    try {
      const updated = await updateTeamMember(member.id, { team_id: teamId });
      setTeamMembers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      );
      toast.success(`Moved ${updated.name} to ${updated.team ?? "team"}`);
    } catch (err) {
      setTeamMembersError(err instanceof Error ? err.message : "Failed to update team");
    } finally {
      setUpdatingMemberId(null);
    }
  }

  function getDeleteCounts(error: unknown, kind: DeleteTarget["kind"]) {
    if (
      !(error instanceof ApiError) ||
      error.status !== 409 ||
      typeof error.detail !== "object" ||
      error.detail === null ||
      !("tasks" in error.detail) ||
      typeof error.detail.tasks !== "number"
    ) {
      return null;
    }
    if (
      kind === "client" &&
      "projects" in error.detail &&
      typeof error.detail.projects === "number"
    ) {
      return { projects: error.detail.projects, tasks: error.detail.tasks };
    }
    return { tasks: error.detail.tasks };
  }

  async function handleDeleteConfirm() {
    if (!deleteTarget) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      if (deleteTarget.kind === "task") {
        await deleteTask(deleteTarget.id);
      } else if (deleteTarget.kind === "project") {
        await deleteProject(deleteTarget.id, Boolean(deleteTarget.counts));
      } else {
        await deleteClient(deleteTarget.id, Boolean(deleteTarget.counts));
      }

      const deletedKind = deleteTarget.kind;
      const deletedLabel = deleteTarget.label;
      setDeleteTarget(null);
      setDetailTaskId(null);
      toast.success(`Deleted ${deletedLabel}`);
      if (deletedKind === "task") {
        await loadTasks(
          screen === "my-tasks" ? "" : selectedClient,
          dueFilter,
          screen === "board" ? selectedTeam : ""
        );
      } else if (deletedKind === "project") {
        await Promise.all([loadBoardOptions(), loadTasks(selectedClient, dueFilter, selectedTeam)]);
      } else {
        await loadClients();
        setSelectedClient("");
      }
    } catch (err) {
      const counts = getDeleteCounts(err, deleteTarget.kind);
      if (counts) {
        setDeleteTarget({ ...deleteTarget, counts });
      } else {
        setDeleteError(err instanceof Error ? err.message : "Failed to delete");
      }
    } finally {
      setDeleting(false);
    }
  }

  async function handleGenerateMcpKey() {
    setMcpKeySaving(true);
    setMcpKeyError(null);
    setCopiedLabel(null);
    try {
      const issued = await generateMcpKey();
      setNewlyIssuedKey(issued.key);
      setMcpKeyStatus({
        has_key: true,
        key_prefix: issued.key_prefix,
        created_at: issued.created_at,
        last_used_at: issued.last_used_at,
      });
      toast.success("Personal MCP key generated");
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setMcpKeyError(err instanceof Error ? err.message : "Failed to generate MCP key");
      }
    } finally {
      setMcpKeySaving(false);
    }
  }

  async function handleRevokeMcpKey() {
    setMcpKeySaving(true);
    setMcpKeyError(null);
    setCopiedLabel(null);
    try {
      await revokeMcpKey();
      setNewlyIssuedKey(null);
      setMcpKeyStatus({
        has_key: false,
        key_prefix: null,
        created_at: null,
        last_used_at: null,
      });
      toast.success("Personal MCP key revoked");
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setMcpKeyError(err instanceof Error ? err.message : "Failed to revoke MCP key");
      }
    } finally {
      setMcpKeySaving(false);
    }
  }

  async function handleCopy(text: string, label: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedLabel(label);
      toast.success("Copied to clipboard");
    } catch {
      setMcpKeyError("Could not copy automatically. Select and copy the value manually.");
    }
  }

  const taskProjectOptions = projects.filter(
    (project) => !selectedClient || project.client === selectedClient
  );

  const filteredClients = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return clients;
    return clients.filter((c) => c.name.toLowerCase().includes(q));
  }, [clients, searchQuery]);

  const filteredMembers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return teamMembers;
    return teamMembers.filter(
      (m) =>
        m.name.toLowerCase().includes(q) ||
        m.email.toLowerCase().includes(q) ||
        (m.team ?? "").toLowerCase().includes(q) ||
        ROLE_LABELS[m.role].toLowerCase().includes(q)
    );
  }, [teamMembers, searchQuery]);

  const visibleTasks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return (taskData?.items ?? []).filter((task) => {
      if (dueFilter !== "all" && task.status === "done") return false;
      if (!q) return true;
      return (
        task.title.toLowerCase().includes(q) ||
        task.client.toLowerCase().includes(q) ||
        task.project.toLowerCase().includes(q) ||
        (task.owner ?? "").toLowerCase().includes(q)
      );
    });
  }, [taskData, dueFilter, searchQuery]);

  const detailTask = useMemo(
    () => taskData?.items.find((t) => t.id === detailTaskId) ?? null,
    [taskData, detailTaskId]
  );

  const canReview =
    currentUser?.role === "admin" ||
    currentUser?.role === "ai_engineer" ||
    currentUser?.role === "associate_ai_engineer";

  const isAdmin = currentUser?.role === "admin";

  if (checkingSession) {
    return (
      <TooltipProvider>
        <main className="flex min-h-screen items-center justify-center bg-background p-4">
          <Card className="w-full max-w-sm">
            <CardHeader>
              <CardTitle>Project Tracker</CardTitle>
              <CardDescription>Checking your session...</CardDescription>
            </CardHeader>
            <CardContent>
              <TableSkeleton rows={2} />
            </CardContent>
          </Card>
        </main>
      </TooltipProvider>
    );
  }

  if (!authenticated || !currentUser) {
    return (
      <TooltipProvider>
        <main className="relative flex min-h-screen flex-col items-center justify-center bg-background p-4">
          <div className="fixed top-4 right-4">
            <ThemeToggle />
          </div>
          <Card className="w-full max-w-sm p-6">
            <div className="flex items-center gap-2.5">
              <div className="flex size-8 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
                PT
              </div>
              <div>
                <h1 className="text-lg font-semibold leading-tight tracking-tight">
                  Project Tracker
                </h1>
                <p className="text-xs text-muted-foreground">
                  Sign in to your workspace
                </p>
              </div>
            </div>

            {loginError && (
              <div className="flex items-start gap-2 rounded-lg border border-foreground bg-secondary p-3 text-xs text-foreground" role="alert">
                <AlertCircle className="mt-0.5 size-3.5 shrink-0" />
                <span>{loginError}</span>
              </div>
            )}

            {sessionError && (
              <div className="flex items-center justify-between gap-2 rounded-lg border border-foreground bg-secondary p-3 text-xs" role="alert">
                <span>{sessionError}</span>
                <Button variant="outline" size="sm" onClick={() => window.location.reload()}>
                  Retry
                </Button>
              </div>
            )}

            <form className="flex flex-col gap-4" onSubmit={(e) => void handleLogin(e)}>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@e2m.example"
                  disabled={submitting}
                />
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={submitting}
                />
              </div>

              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? "Signing in..." : "Sign in"}
              </Button>
            </form>
          </Card>
        </main>
      </TooltipProvider>
    );
  }

  function renderTaskSection(canManage: boolean) {
    const statusControlsDisabled = savingStatusTaskId !== null || updatingTaskId !== null;
    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card p-3">
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <div className="relative w-full sm:w-64">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter tasks..."
                className="pl-8"
                aria-label="Filter tasks"
              />
            </div>

            {canManage && (
              <>
                <div className="w-40">
                  <NativeSelect
                    aria-label="Filter by client"
                    value={selectedClient}
                    onChange={(e) => {
                      setSelectedClient(e.target.value);
                      setNewProjectClient(e.target.value);
                      setNewTaskProjectId("");
                    }}
                  >
                    <option value="">All clients</option>
                    {clients.map((c) => (
                      <option key={c.id} value={c.name}>
                        {c.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>

                <div className="w-36">
                  <NativeSelect
                    aria-label="Filter by team"
                    value={selectedTeam}
                    onChange={(e) => setSelectedTeam(e.target.value)}
                  >
                    <option value="">All teams</option>
                    {teams.map((t) => (
                      <option key={t.id} value={t.name}>
                        {t.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Tabs
              value={dueFilter}
              onValueChange={(v) => setDueFilter(v as DueFilter)}
            >
              <TabsList>
                <TabsTrigger value="all">All</TabsTrigger>
                <TabsTrigger value="overdue">Overdue</TabsTrigger>
                <TabsTrigger value="this_week">This week</TabsTrigger>
              </TabsList>
            </Tabs>

            <Tabs value={taskView} onValueChange={(v) => setTaskView(v as TaskView)}>
              <TabsList>
                <TabsTrigger value="table" aria-label="Table view">
                  <Table2 className="size-3.5" />
                  Table
                </TabsTrigger>
                <TabsTrigger value="kanban" aria-label="Kanban view">
                  <LayoutGrid className="size-3.5" />
                  Kanban
                </TabsTrigger>
              </TabsList>
            </Tabs>
          </div>
        </div>

        {statusNotice && (
          <div
            className="rounded-lg border border-foreground/30 bg-secondary px-4 py-2.5 text-sm text-foreground"
            role="status"
          >
            {statusNotice}
          </div>
        )}

        {statusUpdateError && (
          <div
            className="flex items-center gap-2 rounded-lg border border-foreground bg-secondary px-4 py-2.5 text-sm"
            role="alert"
          >
            <AlertCircle className="size-4 shrink-0" />
            <span>{statusUpdateError}</span>
          </div>
        )}

        {tasksLoading && <TableSkeleton rows={6} />}

        {!tasksLoading && tasksError && (
          <div
            className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-foreground bg-card p-4 text-sm"
            role="alert"
          >
            <span className="flex items-center gap-2">
              <AlertCircle className="size-4 shrink-0" />
              {tasksError}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                void loadTasks(
                  canManage ? selectedClient : "",
                  dueFilter,
                  canManage ? selectedTeam : ""
                )
              }
            >
              Retry
            </Button>
          </div>
        )}

        {!tasksLoading && !tasksError && taskData && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground tabular-nums">
              <span>
                Showing <strong className="text-foreground">{visibleTasks.length}</strong> of{" "}
                <strong className="text-foreground">{taskData.total}</strong> tasks
              </span>
              <span>Today (IST): {taskData.today}</span>
            </div>

            {taskData.truncated && (
              <div className="rounded-lg border border-dashed border-foreground/40 bg-muted/50 px-4 py-2.5 text-xs text-muted-foreground">
                Showing the first {taskData.items.length} of {taskData.total} matching tasks
                (limit 200). Narrow filters to see all rows.
              </div>
            )}

            {taskView === "kanban" ? (
              <KanbanBoard
                tasks={visibleTasks}
                today={taskData.today}
                dueFilter={dueFilter}
                canManage={canManage}
                disabled={statusControlsDisabled}
                savingTaskId={savingStatusTaskId}
                onStatusChange={(id, status) => void handleTaskStatusChange(id, status)}
                onOpenTask={(task) => setDetailTaskId(task.id)}
              />
            ) : visibleTasks.length === 0 ? (
              <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-border bg-card px-6 py-10">
                <p className="text-sm font-medium">No tasks match these filters.</p>
                <p className="text-xs text-muted-foreground">
                  Try clearing the search query or choosing a different due filter.
                </p>
              </div>
            ) : (
              <Table>
                <TableCaption>
                  {canManage ? "Tasks on the board" : "Your visible tasks"}
                </TableCaption>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-[28%]">Task</TableHead>
                    <TableHead>Client</TableHead>
                    <TableHead>Project</TableHead>
                    {canManage && <TableHead>Team</TableHead>}
                    <TableHead>Owner</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Due</TableHead>
                    {canManage && <TableHead className="text-right">Actions</TableHead>}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {visibleTasks.map((task) => {
                    const isOverdue = task.due_date < taskData.today && task.status !== "done";
                    const canMove = task.allowed_statuses.some((s) => s !== task.status);
                    const options = statusOptionsForTask(task);
                    return (
                      <TableRow key={task.id}>
                        <TableCell className="font-medium">
                          <button
                            type="button"
                            className="text-left underline-offset-4 hover:underline"
                            onClick={() => setDetailTaskId(task.id)}
                          >
                            {task.title}
                          </button>
                        </TableCell>
                        <TableCell className="text-muted-foreground">{task.client}</TableCell>
                        <TableCell className="text-muted-foreground">{task.project}</TableCell>
                        {canManage && (
                          <TableCell className="text-muted-foreground">
                            {task.team ?? "—"}
                          </TableCell>
                        )}
                        <TableCell>
                          {canManage ? (
                            <div className="w-40">
                              <NativeSelect
                                className="h-8 text-xs"
                                aria-label={`Change owner for ${task.title}`}
                                value="__keep_current__"
                                disabled={
                                  updatingTaskId === task.id ||
                                  savingStatusTaskId !== null ||
                                  optionsLoading
                                }
                                onChange={(e) =>
                                  void handleTaskOwnerChange(task.id, e.target.value)
                                }
                              >
                                <option value="__keep_current__">
                                  {task.owner ?? "Unassigned"}
                                </option>
                                {task.owner && <option value="">Unassign owner</option>}
                                {teamMembers
                                  .filter((m) => m.is_active)
                                  .map((m) => (
                                    <option key={m.id} value={m.id}>
                                      {m.name}
                                    </option>
                                  ))}
                              </NativeSelect>
                            </div>
                          ) : (
                            <div className="flex items-center gap-2">
                              <Avatar className="size-6">
                                <AvatarFallback className="text-[10px]">
                                  {initialsFromName(task.owner)}
                                </AvatarFallback>
                              </Avatar>
                              <span className="text-xs text-muted-foreground">
                                {task.owner ?? "Unassigned"}
                              </span>
                            </div>
                          )}
                        </TableCell>
                        <TableCell>
                          {canMove ? (
                            <div className="w-32">
                              <NativeSelect
                                className="h-8 text-xs"
                                aria-label={`Change status for ${task.title}`}
                                value={task.status}
                                disabled={statusControlsDisabled}
                                onChange={(e) => {
                                  if (isTaskStatus(e.target.value)) {
                                    void handleTaskStatusChange(task.id, e.target.value);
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
                        </TableCell>
                        <TableCell className="whitespace-nowrap tabular-nums">
                          <div className="flex items-center gap-2">
                            <span
                              className={
                                isOverdue ? "font-semibold" : "text-muted-foreground"
                              }
                            >
                              {task.due_date}
                            </span>
                            {isOverdue && <OverdueBadge />}
                          </div>
                        </TableCell>
                        {canManage && (
                          <TableCell className="text-right">
                            <div className="inline-flex items-center gap-1">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => setDetailTaskId(task.id)}
                              >
                                Edit
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                aria-label={`Delete ${task.title}`}
                                disabled={
                                  updatingTaskId === task.id ||
                                  savingStatusTaskId === task.id
                                }
                                onClick={() =>
                                  setDeleteTarget({
                                    kind: "task",
                                    id: task.id,
                                    label: task.title,
                                    context: `${task.client} / ${task.project}; ${STATUS_LABELS[task.status]}, due ${task.due_date}`,
                                  })
                                }
                              >
                                <Trash2 className="size-4" />
                              </Button>
                            </div>
                          </TableCell>
                        )}
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </>
        )}
      </div>
    );
  }

  const pageHeading: Record<AppScreen, { title: string; description: string }> = {
    dashboard: {
      title: "Dashboard",
      description: "Live overview of projects, tasks, and review status.",
    },
    clients: {
      title: "Clients",
      description: "Manage client organizations and open their project boards.",
    },
    board: {
      title: selectedClient || "Projects & Board",
      description: "Filter tasks, drag cards across columns, and manage projects.",
    },
    "my-tasks": {
      title: "My tasks",
      description:
        currentUser.role === "ai_intern"
          ? "Your assigned tasks and due dates."
          : "Your tasks and your team's junior tasks.",
    },
    review: {
      title: "Review queue",
      description: "Approve QA tasks or send them back to In progress.",
    },
    team: {
      title: "Team & Admin",
      description: "Manage team members, roles, team assignments, and access.",
    },
    "connect-mcp": {
      title: "Connect MCP",
      description: "Generate a personal MCP key and connect Claude Desktop.",
    },
  };

  return (
    <AppShell
      user={currentUser}
      screen={screen}
      breadcrumbSub={screen === "board" && selectedClient ? selectedClient : undefined}
      onNavigate={handleNavigate}
      onLogout={handleLogout}
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              {pageHeading[screen].title}
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              {pageHeading[screen].description}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isAdmin && screen === "clients" && (
              <>
                <Button variant="outline" onClick={() => openBoard("")}>
                  All clients board
                  <ArrowRight className="size-4" />
                </Button>
                <Button onClick={() => setCreateClientOpen(true)}>
                  <Plus className="size-4" />
                  New client
                </Button>
              </>
            )}

            {isAdmin && screen === "board" && (
              <>
                <Button
                  variant="outline"
                  onClick={() => {
                    setCreateProjectError(null);
                    setCreateProjectOpen(true);
                  }}
                >
                  <Plus className="size-4" />
                  New project
                </Button>
                <Button
                  onClick={() => {
                    setCreateTaskError(null);
                    setCreateTaskOpen(true);
                  }}
                  disabled={taskProjectOptions.length === 0}
                >
                  <Plus className="size-4" />
                  New task
                </Button>
              </>
            )}

            {isAdmin && screen === "team" && (
              <Button
                onClick={() => {
                  setCreateMemberError(null);
                  setCreateMemberOpen(true);
                }}
              >
                <Plus className="size-4" />
                Add member
              </Button>
            )}
          </div>
        </div>

        {/* DASHBOARD */}
        {screen === "dashboard" && (
          <DashboardView
            role={currentUser.role}
            taskData={taskData}
            clients={clients}
            projects={projects}
            loading={tasksLoading}
            error={tasksError}
            onRetry={() => void loadTasks("", "all", "")}
            onOpenBoard={(clientName) => openBoard(clientName ?? "")}
            onOpenReview={() => handleNavigate("review")}
          />
        )}

        {/* CLIENTS */}
        {isAdmin && screen === "clients" && (
          <div className="space-y-4">
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search clients..."
                className="pl-8"
                aria-label="Search clients"
              />
            </div>

            {clientsLoading && <TableSkeleton rows={5} />}

            {!clientsLoading && clientsError && (
              <div
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-foreground bg-card p-4 text-sm"
                role="alert"
              >
                <span className="flex items-center gap-2">
                  <AlertCircle className="size-4" />
                  {clientsError}
                </span>
                <Button variant="outline" size="sm" onClick={() => void loadClients()}>
                  Retry
                </Button>
              </div>
            )}

            {!clientsLoading && !clientsError && filteredClients.length === 0 && (
              <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-border bg-card px-6 py-10">
                <p className="text-sm font-medium">No clients found.</p>
                <p className="text-xs text-muted-foreground">
                  Create a client to start organizing projects and tasks.
                </p>
              </div>
            )}

            {!clientsLoading && !clientsError && filteredClients.length > 0 && (
              <Table>
                <TableCaption>Clients</TableCaption>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-[60%]">Client</TableHead>
                    <TableHead>Created</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredClients.map((client) => (
                    <TableRow key={client.id}>
                      <TableCell className="font-medium">
                        <button
                          type="button"
                          className="underline-offset-4 hover:underline"
                          onClick={() => openBoard(client.name)}
                        >
                          {client.name}
                        </button>
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground tabular-nums">
                        {new Date(client.created_at).toISOString().slice(0, 10)}
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => openBoard(client.name)}
                          >
                            Open board
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon-sm"
                            aria-label={`Delete ${client.name}`}
                            onClick={() =>
                              setDeleteTarget({
                                kind: "client",
                                id: client.id,
                                label: client.name,
                                context:
                                  "This removes every project and task belonging to this client.",
                              })
                            }
                          >
                            <Trash2 className="size-4" />
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        )}

        {/* PROJECTS & BOARD */}
        {isAdmin && screen === "board" && (
          <div className="space-y-6">
            {renderTaskSection(true)}

            <Card className="gap-4 p-5">
              <CardHeader className="flex flex-row items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-sm font-semibold">Projects</CardTitle>
                  <CardDescription className="text-xs">
                    {selectedClient
                      ? `Projects under ${selectedClient}.`
                      : "All projects across clients."}
                  </CardDescription>
                </div>
                <Badge variant="secondary" className="tabular-nums">
                  {taskProjectOptions.length}
                </Badge>
              </CardHeader>
              <CardContent>
                {optionsError && (
                  <div className="mb-3 flex items-center justify-between gap-2 rounded-lg border border-foreground bg-secondary p-3 text-xs">
                    <span>{optionsError}</span>
                    <Button variant="outline" size="sm" onClick={() => void loadBoardOptions()}>
                      Retry
                    </Button>
                  </div>
                )}
                {optionsLoading ? (
                  <TableSkeleton rows={3} />
                ) : taskProjectOptions.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No projects yet for this filter.
                  </p>
                ) : (
                  <div className="divide-y divide-border rounded-lg border border-border">
                    {taskProjectOptions.map((project) => (
                      <div
                        key={project.id}
                        className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm"
                      >
                        <div className="min-w-0">
                          <span className="font-medium">{project.name}</span>
                          {!selectedClient && (
                            <span className="ml-2 text-xs text-muted-foreground">
                              {project.client}
                            </span>
                          )}
                        </div>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            setDeleteTarget({
                              kind: "project",
                              id: project.id,
                              label: project.name,
                              context: `Client: ${project.client}. The project and all its tasks will be removed.`,
                            })
                          }
                        >
                          <Trash2 className="size-3.5" />
                          Delete
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}

        {/* MY TASKS */}
        {!isAdmin && screen === "my-tasks" && renderTaskSection(false)}

        {/* REVIEW QUEUE */}
        {canReview && screen === "review" && (
          <div className="space-y-4">
            {isAdmin && (
              <div className="flex items-center gap-2">
                <Label htmlFor="review-team-select" className="text-xs text-muted-foreground">
                  Team
                </Label>
                <div className="w-44">
                  <NativeSelect
                    id="review-team-select"
                    value={selectedTeam}
                    onChange={(e) => setSelectedTeam(e.target.value)}
                  >
                    <option value="">All teams</option>
                    {teams.map((t) => (
                      <option key={t.id} value={t.name}>
                        {t.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
              </div>
            )}

            {statusUpdateError && (
              <div
                className="flex items-center gap-2 rounded-lg border border-foreground bg-secondary px-4 py-2.5 text-sm"
                role="alert"
              >
                <AlertCircle className="size-4 shrink-0" />
                <span>{statusUpdateError}</span>
              </div>
            )}

            {reviewLoading && <TableSkeleton rows={4} />}

            {!reviewLoading && reviewError && (
              <div
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-foreground bg-card p-4 text-sm"
                role="alert"
              >
                <span>{reviewError}</span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void loadReviewQueue(isAdmin ? selectedTeam : "")}
                >
                  Retry
                </Button>
              </div>
            )}

            {!reviewLoading && !reviewError && reviewData && (
              <>
                <div className="flex items-center justify-between text-xs text-muted-foreground tabular-nums">
                  <span>
                    <strong className="text-foreground">{reviewData.total}</strong>{" "}
                    {reviewData.total === 1 ? "task" : "tasks"} waiting for your review
                  </span>
                  <span>Today (IST): {reviewData.today}</span>
                </div>

                {reviewData.items.length === 0 ? (
                  <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-border bg-card px-6 py-10">
                    <p className="text-sm font-medium">No tasks waiting for your review.</p>
                    <p className="text-xs text-muted-foreground">
                      Tasks moved to QA appear here for approval or feedback.
                    </p>
                  </div>
                ) : (
                  <Table>
                    <TableCaption>Tasks waiting for QA review</TableCaption>
                    <TableHeader>
                      <TableRow>
                        <TableHead className="w-[28%]">Task</TableHead>
                        <TableHead>Client</TableHead>
                        <TableHead>Project</TableHead>
                        {isAdmin && <TableHead>Team</TableHead>}
                        <TableHead>Owner</TableHead>
                        <TableHead>Due</TableHead>
                        <TableHead className="text-right">Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {reviewData.items.map((task) => {
                        const isOverdue = task.due_date < reviewData.today;
                        const canApprove = task.allowed_statuses.includes("done");
                        const canSendBack = task.allowed_statuses.includes("in_progress");
                        return (
                          <TableRow key={task.id}>
                            <TableCell className="font-medium">{task.title}</TableCell>
                            <TableCell className="text-muted-foreground">{task.client}</TableCell>
                            <TableCell className="text-muted-foreground">{task.project}</TableCell>
                            {isAdmin && (
                              <TableCell className="text-muted-foreground">
                                {task.team ?? "—"}
                              </TableCell>
                            )}
                            <TableCell>{task.owner ?? "Unassigned"}</TableCell>
                            <TableCell className="whitespace-nowrap tabular-nums">
                              <div className="flex items-center gap-2">
                                <span
                                  className={
                                    isOverdue ? "font-semibold" : "text-muted-foreground"
                                  }
                                >
                                  {task.due_date}
                                </span>
                                {isOverdue && <OverdueBadge />}
                              </div>
                            </TableCell>
                            <TableCell className="text-right">
                              <div className="inline-flex items-center gap-2">
                                {canApprove && (
                                  <Button
                                    size="sm"
                                    disabled={savingStatusTaskId !== null}
                                    onClick={() =>
                                      void handleTaskStatusChange(task.id, "done")
                                    }
                                  >
                                    {savingStatusTaskId === task.id
                                      ? "Saving..."
                                      : "Approve"}
                                  </Button>
                                )}
                                {canSendBack && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    disabled={savingStatusTaskId !== null}
                                    onClick={() =>
                                      void handleTaskStatusChange(task.id, "in_progress")
                                    }
                                  >
                                    Send back
                                  </Button>
                                )}
                              </div>
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                )}
              </>
            )}
          </div>
        )}

        {/* TEAM & ADMIN */}
        {isAdmin && screen === "team" && (
          <div className="space-y-4">
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search members..."
                className="pl-8"
                aria-label="Search team members"
              />
            </div>

            {teamMembersLoading && <TableSkeleton rows={6} />}

            {!teamMembersLoading && teamMembersError && (
              <div
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-foreground bg-card p-4 text-sm"
                role="alert"
              >
                <span>{teamMembersError}</span>
                <Button variant="outline" size="sm" onClick={() => void loadTeamMembers()}>
                  Retry
                </Button>
              </div>
            )}

            {!teamMembersLoading && !teamMembersError && filteredMembers.length === 0 && (
              <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-border bg-card px-6 py-10">
                <p className="text-sm font-medium">No team members found.</p>
                <p className="text-xs text-muted-foreground">
                  Try another search or add a new member.
                </p>
              </div>
            )}

            {!teamMembersLoading && !teamMembersError && filteredMembers.length > 0 && (
              <Table>
                <TableCaption>Team members and account status</TableCaption>
                <TableHeader>
                  <TableRow>
                    <TableHead>Member</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead>Team</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredMembers.map((member) => (
                    <TableRow key={member.id}>
                      <TableCell>
                        <div className="flex items-center gap-2.5">
                          <Avatar className="size-8">
                            <AvatarFallback>{initialsFromName(member.name)}</AvatarFallback>
                          </Avatar>
                          <div className="min-w-0">
                            <p className="truncate font-medium">{member.name}</p>
                            <p className="truncate text-xs text-muted-foreground">
                              {member.email}
                            </p>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        {member.role === "admin" ? (
                          <Badge variant="default">{ROLE_LABELS.admin}</Badge>
                        ) : (
                          <div className="w-48">
                            <NativeSelect
                              className="h-8 text-xs"
                              aria-label={`Change role for ${member.name}`}
                              value={member.role}
                              disabled={updatingMemberId === member.id}
                              onChange={(e) => {
                                if (isUserRole(e.target.value)) {
                                  void handleTeamMemberRoleChange(member, e.target.value);
                                }
                              }}
                            >
                              {ROLE_OPTIONS.map((role) => (
                                <option key={role} value={role}>
                                  {ROLE_LABELS[role]}
                                </option>
                              ))}
                            </NativeSelect>
                          </div>
                        )}
                      </TableCell>
                      <TableCell>
                        {member.role === "admin" ? (
                          <span className="text-xs text-muted-foreground">No team</span>
                        ) : (
                          <div className="w-36">
                            <NativeSelect
                              className="h-8 text-xs"
                              aria-label={`Change team for ${member.name}`}
                              value={member.team_id ?? ""}
                              disabled={updatingMemberId === member.id}
                              onChange={(e) => {
                                const nextTeamId = Number(e.target.value);
                                if (Number.isInteger(nextTeamId) && nextTeamId > 0) {
                                  void handleTeamMemberTeamChange(member, nextTeamId);
                                }
                              }}
                            >
                              {teams.map((team) => (
                                <option key={team.id} value={team.id}>
                                  {team.name}
                                </option>
                              ))}
                            </NativeSelect>
                          </div>
                        )}
                      </TableCell>
                      <TableCell>
                        <Badge variant={member.is_active ? "secondary" : "outline"}>
                          {member.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {member.role === "admin" ? (
                          <span className="text-xs text-muted-foreground">Admin account</span>
                        ) : (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={updatingMemberId === member.id}
                            onClick={() => void handleTeamMemberActiveChange(member)}
                          >
                            {updatingMemberId === member.id
                              ? "Saving..."
                              : member.is_active
                                ? "Deactivate"
                                : "Reactivate"}
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </div>
        )}

        {/* CONNECT MCP */}
        {screen === "connect-mcp" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <KeyRound className="size-4 text-muted-foreground" />
                  <CardTitle>Personal MCP key</CardTitle>
                </div>
                <CardDescription>
                  Uses your role and team permissions ({ROLE_LABELS[currentUser.role]}
                  {currentUser.team ? ` · ${currentUser.team}` : ""}). Shown once when generated.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-1.5">
                  <Label>Remote server URL</Label>
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-border bg-muted px-3 py-2">
                    <code className="truncate font-mono text-xs">{MCP_SERVER_URL}</code>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => void handleCopy(MCP_SERVER_URL, "url")}
                    >
                      {copiedLabel === "url" ? (
                        <Check className="size-3.5" />
                      ) : (
                        <Copy className="size-3.5" />
                      )}
                      {copiedLabel === "url" ? "Copied" : "Copy"}
                    </Button>
                  </div>
                </div>

                {mcpKeyLoading && <TableSkeleton rows={2} />}

                {mcpKeyError && (
                  <div className="flex items-center justify-between gap-2 rounded-lg border border-foreground bg-secondary p-3 text-xs">
                    <span>{mcpKeyError}</span>
                    <Button variant="outline" size="sm" onClick={() => void loadMcpKeyStatus()}>
                      Retry
                    </Button>
                  </div>
                )}

                {newlyIssuedKey && (
                  <div className="space-y-2 rounded-lg border border-foreground bg-secondary p-3">
                    <p className="text-xs font-semibold">
                      Copy this key now. It will not be shown again.
                    </p>
                    <div className="flex items-center justify-between gap-2 rounded-md border border-border bg-background px-3 py-2">
                      <code className="break-all font-mono text-xs">{newlyIssuedKey}</code>
                      <Button
                        size="sm"
                        onClick={() => void handleCopy(newlyIssuedKey, "key")}
                      >
                        {copiedLabel === "key" ? "Copied" : "Copy"}
                      </Button>
                    </div>
                  </div>
                )}

                {!mcpKeyLoading && mcpKeyStatus && (
                  <div className="space-y-3">
                    {mcpKeyStatus.has_key ? (
                      <>
                        <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs tabular-nums text-muted-foreground">
                          <p className="font-medium text-foreground">
                            Active prefix: {mcpKeyStatus.key_prefix}...
                          </p>
                          <p className="mt-1">
                            {mcpKeyStatus.created_at
                              ? `Created ${new Date(mcpKeyStatus.created_at).toLocaleString()}`
                              : ""}
                            {mcpKeyStatus.last_used_at
                              ? ` · Last used ${new Date(mcpKeyStatus.last_used_at).toLocaleString()}`
                              : " · Never used"}
                          </p>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          Regenerating replaces your previous key. Revoking immediately disconnects
                          Claude.
                        </p>
                        <div className="flex flex-wrap items-center gap-2">
                          <Button
                            disabled={mcpKeySaving}
                            onClick={() => void handleGenerateMcpKey()}
                          >
                            <RefreshCw className="size-3.5" />
                            {mcpKeySaving ? "Working..." : "Regenerate key"}
                          </Button>
                          <Button
                            variant="outline"
                            disabled={mcpKeySaving}
                            onClick={() => void handleRevokeMcpKey()}
                          >
                            Revoke key
                          </Button>
                        </div>
                      </>
                    ) : (
                      <>
                        <p className="text-sm text-muted-foreground">
                          No active key yet. Generate one to connect Claude Desktop with your
                          account.
                        </p>
                        <Button
                          disabled={mcpKeySaving}
                          onClick={() => void handleGenerateMcpKey()}
                        >
                          {mcpKeySaving ? "Generating..." : "Generate key"}
                        </Button>
                      </>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>

            <div className="space-y-6">
              <Card className="p-6">
                <CardHeader>
                  <CardTitle>Option 1: Claude custom connector</CardTitle>
                  <CardDescription>Recommended for remote HTTPS setup.</CardDescription>
                </CardHeader>
                <CardContent>
                  <ol className="list-decimal space-y-2 pl-5 text-sm text-muted-foreground">
                    <li>
                      Open Claude Desktop → Settings → Connectors → Add custom connector.
                    </li>
                    <li>
                      Paste <code className="font-mono text-xs text-foreground">{MCP_SERVER_URL}</code>.
                    </li>
                    <li>
                      Add header <strong className="text-foreground">Authorization</strong> with{" "}
                      <code className="font-mono text-xs text-foreground">
                        Bearer YOUR_PERSONAL_KEY
                      </code>
                      .
                    </li>
                    <li>Save and restart Claude Desktop if prompted.</li>
                  </ol>
                </CardContent>
              </Card>

              <Card className="p-6">
                <CardHeader>
                  <CardTitle>Option 2: Windows fallback</CardTitle>
                  <CardDescription>
                    Add to <code className="font-mono text-xs">%APPDATA%\Claude\claude_desktop_config.json</code>. Keep no space around the colon.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <pre className="overflow-x-auto rounded-lg border border-border bg-muted p-4 font-mono text-xs leading-relaxed text-foreground">
{JSON.stringify(
  {
    mcpServers: {
      "project-tracker": {
        command: "npx.cmd",
        args: [
          "-y",
          "mcp-remote",
          MCP_SERVER_URL,
          "--header",
          "Authorization:${AUTH_HEADER}",
        ],
        env: {
          AUTH_HEADER: `Bearer ${newlyIssuedKey ?? "YOUR_PERSONAL_KEY"}`,
        },
      },
    },
  },
  null,
  2
)}
                  </pre>
                </CardContent>
              </Card>
            </div>
          </div>
        )}
      </div>

      {/* CREATE CLIENT DIALOG */}
      <Dialog open={createClientOpen} onOpenChange={setCreateClientOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New client</DialogTitle>
            <DialogDescription>Add a client organization to track projects.</DialogDescription>
          </DialogHeader>
          <form className="space-y-4" onSubmit={(e) => void handleCreateClient(e)}>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-client-name">Client name</Label>
              <Input
                id="dialog-client-name"
                value={newClientName}
                onChange={(e) => setNewClientName(e.target.value)}
                maxLength={200}
                required
                disabled={creatingClient}
              />
              {createClientError && (
                <p className="text-xs font-medium" role="alert">
                  {createClientError}
                </p>
              )}
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCreateClientOpen(false)}
                disabled={creatingClient}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={creatingClient}>
                {creatingClient ? "Saving..." : "Create client"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* CREATE PROJECT DIALOG */}
      <Dialog open={createProjectOpen} onOpenChange={setCreateProjectOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New project</DialogTitle>
            <DialogDescription>Create a project under a client.</DialogDescription>
          </DialogHeader>
          <form className="space-y-4" onSubmit={(e) => void handleCreateProject(e)}>
            {selectedClient ? (
              <p className="text-xs text-muted-foreground">
                Client: <strong className="text-foreground">{selectedClient}</strong>
              </p>
            ) : (
              <div className="space-y-1.5">
                <Label htmlFor="dialog-project-client">Client</Label>
                <NativeSelect
                  id="dialog-project-client"
                  value={newProjectClient}
                  onChange={(e) => setNewProjectClient(e.target.value)}
                  required
                  disabled={creatingProject}
                >
                  <option value="">Choose a client</option>
                  {clients.map((c) => (
                    <option key={c.id} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="dialog-project-name">Project name</Label>
              <Input
                id="dialog-project-name"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                maxLength={200}
                required
                disabled={creatingProject}
              />
              {createProjectError && (
                <p className="text-xs font-medium" role="alert">
                  {createProjectError}
                </p>
              )}
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCreateProjectOpen(false)}
                disabled={creatingProject}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={creatingProject}>
                {creatingProject ? "Saving..." : "Create project"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* CREATE TASK DIALOG */}
      <Dialog open={createTaskOpen} onOpenChange={setCreateTaskOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New task</DialogTitle>
            <DialogDescription>Add a task with owner, status, and due date.</DialogDescription>
          </DialogHeader>
          <form className="space-y-4" onSubmit={(e) => void handleCreateTask(e)}>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-task-project">Project</Label>
              <NativeSelect
                id="dialog-task-project"
                value={
                  taskProjectOptions.some((p) => String(p.id) === newTaskProjectId)
                    ? newTaskProjectId
                    : ""
                }
                onChange={(e) => setNewTaskProjectId(e.target.value)}
                required
                disabled={creatingTask}
              >
                <option value="">Choose a project</option>
                {taskProjectOptions.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.client} — {p.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-task-title">Title</Label>
              <Input
                id="dialog-task-title"
                value={newTaskTitle}
                onChange={(e) => setNewTaskTitle(e.target.value)}
                maxLength={200}
                required
                disabled={creatingTask}
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="dialog-task-due">Due date</Label>
                <Input
                  id="dialog-task-due"
                  type="date"
                  value={newTaskDueDate}
                  onChange={(e) => setNewTaskDueDate(e.target.value)}
                  required
                  disabled={creatingTask}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="dialog-task-status">Status</Label>
                <NativeSelect
                  id="dialog-task-status"
                  value={newTaskStatus}
                  onChange={(e) => {
                    if (isTaskStatus(e.target.value)) setNewTaskStatus(e.target.value);
                  }}
                  disabled={creatingTask}
                >
                  {TASK_COLUMNS.map((col) => (
                    <option key={col.status} value={col.status}>
                      {col.label}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-task-owner">Owner (optional)</Label>
              <NativeSelect
                id="dialog-task-owner"
                value={newTaskOwner}
                onChange={(e) => setNewTaskOwner(e.target.value)}
                disabled={creatingTask}
              >
                <option value="">Unassigned</option>
                {teamMembers
                  .filter((m) => m.is_active)
                  .map((m) => (
                    <option key={m.id} value={m.name}>
                      {m.name} ({m.email})
                    </option>
                  ))}
              </NativeSelect>
            </div>
            {createTaskError && (
              <p className="text-xs font-medium" role="alert">
                {createTaskError}
              </p>
            )}
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCreateTaskOpen(false)}
                disabled={creatingTask}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={creatingTask}>
                {creatingTask ? "Saving..." : "Create task"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* ADD TEAM MEMBER DIALOG */}
      <Dialog open={createMemberOpen} onOpenChange={setCreateMemberOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add team member</DialogTitle>
            <DialogDescription>Create a new team account with role and team.</DialogDescription>
          </DialogHeader>
          <form className="space-y-4" onSubmit={(e) => void handleCreateTeamMember(e)}>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-member-name">Name</Label>
              <Input
                id="dialog-member-name"
                value={newMemberName}
                onChange={(e) => setNewMemberName(e.target.value)}
                maxLength={200}
                required
                disabled={creatingMember}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-member-email">Email</Label>
              <Input
                id="dialog-member-email"
                type="email"
                value={newMemberEmail}
                onChange={(e) => setNewMemberEmail(e.target.value)}
                required
                disabled={creatingMember}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="dialog-member-password">Temporary password</Label>
              <Input
                id="dialog-member-password"
                type="password"
                minLength={8}
                value={newMemberPassword}
                onChange={(e) => setNewMemberPassword(e.target.value)}
                required
                disabled={creatingMember}
              />
              <p className="text-xs text-muted-foreground">At least 8 characters.</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="dialog-member-role">Role</Label>
                <NativeSelect
                  id="dialog-member-role"
                  value={newMemberRole}
                  onChange={(e) => {
                    if (isUserRole(e.target.value)) {
                      setNewMemberRole(e.target.value);
                      if (e.target.value === "admin") setNewMemberTeamId("");
                    }
                  }}
                  disabled={creatingMember}
                >
                  {ROLE_OPTIONS.map((role) => (
                    <option key={role} value={role}>
                      {ROLE_LABELS[role]}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              {newMemberRole !== "admin" && (
                <div className="space-y-1.5">
                  <Label htmlFor="dialog-member-team">Team</Label>
                  <NativeSelect
                    id="dialog-member-team"
                    value={newMemberTeamId}
                    onChange={(e) => setNewMemberTeamId(e.target.value)}
                    required
                    disabled={creatingMember}
                  >
                    <option value="">Choose a team</option>
                    {teams.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name}
                      </option>
                    ))}
                  </NativeSelect>
                </div>
              )}
            </div>
            {createMemberError && (
              <p className="text-xs font-medium" role="alert">
                {createMemberError}
              </p>
            )}
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setCreateMemberOpen(false)}
                disabled={creatingMember}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={creatingMember}>
                {creatingMember ? "Adding..." : "Add member"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* TASK DETAIL DIALOG */}
      <Dialog
        open={detailTask !== null}
        onOpenChange={(open) => {
          if (!open) setDetailTaskId(null);
        }}
      >
        {detailTask && (
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{detailTask.title}</DialogTitle>
              <DialogDescription>
                {detailTask.client} · {detailTask.project}
                {detailTask.team ? ` · ${detailTask.team}` : ""}
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={detailTask.status} />
                {taskData &&
                  detailTask.due_date < taskData.today &&
                  detailTask.status !== "done" && <OverdueBadge />}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="detail-status">Status</Label>
                {detailTask.allowed_statuses.some((s) => s !== detailTask.status) ? (
                  <NativeSelect
                    id="detail-status"
                    value={detailTask.status}
                    disabled={savingStatusTaskId !== null}
                    onChange={(e) => {
                      if (isTaskStatus(e.target.value)) {
                        void handleTaskStatusChange(detailTask.id, e.target.value);
                      }
                    }}
                  >
                    {statusOptionsForTask(detailTask).map((value) => (
                      <option key={value} value={value}>
                        {STATUS_LABELS[value]}
                      </option>
                    ))}
                  </NativeSelect>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {STATUS_LABELS[detailTask.status]} (locked for your role)
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label>Owner</Label>
                {isAdmin ? (
                  <NativeSelect
                    aria-label="Change task owner"
                    value="__keep_current__"
                    disabled={updatingTaskId === detailTask.id}
                    onChange={(e) =>
                      void handleTaskOwnerChange(detailTask.id, e.target.value)
                    }
                  >
                    <option value="__keep_current__">
                      {detailTask.owner ?? "Unassigned"}
                    </option>
                    {detailTask.owner && <option value="">Unassign owner</option>}
                    {teamMembers
                      .filter((m) => m.is_active)
                      .map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} ({m.email})
                        </option>
                      ))}
                  </NativeSelect>
                ) : (
                  <p className="text-sm">{detailTask.owner ?? "Unassigned"}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="detail-due-date">Due date</Label>
                {isAdmin ? (
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => void handleTaskDueDateChange(e, detailTask.id)}
                  >
                    <Input
                      id="detail-due-date"
                      type="date"
                      value={dueDateDrafts[detailTask.id] ?? detailTask.due_date}
                      disabled={updatingTaskId === detailTask.id}
                      onChange={(e) =>
                        setDueDateDrafts((curr) => ({
                          ...curr,
                          [detailTask.id]: e.target.value,
                        }))
                      }
                    />
                    <Button
                      type="submit"
                      variant="outline"
                      disabled={
                        updatingTaskId === detailTask.id ||
                        (dueDateDrafts[detailTask.id] ?? detailTask.due_date) ===
                          detailTask.due_date
                      }
                    >
                      Save
                    </Button>
                  </form>
                ) : (
                  <p className="flex items-center gap-1.5 text-sm tabular-nums">
                    <Calendar className="size-3.5 text-muted-foreground" />
                    {detailTask.due_date}
                  </p>
                )}
              </div>
            </div>

            <DialogFooter className="sm:justify-between">
              {isAdmin ? (
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={() =>
                    setDeleteTarget({
                      kind: "task",
                      id: detailTask.id,
                      label: detailTask.title,
                      context: `${detailTask.client} / ${detailTask.project}; ${STATUS_LABELS[detailTask.status]}, due ${detailTask.due_date}`,
                    })
                  }
                >
                  <Trash2 className="size-3.5" />
                  Delete
                </Button>
              ) : (
                <span />
              )}
              <Button variant="outline" onClick={() => setDetailTaskId(null)}>
                Close
              </Button>
            </DialogFooter>
          </DialogContent>
        )}
      </Dialog>

      {/* DELETE CONFIRMATION DIALOG */}
      <Dialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open && !deleting) {
            setDeleteTarget(null);
            setDeleteError(null);
          }
        }}
      >
        {deleteTarget && (
          <DialogContent>
            <DialogHeader>
              <DialogTitle>
                {deleteTarget.counts
                  ? "Confirm permanent deletion"
                  : `Delete ${deleteTarget.kind}?`}
              </DialogTitle>
              <DialogDescription>{deleteTarget.label}</DialogDescription>
            </DialogHeader>
            <p className="text-sm text-muted-foreground">{deleteTarget.context}</p>
            {deleteTarget.counts && (
              <ul className="list-disc space-y-1 pl-5 text-sm tabular-nums">
                {deleteTarget.counts.projects !== undefined && (
                  <li>{deleteTarget.counts.projects} project(s)</li>
                )}
                <li>{deleteTarget.counts.tasks} task(s)</li>
              </ul>
            )}
            {(deleteTarget.kind === "client" || deleteTarget.kind === "project") &&
              !deleteTarget.counts && (
                <p className="text-xs text-muted-foreground">
                  You will review the exact child counts before records with contents are deleted.
                </p>
              )}
            {deleteError && (
              <p className="text-xs font-medium" role="alert">
                {deleteError}
              </p>
            )}
            <DialogFooter>
              <Button
                variant="outline"
                disabled={deleting}
                onClick={() => {
                  setDeleteTarget(null);
                  setDeleteError(null);
                }}
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                disabled={deleting}
                onClick={() => void handleDeleteConfirm()}
              >
                {deleting
                  ? "Deleting..."
                  : deleteTarget.counts
                    ? "Delete permanently"
                    : deleteTarget.kind === "task"
                      ? "Delete task"
                      : "Continue"}
              </Button>
            </DialogFooter>
          </DialogContent>
        )}
      </Dialog>
    </AppShell>
  );
}
