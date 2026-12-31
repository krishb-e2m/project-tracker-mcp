"use client";

import {
  DragEvent,
  FormEvent,
  KeyboardEvent as ReactKeyboardEvent,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import {
  ApiError,
  clearStoredToken,
  ClientItem,
  createClient,
  createProject,
  createTeamMember,
  createTask,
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

type Screen = "clients" | "board" | "my-tasks" | "review" | "team" | "connect-mcp";
type TaskView = "table" | "kanban";

type DeleteTarget = {
  kind: "task" | "project" | "client";
  id: number;
  label: string;
  context: string;
  counts?: { projects?: number; tasks: number };
};

const ROLE_LABELS: Record<UserRole, string> = {
  admin: "Admin",
  ai_engineer: "AI Engineer",
  associate_ai_engineer: "Associate AI Engineer",
  ai_intern: "AI Intern",
};

const ROLE_OPTIONS: UserRole[] = [
  "ai_intern",
  "associate_ai_engineer",
  "ai_engineer",
  "admin",
];

const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  qa: "QA",
  done: "Done",
};

const TASK_COLUMNS: { status: TaskStatus; label: string }[] = [
  { status: "todo", label: "To do" },
  { status: "in_progress", label: "In progress" },
  { status: "qa", label: "QA" },
  { status: "done", label: "Done" },
];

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

export default function HomePage() {
  const [authenticated, setAuthenticated] = useState<boolean>(false);
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [checkingSession, setCheckingSession] = useState<boolean>(true);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const [screen, setScreen] = useState<Screen>("clients");
  const [clients, setClients] = useState<ClientItem[]>([]);
  const [clientsLoading, setClientsLoading] = useState<boolean>(false);
  const [clientsError, setClientsError] = useState<string | null>(null);
  const [newClientName, setNewClientName] = useState<string>("");
  const [creatingClient, setCreatingClient] = useState<boolean>(false);
  const [createClientError, setCreateClientError] = useState<string | null>(null);

  const [selectedClient, setSelectedClient] = useState<string>("");
  const [selectedTeam, setSelectedTeam] = useState<string>("");
  const [dueFilter, setDueFilter] = useState<DueFilter>("all");
  const [taskView, setTaskView] = useState<TaskView>("table");
  const [taskData, setTaskData] = useState<TaskListResponse | null>(null);
  const [tasksLoading, setTasksLoading] = useState<boolean>(false);
  const [tasksError, setTasksError] = useState<string | null>(null);
  const [statusUpdateError, setStatusUpdateError] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [savingStatusTaskId, setSavingStatusTaskId] = useState<number | null>(null);
  const savingStatusTaskIdRef = useRef<number | null>(null);
  const [draggedTaskId, setDraggedTaskId] = useState<number | null>(null);

  const [reviewData, setReviewData] = useState<TaskListResponse | null>(null);
  const [reviewLoading, setReviewLoading] = useState<boolean>(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

  const [teams, setTeams] = useState<TeamItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [teamMembers, setTeamMembers] = useState<TeamMemberItem[]>([]);
  const [optionsLoading, setOptionsLoading] = useState<boolean>(false);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [newProjectClient, setNewProjectClient] = useState<string>("");
  const [newProjectName, setNewProjectName] = useState<string>("");
  const [creatingProject, setCreatingProject] = useState<boolean>(false);
  const [createProjectError, setCreateProjectError] = useState<string | null>(null);
  const [newTaskProjectId, setNewTaskProjectId] = useState<string>("");
  const [newTaskTitle, setNewTaskTitle] = useState<string>("");
  const [newTaskDueDate, setNewTaskDueDate] = useState<string>("");
  const [newTaskOwner, setNewTaskOwner] = useState<string>("");
  const [newTaskStatus, setNewTaskStatus] = useState<TaskStatus>("todo");
  const [creatingTask, setCreatingTask] = useState<boolean>(false);
  const [createTaskError, setCreateTaskError] = useState<string | null>(null);
  const [updatingTaskId, setUpdatingTaskId] = useState<number | null>(null);
  const [dueDateDrafts, setDueDateDrafts] = useState<Record<number, string>>({});

  const [teamMembersLoading, setTeamMembersLoading] = useState<boolean>(false);
  const [teamMembersError, setTeamMembersError] = useState<string | null>(null);
  const [newMemberName, setNewMemberName] = useState<string>("");
  const [newMemberEmail, setNewMemberEmail] = useState<string>("");
  const [newMemberPassword, setNewMemberPassword] = useState<string>("");
  const [newMemberRole, setNewMemberRole] = useState<UserRole>("ai_intern");
  const [newMemberTeamId, setNewMemberTeamId] = useState<string>("");
  const [creatingMember, setCreatingMember] = useState<boolean>(false);
  const [createMemberError, setCreateMemberError] = useState<string | null>(null);
  const [updatingMemberId, setUpdatingMemberId] = useState<number | null>(null);

  const [mcpKeyStatus, setMcpKeyStatus] = useState<McpKeyStatus | null>(null);
  const [mcpKeyLoading, setMcpKeyLoading] = useState<boolean>(false);
  const [mcpKeyError, setMcpKeyError] = useState<string | null>(null);
  const [mcpKeySaving, setMcpKeySaving] = useState<boolean>(false);
  const [newlyIssuedKey, setNewlyIssuedKey] = useState<string | null>(null);
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);

  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<boolean>(false);
  const deleteDialogTriggerRef = useRef<HTMLElement | null>(null);
  const deleteDialogCancelRef = useRef<HTMLButtonElement | null>(null);
  const deleteDialogWasOpenRef = useRef<boolean>(false);

  useEffect(() => {
    const isOpen = deleteTarget !== null;
    if (isOpen && !deleteDialogWasOpenRef.current) {
      deleteDialogCancelRef.current?.focus();
    } else if (!isOpen && deleteDialogWasOpenRef.current) {
      const trigger = deleteDialogTriggerRef.current;
      if (trigger?.isConnected) trigger.focus();
    }
    deleteDialogWasOpenRef.current = isOpen;
  }, [deleteTarget]);

  function openDeleteDialog(target: DeleteTarget) {
    const activeElement = document.activeElement;
    deleteDialogTriggerRef.current =
      activeElement instanceof HTMLElement ? activeElement : null;
    setDeleteError(null);
    setDeleteTarget(target);
  }

  function closeDeleteDialog() {
    if (deleting) return;
    setDeleteTarget(null);
    setDeleteError(null);
  }

  function handleDeleteDialogKeyDown(event: ReactKeyboardEvent<HTMLElement>) {
    if (event.key === "Escape") {
      event.preventDefault();
      closeDeleteDialog();
      return;
    }
    if (event.key !== "Tab") return;

    const focusable = Array.from(
      event.currentTarget.querySelectorAll<HTMLElement>(
        'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'
      )
    );
    if (focusable.length === 0) return;

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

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
    setScreen("clients");
    setLoginError(message);
  }, []);

  const loadClients = useCallback(async () => {
    setClientsLoading(true);
    setClientsError(null);
    try {
      const list = await fetchClients();
      setClients(list);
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
        const data = await fetchTasks({
          client: clientName || undefined,
          team: teamName || undefined,
          due,
        });
        setTaskData(data);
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
        const data = await fetchTasks({
          pendingReview: true,
          team: teamName || undefined,
        });
        setReviewData(data);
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
        if (user.role === "admin") {
          setScreen("clients");
          await loadClients();
        } else {
          setScreen("my-tasks");
        }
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
  }, [handleUnauthorized, loadClients, loadTasks]);

  useEffect(() => {
    if (!authenticated || (screen !== "board" && screen !== "my-tasks")) return;
    const client = screen === "my-tasks" ? "" : selectedClient;
    const team = screen === "board" ? selectedTeam : "";
    const run = Promise.resolve().then(() => loadTasks(client, dueFilter, team));
    void run;
  }, [authenticated, screen, selectedClient, selectedTeam, dueFilter, loadTasks]);

  useEffect(() => {
    if (!authenticated || screen !== "review") return;
    const team = currentUser?.role === "admin" ? selectedTeam : "";
    const run = Promise.resolve().then(() => {
      void loadReviewQueue(team);
      if (currentUser?.role === "admin") {
        void loadBoardOptions();
      }
    });
    void run;
  }, [authenticated, screen, selectedTeam, currentUser?.role, loadReviewQueue, loadBoardOptions]);

  useEffect(() => {
    if (!authenticated || screen !== "board") return;
    const run = Promise.resolve().then(() => loadBoardOptions());
    void run;
  }, [authenticated, screen, loadBoardOptions]);

  useEffect(() => {
    if (!authenticated || screen !== "team" || currentUser?.role !== "admin") return;
    const run = Promise.resolve().then(() => loadTeamMembers());
    void run;
  }, [authenticated, currentUser?.role, screen, loadTeamMembers]);

  useEffect(() => {
    if (!authenticated || screen !== "connect-mcp") return;
    const run = Promise.resolve().then(() => loadMcpKeyStatus());
    void run;
  }, [authenticated, screen, loadMcpKeyStatus]);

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
      setScreen(user.role === "admin" ? "clients" : "my-tasks");
      if (user.role === "admin") await loadClients();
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
    setDueFilter("all");
    setTaskView("table");
    setStatusNotice(null);
    setMcpKeyStatus(null);
    setNewlyIssuedKey(null);
    setCopiedLabel(null);
    setLoginError(null);
  }

  function openBoard(clientName: string) {
    setSelectedClient(clientName);
    setNewProjectClient(clientName);
    setNewTaskProjectId("");
    setScreen("board");
  }

  async function handleCreateClient(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingClient(true);
    setCreateClientError(null);
    try {
      await createClient(newClientName);
      setNewClientName("");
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
      await createProject(selectedClient || newProjectClient, newProjectName);
      setNewProjectName("");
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
      await createTask({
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
    setDraggedTaskId(null);
    try {
      const result = await updateTaskStatus(taskId, status);
      if (result.redirected_to_qa && result.message) {
        setStatusNotice(result.message);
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
      setStatusUpdateError(err instanceof Error ? err.message : "Failed to update task status");
    } finally {
      savingStatusTaskIdRef.current = null;
      setSavingStatusTaskId(null);
    }
  }

  function handleTaskDragStart(event: DragEvent<HTMLElement>, taskId: number) {
    if (savingStatusTaskIdRef.current !== null || updatingTaskId !== null) {
      event.preventDefault();
      return;
    }
    const task = taskData?.items.find((item) => item.id === taskId);
    if (!task || task.allowed_statuses.length === 0) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(taskId));
    setDraggedTaskId(taskId);
  }

  function handleTaskDrop(event: DragEvent<HTMLElement>, status: TaskStatus) {
    event.preventDefault();
    if (savingStatusTaskIdRef.current !== null || updatingTaskId !== null) return;
    const taskId = Number(event.dataTransfer.getData("text/plain"));
    if (!Number.isInteger(taskId) || taskId <= 0) return;
    const task = taskData?.items.find((item) => item.id === taskId);
    if (task && task.status !== status && task.allowed_statuses.includes(status)) {
      void handleTaskStatusChange(taskId, status);
    }
    setDraggedTaskId(null);
  }

  async function handleTaskDueDateChange(event: FormEvent<HTMLFormElement>, taskId: number) {
    event.preventDefault();
    setUpdatingTaskId(taskId);
    setTasksError(null);
    try {
      await updateTaskDueDate(taskId, dueDateDrafts[taskId]);
      setDueDateDrafts((current) => {
        const next = { ...current };
        delete next[taskId];
        return next;
      });
      await loadTasks(selectedClient, dueFilter, selectedTeam);
    } catch (err) {
      setTasksError(err instanceof Error ? err.message : "Failed to update task due date");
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
      await loadTasks(selectedClient, dueFilter, selectedTeam);
    } catch (err) {
      setTasksError(err instanceof Error ? err.message : "Failed to update task owner");
    } finally {
      setUpdatingTaskId(null);
    }
  }

  async function handleCreateTeamMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingMember(true);
    setCreateMemberError(null);
    try {
      await createTeamMember({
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
      const fallbackTeamId =
        member.team_id ?? (teams.length > 0 ? teams[0].id : null);
      const updated = await updateTeamMember(member.id, {
        role,
        team_id: role === "admin" ? null : fallbackTeamId,
      });
      setTeamMembers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item))
      );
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
      setDeleteTarget(null);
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

  const taskProjectOptions = projects.filter(
    (project) => !selectedClient || project.client === selectedClient
  );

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
    } catch {
      setMcpKeyError("Could not copy automatically. Select and copy the value manually.");
    }
  }

  const canReview =
    currentUser?.role === "admin" ||
    currentUser?.role === "ai_engineer" ||
    currentUser?.role === "associate_ai_engineer";

  const pageTitle: Record<Screen, string> = {
    clients: "Clients",
    board: "Board",
    "my-tasks": "My tasks",
    review: "Review queue",
    team: "Team",
    "connect-mcp": "Connect MCP",
  };
  const pageDescription: Record<Screen, string> = {
    clients: "Keep client relationships and project work in one place.",
    board: "Track work across clients, projects, teams, and owners.",
    "my-tasks":
      currentUser?.role === "ai_intern"
        ? "Your assigned work, with status and due dates at a glance."
        : "Your work and your team's junior tasks, with status and due dates.",
    review: "Tasks in QA waiting for your approval or feedback.",
    team: "Manage team access, roles, teams, and account status.",
    "connect-mcp": "Manage your personal MCP key and connect Claude Desktop.",
  };

  function renderPrimaryNavigation(className: string) {
    const items: { screen: Screen; label: string }[] =
      currentUser?.role === "admin"
        ? [
            { screen: "clients", label: "Clients" },
            { screen: "board", label: "Board" },
            { screen: "review", label: "Review queue" },
            { screen: "team", label: "Team" },
            { screen: "connect-mcp", label: "Connect MCP" },
          ]
        : canReview
          ? [
              { screen: "my-tasks", label: "My tasks" },
              { screen: "review", label: "Review queue" },
              { screen: "connect-mcp", label: "Connect MCP" },
            ]
          : [
              { screen: "my-tasks", label: "My tasks" },
              { screen: "connect-mcp", label: "Connect MCP" },
            ];

    return (
      <nav className={className} aria-label="Primary navigation">
        {items.map((item) => (
          <button
            key={item.screen}
            type="button"
            className={`nav-link ${screen === item.screen ? "nav-link-active" : ""}`}
            aria-current={screen === item.screen ? "page" : undefined}
            onClick={() => {
              setStatusNotice(null);
              if (item.screen === "board") {
                openBoard(selectedClient);
              } else {
                setScreen(item.screen);
              }
            }}
          >
            {item.label}
          </button>
        ))}
      </nav>
    );
  }

  function renderTaskViewToggle() {
    return (
      <div className="toolbar-group" role="group" aria-label="Task view">
        {(["table", "kanban"] as const).map((view) => (
          <button
            key={view}
            type="button"
            className={`button button-secondary ${taskView === view ? "button-active" : ""}`}
            aria-pressed={taskView === view}
            onClick={() => setTaskView(view)}
          >
            {view === "table" ? "Table" : "Kanban"}
          </button>
        ))}
      </div>
    );
  }

  function renderTaskResults(canManage: boolean) {
    if (tasksLoading) {
      return (
        <div className="status-box loading-box" role="status" aria-live="polite">
          <span className="loading-indicator" aria-hidden="true" />
          Loading tasks...
        </div>
      );
    }
    if (tasksError) {
      return (
        <div className="status-box status-error" role="alert">
          {tasksError}
          <button
            type="button"
            className="button button-secondary"
            onClick={() =>
              void loadTasks(
                canManage ? selectedClient : "",
                dueFilter,
                canManage ? selectedTeam : ""
              )
            }
          >
            Retry
          </button>
        </div>
      );
    }
    if (!taskData) return null;

    const today = taskData.today;
    const visibleTasks = taskData.items.filter(
      (task) => dueFilter === "all" || task.status !== "done"
    );
    const statusControlsDisabled = savingStatusTaskId !== null || updatingTaskId !== null;
    const draggedTask = taskData.items.find((task) => task.id === draggedTaskId);

    function statusOptionsForTask(task: TaskItem): TaskStatus[] {
      const allowed = task.allowed_statuses;
      return TASK_COLUMNS.map((c) => c.status).filter(
        (s) => s === task.status || allowed.includes(s)
      );
    }

    function renderKanbanCard(task: TaskItem) {
      const isOverdue = task.due_date < today && task.status !== "done";
      const options = statusOptionsForTask(task);
      const canMove = task.allowed_statuses.some((s) => s !== task.status);
      return (
        <article
          key={task.id}
          className={`kanban-task ${draggedTaskId === task.id ? "kanban-task-dragging" : ""}`}
          draggable={!statusControlsDisabled && canMove}
          onDragStart={(event) => handleTaskDragStart(event, task.id)}
          onDragEnd={() => setDraggedTaskId(null)}
          aria-label={`Task card: ${task.title}`}
        >
          <div className="kanban-task-heading">
            <h4>{task.title}</h4>
            {isOverdue && (
              <span className="kanban-overdue" aria-label="Overdue task">
                Overdue
              </span>
            )}
          </div>
          <dl className="kanban-task-details">
            <div>
              <dt>Client</dt>
              <dd>{task.client}</dd>
            </div>
            <div>
              <dt>Project</dt>
              <dd>{task.project}</dd>
            </div>
            {canManage && task.team && (
              <div>
                <dt>Team</dt>
                <dd>{task.team}</dd>
              </div>
            )}
            <div>
              <dt>Owner</dt>
              <dd>{task.owner ?? "Unassigned"}</dd>
            </div>
            <div>
              <dt>Due</dt>
              <dd className={`task-date ${isOverdue ? "overdue-date" : ""}`}>
                {task.due_date}
              </dd>
            </div>
          </dl>
          <div className="kanban-task-status">
            <label htmlFor={`kanban-status-${task.id}`}>Status</label>
            {canMove ? (
              <select
                id={`kanban-status-${task.id}`}
                className="select inline-select"
                value={task.status}
                disabled={statusControlsDisabled}
                onChange={(event) => {
                  const value = event.target.value;
                  if (isTaskStatus(value)) {
                    void handleTaskStatusChange(task.id, value);
                  }
                }}
              >
                {options.map((value) => (
                  <option key={value} value={value}>
                    {STATUS_LABELS[value]}
                  </option>
                ))}
              </select>
            ) : (
              <span className="status-badge">{STATUS_LABELS[task.status]}</span>
            )}
            {savingStatusTaskId === task.id && (
              <span className="kanban-saving">Saving...</span>
            )}
          </div>
        </article>
      );
    }

    return (
      <>
        <p className="meta task-summary">
          Total matching tasks: <strong>{taskData.total}</strong> &middot; Today (IST):{" "}
          {taskData.today}
        </p>
        {taskData.truncated && (
          <div className="status-box status-warn" role="status">
            Showing the first {taskData.items.length} of {taskData.total} matching tasks (limit
            200). Filter by client or due date to narrow results. Kanban counts show these
            displayed tasks.
          </div>
        )}
        {statusNotice && (
          <div className="status-box status-info" role="status">
            {statusNotice}
          </div>
        )}
        {statusUpdateError && (
          <div className="status-box status-error" role="alert">
            {statusUpdateError}
          </div>
        )}
        {taskView === "kanban" ? (
          <>
            {dueFilter !== "all" && (
              <p className="kanban-filter-note">
                Done tasks are excluded from Overdue and Due this week filters, so the Done
                column is empty in these views.
              </p>
            )}
            <p className="kanban-scroll-hint">
              Scroll within the board to see each status column.
            </p>
            <div className="kanban-scroll">
              <div className="kanban-board">
                {TASK_COLUMNS.map((column) => {
                  const columnTasks = visibleTasks.filter(
                    (task) => task.status === column.status
                  );
                  const excludesDone = column.status === "done" && dueFilter !== "all";
                  const canDropHere =
                    draggedTask !== undefined &&
                    draggedTask.status !== column.status &&
                    draggedTask.allowed_statuses.includes(column.status);
                  return (
                    <section
                      key={column.status}
                      className={`kanban-column ${canDropHere ? "kanban-column-ready" : ""}`}
                      aria-label={`${column.label}, ${columnTasks.length} tasks`}
                      onDragOver={(event) => {
                        if (!statusControlsDisabled && canDropHere) {
                          event.preventDefault();
                          event.dataTransfer.dropEffect = "move";
                        }
                      }}
                      onDrop={(event) => handleTaskDrop(event, column.status)}
                    >
                      <div className="kanban-column-heading">
                        <h3>{column.label}</h3>
                        <span className="kanban-count">{columnTasks.length}</span>
                      </div>
                      {columnTasks.length === 0 ? (
                        <p className="kanban-empty">
                          {excludesDone
                            ? `Done tasks are excluded from the ${
                                dueFilter === "overdue" ? "Overdue" : "Due this week"
                              } filter.`
                            : "No tasks in this column."}
                        </p>
                      ) : (
                        <div className="kanban-cards">
                          {columnTasks.map((task) => renderKanbanCard(task))}
                        </div>
                      )}
                    </section>
                  );
                })}
              </div>
            </div>
          </>
        ) : visibleTasks.length === 0 ? (
          <div className="status-box empty-state">
            <strong>No tasks match these filters.</strong>
            <span>Try another client, team, or due-date filter.</span>
          </div>
        ) : (
          <>
            <p className="table-scroll-hint">
              On narrow screens, scroll the table sideways to see all columns.
            </p>
            <div
              className="table-wrap"
              role="region"
              aria-label="Scrollable task table"
              tabIndex={0}
            >
              <table className="task-table">
                <caption className="sr-only">
                  {canManage ? "Tasks on the client board" : "Your visible tasks"}
                </caption>
                <thead>
                <tr>
                  <th>Client</th>
                  <th>Project</th>
                  <th>Task</th>
                  {canManage && <th>Team</th>}
                  <th>Owner</th>
                  <th>Status</th>
                  <th>Due</th>
                  {canManage && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {visibleTasks.map((task) => {
                  const isOverdue = task.due_date < taskData.today && task.status !== "done";
                  const options = statusOptionsForTask(task);
                  const canMove = task.allowed_statuses.some((s) => s !== task.status);
                  return (
                    <tr key={task.id}>
                      <td>{task.client}</td>
                      <td>{task.project}</td>
                      <td>{task.title}</td>
                      {canManage && <td>{task.team ?? "—"}</td>}
                      {canManage ? (
                        <td>
                          <select
                            className="select inline-select"
                            aria-label={`Change owner for ${task.title}`}
                            value="__keep_current__"
                            disabled={
                              updatingTaskId === task.id ||
                              savingStatusTaskId !== null ||
                              optionsLoading
                            }
                            onChange={(event) =>
                              void handleTaskOwnerChange(task.id, event.target.value)
                            }
                          >
                            <option value="__keep_current__">
                              {task.owner ? `Keep current: ${task.owner}` : "Unassigned"}
                            </option>
                            {task.owner && <option value="">Unassign owner</option>}
                            {teamMembers
                              .filter((member) => member.is_active)
                              .map((member) => (
                                <option key={member.id} value={member.id}>
                                  Assign {member.name} ({member.email})
                                </option>
                              ))}
                          </select>
                        </td>
                      ) : (
                        <td>{task.owner ?? "Unassigned"}</td>
                      )}
                      <td>
                        {canMove ? (
                          <select
                            className="select inline-select"
                            aria-label={`Change status for ${task.title}`}
                            value={task.status}
                            disabled={statusControlsDisabled}
                            onChange={(event) => {
                              const value = event.target.value;
                              if (isTaskStatus(value)) {
                                void handleTaskStatusChange(task.id, value);
                              }
                            }}
                          >
                            {options.map((value) => (
                              <option key={value} value={value}>
                                {STATUS_LABELS[value]}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span className="status-badge">{STATUS_LABELS[task.status]}</span>
                        )}
                      </td>
                      <td className={isOverdue ? "overdue-date due-cell" : "due-date due-cell"}>
                        {isOverdue && <span className="overdue-label">Overdue</span>}
                        {canManage ? (
                          <form
                            className="inline-edit"
                            onSubmit={(event) => void handleTaskDueDateChange(event, task.id)}
                          >
                            <input
                              type="date"
                              aria-label={`Change due date for ${task.title}`}
                              value={dueDateDrafts[task.id] ?? task.due_date}
                              disabled={
                                updatingTaskId === task.id || savingStatusTaskId !== null
                              }
                              onChange={(event) =>
                                setDueDateDrafts((current) => ({
                                  ...current,
                                  [task.id]: event.target.value,
                                }))
                              }
                            />
                            <button
                              type="submit"
                              className="button button-secondary button-small"
                              disabled={
                                updatingTaskId === task.id ||
                                savingStatusTaskId !== null ||
                                (dueDateDrafts[task.id] ?? task.due_date) === task.due_date
                              }
                            >
                              Save
                            </button>
                          </form>
                        ) : (
                          task.due_date
                        )}
                      </td>
                      {canManage && (
                        <td>
                          <button
                            type="button"
                            className="button button-danger button-small"
                            disabled={updatingTaskId === task.id || savingStatusTaskId === task.id}
                            onClick={() =>
                              openDeleteDialog({
                                kind: "task",
                                id: task.id,
                                label: task.title,
                                context: `${task.client} / ${task.project}; ${STATUS_LABELS[task.status]} and due ${task.due_date}`,
                              })
                            }
                          >
                            Delete
                          </button>
                        </td>
                      )}
                    </tr>
                  );
                })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </>
    );
  }

  if (checkingSession) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div className="brand-lockup">
            <span className="brand-mark" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-copy">
              <strong>Project Tracker</strong>
              <small>Client workspace</small>
            </span>
          </div>
          <div className="status-box loading-box" role="status" aria-live="polite">
            <span className="loading-indicator" aria-hidden="true" />
            Checking your session...
          </div>
        </section>
      </main>
    );
  }

  if (!authenticated) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div className="brand-lockup">
            <span className="brand-mark" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-copy">
              <strong>Project Tracker</strong>
              <small>Client workspace</small>
            </span>
          </div>
          <div className="auth-intro">
            <p className="eyebrow">Team sign in</p>
            <h1>Welcome back</h1>
            <p className="subtitle">Sign in with your team member account.</p>
          </div>

          {loginError && (
            <div className="status-box status-error" role="alert">
              {loginError}
            </div>
          )}
          {sessionError && (
            <div className="status-box status-error" role="alert">
              {sessionError}{" "}
              <button
                type="button"
                className="button button-secondary"
                onClick={() => window.location.reload()}
              >
                Retry
              </button>
            </div>
          )}

          <form className="form-stack" onSubmit={(e) => void handleLogin(e)}>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aarav@e2m.example"
                disabled={submitting}
              />
            </div>

            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
              />
            </div>

            <button type="submit" className="button" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
        </section>
      </main>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-copy">
            <strong>Project Tracker</strong>
            <small>Client workspace</small>
          </span>
        </div>
        <p className="sidebar-label">Workspace</p>
        {renderPrimaryNavigation("sidebar-nav")}
        <div className="sidebar-footer">
          <span className="user-monogram" aria-hidden="true">
            {currentUser?.name.charAt(0).toUpperCase()}
          </span>
          <span className="sidebar-user">
            <strong>{currentUser?.name}</strong>
            <span>
              {currentUser ? ROLE_LABELS[currentUser.role] : ""}
              {currentUser?.team ? ` · ${currentUser.team}` : ""}
            </span>
          </span>
          <button
            type="button"
            className="button button-quiet sidebar-logout"
            onClick={handleLogout}
          >
            Log out
          </button>
        </div>
      </aside>

      <main className="workspace-main">
        <header className="mobile-topbar">
          <div className="brand-lockup">
            <span className="brand-mark" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-copy">
              <strong>Project Tracker</strong>
              <small>{currentUser ? ROLE_LABELS[currentUser.role] : ""}</small>
            </span>
          </div>
          <span className="mobile-user-label">
            {currentUser?.name}
          </span>
          <button
            type="button"
            className="button button-quiet"
            onClick={handleLogout}
          >
            Log out
          </button>
        </header>
        {renderPrimaryNavigation("mobile-nav")}

        <div className="workspace-content">
          <header className="page-heading">
            <div>
              <p className="eyebrow">
                {currentUser?.role === "admin" ? "Account management" : "Your workspace"}
              </p>
              <h1>{pageTitle[screen]}</h1>
              <p className="page-description">{pageDescription[screen]}</p>
            </div>
          </header>

          <section className="content-panel">
        {currentUser?.role === "admin" && screen === "clients" && (
          <div className="clients-screen">
            <div className="toolbar">
              <button
                type="button"
                className="button"
                onClick={() => openBoard("")}
              >
                View all clients board
              </button>
            </div>

            <section className="create-panel">
              <h2>Create client</h2>
              <form className="form-stack" onSubmit={(e) => void handleCreateClient(e)}>
                <div className="field">
                  <label htmlFor="new-client-name">Client name</label>
                  <input
                    id="new-client-name"
                    value={newClientName}
                    onChange={(e) => setNewClientName(e.target.value)}
                    maxLength={200}
                    required
                    disabled={creatingClient}
                  />
                </div>
                {createClientError && (
                  <div className="status-box status-error" role="alert">
                    {createClientError}
                  </div>
                )}
                <button type="submit" className="button" disabled={creatingClient}>
                  {creatingClient ? "Saving..." : "Create client"}
                </button>
              </form>
            </section>

            {clientsLoading && (
              <div className="status-box loading-box" role="status" aria-live="polite">
                <span className="loading-indicator" aria-hidden="true" />
                Loading clients...
              </div>
            )}

            {!clientsLoading && clientsError && (
              <div className="status-box status-error" role="alert">
                {clientsError}{" "}
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => void loadClients()}
                >
                  Retry
                </button>
              </div>
            )}

            {!clientsLoading && !clientsError && clients.length === 0 && (
              <div className="status-box empty-state">
                <strong>No clients yet.</strong>
                <span>Create a client to start organizing project work.</span>
              </div>
            )}

            {!clientsLoading && !clientsError && clients.length > 0 && (
              <div className="client-grid">
                {clients.map((client) => (
                  <div key={client.id} className="client-card">
                    <button
                      type="button"
                      className="client-card-open"
                      onClick={() => openBoard(client.name)}
                    >
                      <strong>{client.name}</strong>
                      <span className="client-card-hint">Open board</span>
                    </button>
                    <button
                      type="button"
                      className="button button-danger button-small"
                      onClick={() =>
                        openDeleteDialog({
                          kind: "client",
                          id: client.id,
                          label: client.name,
                          context: "This also removes every project and task belonging to the client.",
                        })
                      }
                    >
                      Delete client
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {currentUser?.role === "admin" && screen === "board" && (
          <div className="board-screen">
            <div className="toolbar">
              <div className="toolbar-group client-filter-group">
                <label htmlFor="client-select" className="toolbar-label">
                  Client:
                </label>
                <select
                  id="client-select"
                  className="select"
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
                </select>
              </div>

              <div className="toolbar-group client-filter-group">
                <label htmlFor="team-select" className="toolbar-label">
                  Team:
                </label>
                <select
                  id="team-select"
                  className="select"
                  value={selectedTeam}
                  onChange={(e) => setSelectedTeam(e.target.value)}
                >
                  <option value="">All teams</option>
                  {teams.map((team) => (
                    <option key={team.id} value={team.name}>
                      {team.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="toolbar-group" role="group" aria-label="Due filter">
                {(
                  [
                    ["all", "All"],
                    ["overdue", "Overdue"],
                    ["this_week", "Due this week"],
                  ] as const
                ).map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    className={`button button-secondary ${
                      dueFilter === value ? "button-active" : ""
                    }`}
                    aria-pressed={dueFilter === value}
                    onClick={() => setDueFilter(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {renderTaskViewToggle()}
            </div>

            {renderTaskResults(true)}

            <div className="create-grid">
              <section className="create-panel">
                <h2>Create project</h2>
                <form className="form-stack" onSubmit={(e) => void handleCreateProject(e)}>
                  {selectedClient ? (
                    <p className="meta">Client: {selectedClient}</p>
                  ) : (
                    <div className="field">
                      <label htmlFor="new-project-client">Client</label>
                      <select
                        id="new-project-client"
                        className="select"
                        value={newProjectClient}
                        onChange={(e) => setNewProjectClient(e.target.value)}
                        required
                        disabled={creatingProject}
                      >
                        <option value="">Choose a client</option>
                        {clients.map((client) => (
                          <option key={client.id} value={client.name}>
                            {client.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  <div className="field">
                    <label htmlFor="new-project-name">Project name</label>
                    <input
                      id="new-project-name"
                      value={newProjectName}
                      onChange={(e) => setNewProjectName(e.target.value)}
                      maxLength={200}
                      required
                      disabled={creatingProject}
                    />
                  </div>
                  {createProjectError && (
                    <div className="status-box status-error" role="alert">
                      {createProjectError}
                    </div>
                  )}
                  <button
                    type="submit"
                    className="button"
                    disabled={creatingProject || optionsLoading}
                  >
                    {creatingProject ? "Saving..." : "Create project"}
                  </button>
                </form>
              </section>

              <section className="create-panel">
                <h2>Create task</h2>
                {optionsError && (
                  <div className="status-box status-error" role="alert">
                    {optionsError}{" "}
                    <button
                      type="button"
                      className="button button-secondary"
                      onClick={() => void loadBoardOptions()}
                    >
                      Retry
                    </button>
                  </div>
                )}
                <form className="form-stack" onSubmit={(e) => void handleCreateTask(e)}>
                  <div className="field">
                    <label htmlFor="new-task-project">Project</label>
                    <select
                      id="new-task-project"
                      className="select"
                      value={
                        taskProjectOptions.some(
                          (project) => String(project.id) === newTaskProjectId
                        )
                          ? newTaskProjectId
                          : ""
                      }
                      onChange={(e) => setNewTaskProjectId(e.target.value)}
                      required
                      disabled={creatingTask || optionsLoading}
                    >
                      <option value="">Choose a project</option>
                      {taskProjectOptions.map((project) => (
                        <option key={project.id} value={project.id}>
                          {project.client} - {project.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="new-task-title">Task title</label>
                    <input
                      id="new-task-title"
                      value={newTaskTitle}
                      onChange={(e) => setNewTaskTitle(e.target.value)}
                      maxLength={200}
                      required
                      disabled={creatingTask}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="new-task-due-date">Due date</label>
                    <input
                      id="new-task-due-date"
                      type="date"
                      value={newTaskDueDate}
                      onChange={(e) => setNewTaskDueDate(e.target.value)}
                      required
                      disabled={creatingTask}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="new-task-owner">Owner (optional)</label>
                    <select
                      id="new-task-owner"
                      className="select"
                      value={newTaskOwner}
                      onChange={(e) => setNewTaskOwner(e.target.value)}
                      disabled={creatingTask || optionsLoading}
                    >
                      <option value="">Unassigned</option>
                      {teamMembers.filter((member) => member.is_active).map((member) => (
                        <option key={member.id} value={member.name}>
                          {member.name} ({member.email})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="new-task-status">Status</label>
                    <select
                      id="new-task-status"
                      className="select"
                      value={newTaskStatus}
                      onChange={(e) => {
                        const value = e.target.value;
                        if (isTaskStatus(value)) {
                          setNewTaskStatus(value);
                        }
                      }}
                      disabled={creatingTask}
                    >
                      <option value="todo">To do</option>
                      <option value="in_progress">In progress</option>
                      <option value="qa">QA</option>
                      <option value="done">Done</option>
                    </select>
                  </div>
                  {createTaskError && (
                    <div className="status-box status-error" role="alert">
                      {createTaskError}
                    </div>
                  )}
                  <button
                    type="submit"
                    className="button"
                    disabled={creatingTask || optionsLoading || taskProjectOptions.length === 0}
                  >
                    {creatingTask ? "Saving..." : "Create task"}
                  </button>
                </form>
              </section>
            </div>

            <section className="create-panel">
              <h2>Projects</h2>
              {optionsLoading && <div className="status-box">Loading projects...</div>}
              {!optionsLoading && taskProjectOptions.length === 0 && (
                <div className="status-box empty-state">
                  <strong>No projects for this client.</strong>
                  <span>Create a project to start adding tasks.</span>
                </div>
              )}
              {!optionsLoading && taskProjectOptions.length > 0 && (
                <ul className="project-list">
                  {taskProjectOptions.map((project) => (
                    <li key={project.id}>
                      <span>
                        <strong>{project.name}</strong>
                        {!selectedClient && <span className="meta"> · {project.client}</span>}
                      </span>
                      <button
                        type="button"
                        className="button button-danger button-small"
                        onClick={() =>
                          openDeleteDialog({
                            kind: "project",
                            id: project.id,
                            label: project.name,
                            context: `Client: ${project.client}. The project and all its tasks will be removed.`,
                          })
                        }
                      >
                        Delete project
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

          </div>
        )}

        {currentUser && currentUser.role !== "admin" && screen === "my-tasks" && (
          <div>
            <div className="toolbar">
              <div className="toolbar-group" role="group" aria-label="Task due filter">
                {(
                  [
                    ["all", "All"],
                    ["overdue", "Overdue"],
                    ["this_week", "Due this week"],
                  ] as const
                ).map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    className={`button button-secondary ${dueFilter === value ? "button-active" : ""}`}
                    aria-pressed={dueFilter === value}
                    onClick={() => setDueFilter(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {renderTaskViewToggle()}
            </div>
            {renderTaskResults(false)}
          </div>
        )}

        {canReview && screen === "review" && (
          <div>
            {currentUser?.role === "admin" && (
              <div className="toolbar">
                <div className="toolbar-group client-filter-group">
                  <label htmlFor="review-team-select" className="toolbar-label">
                    Team:
                  </label>
                  <select
                    id="review-team-select"
                    className="select"
                    value={selectedTeam}
                    onChange={(e) => setSelectedTeam(e.target.value)}
                  >
                    <option value="">All teams</option>
                    {teams.map((team) => (
                      <option key={team.id} value={team.name}>
                        {team.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}
            {statusUpdateError && (
              <div className="status-box status-error" role="alert">
                {statusUpdateError}
              </div>
            )}
            {reviewLoading && (
              <div className="status-box loading-box" role="status" aria-live="polite">
                <span className="loading-indicator" aria-hidden="true" />
                Loading review queue...
              </div>
            )}
            {!reviewLoading && reviewError && (
              <div className="status-box status-error" role="alert">
                {reviewError}{" "}
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() =>
                    void loadReviewQueue(currentUser?.role === "admin" ? selectedTeam : "")
                  }
                >
                  Retry
                </button>
              </div>
            )}
            {!reviewLoading && !reviewError && reviewData && (
              <>
                <p className="meta task-summary">
                  <strong>{reviewData.total}</strong>{" "}
                  {reviewData.total === 1 ? "task" : "tasks"} waiting for your review
                </p>
                {reviewData.items.length === 0 ? (
                  <div className="status-box empty-state">
                    <strong>No tasks waiting for your review.</strong>
                    <span>Tasks sent to QA will appear here for approval or feedback.</span>
                  </div>
                ) : (
                  <>
                    <p className="table-scroll-hint">
                      On narrow screens, scroll the table sideways to see all columns.
                    </p>
                    <div
                      className="table-wrap"
                      role="region"
                      aria-label="Scrollable review queue table"
                      tabIndex={0}
                    >
                      <table className="task-table">
                        <caption className="sr-only">Tasks waiting for QA review</caption>
                        <thead>
                          <tr>
                            <th>Client</th>
                            <th>Project</th>
                            <th>Task</th>
                            {currentUser?.role === "admin" && <th>Team</th>}
                            <th>Owner</th>
                            <th>Due</th>
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {reviewData.items.map((task) => {
                            const isOverdue = task.due_date < reviewData.today;
                            const canApprove = task.allowed_statuses.includes("done");
                            const canSendBack = task.allowed_statuses.includes("in_progress");
                            return (
                              <tr key={task.id}>
                                <td>{task.client}</td>
                                <td>{task.project}</td>
                                <td>{task.title}</td>
                                {currentUser?.role === "admin" && <td>{task.team ?? "—"}</td>}
                                <td>{task.owner ?? "Unassigned"}</td>
                                <td className={isOverdue ? "overdue-date due-cell" : "due-date due-cell"}>
                                  {isOverdue && <span className="overdue-label">Overdue</span>}
                                  {task.due_date}
                                </td>
                                <td>
                                  <div className="review-actions">
                                    {canApprove && (
                                      <button
                                        type="button"
                                        className="button button-small"
                                        disabled={savingStatusTaskId !== null}
                                        onClick={() => void handleTaskStatusChange(task.id, "done")}
                                      >
                                        {savingStatusTaskId === task.id ? "Saving..." : "Approve"}
                                      </button>
                                    )}
                                    {canSendBack && (
                                      <button
                                        type="button"
                                        className="button button-secondary button-small"
                                        disabled={savingStatusTaskId !== null}
                                        onClick={() =>
                                          void handleTaskStatusChange(task.id, "in_progress")
                                        }
                                      >
                                        Send back
                                      </button>
                                    )}
                                  </div>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}
              </>
            )}
          </div>
        )}

        {screen === "connect-mcp" && (
          <div className="team-screen">
            <section className="create-panel">
              <h2>Remote MCP server URL</h2>
              <div className="mcp-key-display">
                <span>{MCP_SERVER_URL}</span>
                <button
                  type="button"
                  className="button button-secondary button-small"
                  onClick={() => void handleCopy(MCP_SERVER_URL, "url")}
                >
                  {copiedLabel === "url" ? "Copied" : "Copy URL"}
                </button>
              </div>
            </section>

            <section className="create-panel">
              <h2>Personal MCP key</h2>
              <p className="meta">
                Your key uses your own role and team permissions ({currentUser ? ROLE_LABELS[currentUser.role] : ""}
                {currentUser?.team ? ` · ${currentUser.team}` : ""}). It is shown only once when
                generated. Never share it or commit it to Git.
              </p>

              {mcpKeyLoading && (
                <div className="status-box loading-box" role="status" aria-live="polite">
                  <span className="loading-indicator" aria-hidden="true" />
                  Loading key status...
                </div>
              )}

              {mcpKeyError && (
                <div className="status-box status-error" role="alert">
                  {mcpKeyError}{" "}
                  <button
                    type="button"
                    className="button button-secondary button-small"
                    onClick={() => void loadMcpKeyStatus()}
                  >
                    Retry
                  </button>
                </div>
              )}

              {newlyIssuedKey && (
                <div className="status-box status-warn" role="status">
                  <strong>Copy this key now — it will not be shown again.</strong>
                  <div className="mcp-key-display" style={{ width: "100%" }}>
                    <span>{newlyIssuedKey}</span>
                    <button
                      type="button"
                      className="button button-small"
                      onClick={() => void handleCopy(newlyIssuedKey, "key")}
                    >
                      {copiedLabel === "key" ? "Copied" : "Copy key"}
                    </button>
                  </div>
                </div>
              )}

              {!mcpKeyLoading && mcpKeyStatus && (
                <div className="form-stack">
                  {mcpKeyStatus.has_key ? (
                    <>
                      <p className="meta">
                        Active key prefix: <strong>{mcpKeyStatus.key_prefix}…</strong>
                        {mcpKeyStatus.created_at
                          ? ` · Created: ${new Date(mcpKeyStatus.created_at).toLocaleString()}`
                          : ""}
                        {mcpKeyStatus.last_used_at
                          ? ` · Last used: ${new Date(mcpKeyStatus.last_used_at).toLocaleString()}`
                          : " · Never used yet"}
                      </p>
                      <p className="meta">
                        Regenerating immediately revokes your previous key. Revoking immediately
                        disconnects Claude.
                      </p>
                      <div className="mcp-actions">
                        <button
                          type="button"
                          className="button"
                          disabled={mcpKeySaving}
                          onClick={() => void handleGenerateMcpKey()}
                        >
                          {mcpKeySaving ? "Working..." : "Regenerate key"}
                        </button>
                        <button
                          type="button"
                          className="button button-danger"
                          disabled={mcpKeySaving}
                          onClick={() => void handleRevokeMcpKey()}
                        >
                          Revoke key
                        </button>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="status-box empty-state">
                        <strong>No active personal MCP key.</strong>
                        <span>Generate a key to connect Claude Desktop with your account.</span>
                      </div>
                      <div className="mcp-actions">
                        <button
                          type="button"
                          className="button"
                          disabled={mcpKeySaving}
                          onClick={() => void handleGenerateMcpKey()}
                        >
                          {mcpKeySaving ? "Generating..." : "Generate key"}
                        </button>
                      </div>
                    </>
                  )}
                </div>
              )}
            </section>

            <section className="create-panel">
              <h2>Option 1: Claude custom connector (recommended)</h2>
              <ol>
                <li>Open Claude Desktop → Settings → Connectors → Add custom connector.</li>
                <li>Paste the server URL above: <strong>{MCP_SERVER_URL}</strong>.</li>
                <li>
                  Under Authentication / Request headers, select <strong>API key</strong> or add a
                  custom header named <strong>Authorization</strong> with value{" "}
                  <code>Bearer YOUR_PERSONAL_KEY</code>.
                </li>
                <li>Save and restart Claude Desktop if prompted.</li>
              </ol>
            </section>

            <section className="create-panel">
              <h2>Option 2: Windows fallback (<code>claude_desktop_config.json</code>)</h2>
              <p className="meta">
                If your Claude plan or client needs <code>mcp-remote</code>, add this to{" "}
                <code>%APPDATA%\Claude\claude_desktop_config.json</code> (keep no space around the
                colon in <code>Authorization:${"{AUTH_HEADER}"}</code>):
              </p>
              <pre className="code-block">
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
            </section>
          </div>
        )}

        {currentUser?.role === "admin" && screen === "team" && (
          <div className="team-screen">
            <section className="create-panel">
              <h2>Add team member</h2>
              <form className="form-stack" onSubmit={(event) => void handleCreateTeamMember(event)}>
                <div className="field">
                  <label htmlFor="new-member-name">Name</label>
                  <input
                    id="new-member-name"
                    value={newMemberName}
                    onChange={(event) => setNewMemberName(event.target.value)}
                    maxLength={200}
                    required
                    disabled={creatingMember}
                  />
                </div>
                <div className="field">
                  <label htmlFor="new-member-email">Email</label>
                  <input
                    id="new-member-email"
                    type="email"
                    autoComplete="email"
                    value={newMemberEmail}
                    onChange={(event) => setNewMemberEmail(event.target.value)}
                    required
                    disabled={creatingMember}
                  />
                </div>
                <div className="field">
                  <label htmlFor="new-member-password">Temporary password</label>
                  <input
                    id="new-member-password"
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    value={newMemberPassword}
                    onChange={(event) => setNewMemberPassword(event.target.value)}
                    required
                    disabled={creatingMember}
                  />
                  <span className="meta">At least 8 characters.</span>
                </div>
                <div className="field">
                  <label htmlFor="new-member-role">Role</label>
                  <select
                    id="new-member-role"
                    className="select"
                    value={newMemberRole}
                    onChange={(event) => {
                      const value = event.target.value;
                      if (isUserRole(value)) {
                        setNewMemberRole(value);
                        if (value === "admin") setNewMemberTeamId("");
                      }
                    }}
                    disabled={creatingMember}
                  >
                    {ROLE_OPTIONS.map((role) => (
                      <option key={role} value={role}>
                        {ROLE_LABELS[role]}
                      </option>
                    ))}
                  </select>
                </div>
                {newMemberRole !== "admin" && (
                  <div className="field">
                    <label htmlFor="new-member-team">Team</label>
                    <select
                      id="new-member-team"
                      className="select"
                      value={newMemberTeamId}
                      onChange={(event) => setNewMemberTeamId(event.target.value)}
                      required
                      disabled={creatingMember}
                    >
                      <option value="">Choose a team</option>
                      {teams.map((team) => (
                        <option key={team.id} value={team.id}>
                          {team.name}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                {createMemberError && (
                  <div className="status-box status-error" role="alert">
                    {createMemberError}
                  </div>
                )}
                <button type="submit" className="button" disabled={creatingMember}>
                  {creatingMember ? "Adding..." : "Add member"}
                </button>
              </form>
            </section>

            {teamMembersLoading && (
              <div className="status-box loading-box" role="status" aria-live="polite">
                <span className="loading-indicator" aria-hidden="true" />
                Loading team members...
              </div>
            )}
            {!teamMembersLoading && teamMembersError && (
              <div className="status-box status-error" role="alert">
                {teamMembersError}{" "}
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => void loadTeamMembers()}
                >
                  Retry
                </button>
              </div>
            )}
            {!teamMembersLoading && !teamMembersError && teamMembers.length === 0 && (
              <div className="status-box empty-state">
                <strong>No team members found.</strong>
                <span>Add a team member to assign tasks.</span>
              </div>
            )}
            {!teamMembersLoading && !teamMembersError && teamMembers.length > 0 && (
              <>
                <p className="table-scroll-hint">
                  On narrow screens, scroll the table sideways to see all columns.
                </p>
                <div
                  className="table-wrap"
                  role="region"
                  aria-label="Scrollable team member table"
                  tabIndex={0}
                >
                  <table className="task-table team-table">
                    <caption className="sr-only">Team members and account status</caption>
                    <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Team</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {teamMembers.map((member) => (
                      <tr key={member.id}>
                        <td>{member.name}</td>
                        <td>{member.email}</td>
                        <td>
                          {member.role === "admin" ? (
                            ROLE_LABELS.admin
                          ) : (
                            <select
                              className="select inline-select"
                              aria-label={`Change role for ${member.name}`}
                              value={member.role}
                              disabled={updatingMemberId === member.id}
                              onChange={(event) => {
                                const value = event.target.value;
                                if (isUserRole(value)) {
                                  void handleTeamMemberRoleChange(member, value);
                                }
                              }}
                            >
                              {ROLE_OPTIONS.map((role) => (
                                <option key={role} value={role}>
                                  {ROLE_LABELS[role]}
                                </option>
                              ))}
                            </select>
                          )}
                        </td>
                        <td>
                          {member.role === "admin" ? (
                            <span className="meta">No team</span>
                          ) : (
                            <select
                              className="select inline-select"
                              aria-label={`Change team for ${member.name}`}
                              value={member.team_id ?? ""}
                              disabled={updatingMemberId === member.id}
                              onChange={(event) => {
                                const nextTeamId = Number(event.target.value);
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
                            </select>
                          )}
                        </td>
                        <td>
                          <span
                            className={`member-status ${
                              member.is_active ? "member-status-active" : "member-status-inactive"
                            }`}
                          >
                            {member.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td>
                          {member.role === "admin" ? (
                            <span className="meta">Admin account</span>
                          ) : (
                            <button
                              type="button"
                              className="button button-secondary button-small"
                              disabled={updatingMemberId === member.id}
                              onClick={() => void handleTeamMemberActiveChange(member)}
                            >
                              {updatingMemberId === member.id
                                ? "Saving..."
                                : member.is_active
                                  ? "Deactivate"
                                  : "Reactivate"}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        )}
          </section>
        </div>
      </main>

      {deleteTarget && (
        <div className="dialog-backdrop">
          <section
            className="delete-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-dialog-title"
            aria-describedby="delete-dialog-context"
            onKeyDown={handleDeleteDialogKeyDown}
          >
            <h2 id="delete-dialog-title">
              {deleteTarget.counts ? "Confirm permanent deletion" : `Delete ${deleteTarget.kind}?`}
            </h2>
            <p>
              <strong>{deleteTarget.label}</strong>
            </p>
            <p id="delete-dialog-context">{deleteTarget.context}</p>
            {deleteTarget.counts && (
              <ul>
                {deleteTarget.counts.projects !== undefined && (
                  <li>{deleteTarget.counts.projects} project(s)</li>
                )}
                <li>{deleteTarget.counts.tasks} task(s)</li>
              </ul>
            )}
            {(deleteTarget.kind === "client" || deleteTarget.kind === "project") &&
              !deleteTarget.counts && (
                <p className="meta">
                  You will review the exact child counts before any records with contents are
                  deleted.
                </p>
              )}
            {deleteError && (
              <div className="status-box status-error" role="alert">
                {deleteError}
              </div>
            )}
            <div className="dialog-actions">
              <button
                ref={deleteDialogCancelRef}
                type="button"
                className="button button-secondary"
                disabled={deleting}
                onClick={closeDeleteDialog}
              >
                Cancel
              </button>
              <button
                type="button"
                className="button button-danger"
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
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
