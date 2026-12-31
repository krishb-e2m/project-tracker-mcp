export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export const MCP_SERVER_URL =
  process.env.NEXT_PUBLIC_MCP_URL?.replace(/\/$/, "") || "http://localhost:8001/mcp";

const TOKEN_STORAGE_KEY = "pt_access_token";
export const UNAUTHORIZED_EVENT = "project-tracker:unauthorized";

export type UserRole =
  | "admin"
  | "ai_engineer"
  | "associate_ai_engineer"
  | "ai_intern";

export type TaskStatus = "todo" | "in_progress" | "qa" | "done";

export interface CurrentUser {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  team_id: number | null;
  team: string | null;
}

export interface McpKeyStatus {
  has_key: boolean;
  key_prefix: string | null;
  created_at: string | null;
  last_used_at: string | null;
}

export interface McpKeyIssued {
  key: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
}

export interface TeamItem {
  id: number;
  name: string;
  created_at: string;
}

export interface TeamMember {
  id: number;
  name: string;
  email: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  member: TeamMember;
}

export interface ClientItem {
  id: number;
  name: string;
  created_at: string;
}

export interface ProjectItem {
  id: number;
  client_id: number;
  client: string;
  name: string;
  created_at: string;
}

export interface TeamMemberItem {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  team_id: number | null;
  team: string | null;
  is_active: boolean;
}

export interface TaskItem {
  id: number;
  title: string;
  status: TaskStatus;
  due_date: string;
  client: string;
  project: string;
  owner: string | null;
  team: string | null;
  allowed_statuses: TaskStatus[];
}

export interface TaskStatusUpdateResponse {
  task_id: number;
  old_status: TaskStatus;
  new_status: TaskStatus;
  redirected_to_qa: boolean;
  message: string | null;
}

export interface TaskListResponse {
  items: TaskItem[];
  total: number;
  counts_per_client: Record<string, number>;
  truncated: boolean;
  today: string;
}

export type DueFilter = "all" | "overdue" | "this_week";

export class UnauthorizedError extends Error {
  constructor(message = "Session expired. Please sign in again.") {
    super(message);
    this.name = "UnauthorizedError";
  }
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly detail: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearStoredToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

async function readErrorDetail(
  response: Response,
  fallback: string
): Promise<{ message: string; detail: unknown }> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    const detail = data.detail;
    if (typeof data.detail === "string" && data.detail.trim()) {
      return { message: data.detail, detail };
    }
    if (Array.isArray(data.detail)) {
      const messages = data.detail.map((item) => {
        const error = item as { loc?: string[]; msg?: string };
        const field = error.loc?.filter((part) => part !== "body").join(".");
        const message = error.msg || "Invalid value";
        return field ? `${field}: ${message}` : message;
      });
      if (messages.length > 0) return { message: messages.join("; "), detail };
    }
    if (response.status === 403) {
      return { message: "You do not have permission to perform this action.", detail };
    }
    return { message: fallback, detail };
  } catch {
    return {
      message:
        response.status === 403
          ? "You do not have permission to perform this action."
          : fallback,
      detail: undefined,
    };
  }
}

async function authFetch<T>(
  path: string,
  fallbackError: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  if (!token) {
    throw new UnauthorizedError("Please sign in.");
  }

  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (response.status === 401) {
    clearStoredToken();
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    const { message, detail } = await readErrorDetail(
      response,
      `${fallbackError} (${response.status})`
    );
    throw new ApiError(message, response.status, detail);
  }

  return (await response.json()) as T;
}

export async function login(email: string, password: string): Promise<LoginResponse> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
    cache: "no-store",
  });

  if (!response.ok) {
    const { message } = await readErrorDetail(
      response,
      `Sign in failed (${response.status})`
    );
    throw new ApiError(message, response.status, undefined);
  }

  const data = (await response.json()) as LoginResponse;
  setStoredToken(data.access_token);
  return data;
}

export async function fetchCurrentUser(): Promise<CurrentUser> {
  return authFetch<CurrentUser>("/auth/me", "Failed to verify your account");
}

export async function fetchMcpKeyStatus(): Promise<McpKeyStatus> {
  return authFetch<McpKeyStatus>("/auth/mcp-key", "Failed to load MCP key status");
}

export async function generateMcpKey(): Promise<McpKeyIssued> {
  return authFetch<McpKeyIssued>("/auth/mcp-key", "Failed to generate MCP key", {
    method: "POST",
  });
}

export async function revokeMcpKey(): Promise<{ revoked: boolean }> {
  return authFetch<{ revoked: boolean }>("/auth/mcp-key", "Failed to revoke MCP key", {
    method: "DELETE",
  });
}

export async function fetchClients(): Promise<ClientItem[]> {
  return authFetch<ClientItem[]>("/clients", "Failed to load clients");
}

export async function createClient(name: string): Promise<ClientItem> {
  return authFetch<ClientItem>("/clients", "Failed to create client", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export async function fetchProjects(): Promise<ProjectItem[]> {
  return authFetch<ProjectItem[]>("/projects", "Failed to load projects");
}

export async function createProject(client: string, name: string): Promise<ProjectItem> {
  return authFetch<ProjectItem>("/projects", "Failed to create project", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ client, name }),
  });
}

export async function fetchTeams(): Promise<TeamItem[]> {
  return authFetch<TeamItem[]>("/teams", "Failed to load teams");
}

export async function fetchTeamMembers(): Promise<TeamMemberItem[]> {
  return authFetch<TeamMemberItem[]>("/team-members", "Failed to load team members");
}

export async function createTeamMember(input: {
  name: string;
  email: string;
  password: string;
  role: UserRole;
  team_id: number | null;
}): Promise<TeamMemberItem> {
  return authFetch<TeamMemberItem>("/team-members", "Failed to add team member", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function updateTeamMember(
  memberId: number,
  input: {
    is_active?: boolean;
    role?: UserRole;
    team_id?: number | null;
  }
): Promise<TeamMemberItem> {
  return authFetch<TeamMemberItem>(
    `/team-members/${memberId}`,
    "Failed to update team member",
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    }
  );
}

export async function createTask(input: {
  project_id: number;
  title: string;
  due_date: string;
  owner: string | null;
  status: TaskStatus;
}): Promise<TaskItem> {
  return authFetch<TaskItem>("/tasks", "Failed to create task", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function fetchTasks(params: {
  client?: string;
  team?: string;
  due?: DueFilter;
  pendingReview?: boolean;
}): Promise<TaskListResponse> {
  const search = new URLSearchParams();
  search.set("limit", "200");
  if (params.client) {
    search.set("client", params.client);
  }
  if (params.team) {
    search.set("team", params.team);
  }
  if (params.due && params.due !== "all") {
    search.set("due", params.due);
  }
  if (params.pendingReview) {
    search.set("pending_review", "true");
  }
  return authFetch<TaskListResponse>(`/tasks?${search.toString()}`, "Failed to load tasks");
}

export async function updateTaskStatus(
  taskId: number,
  status: TaskStatus
): Promise<TaskStatusUpdateResponse> {
  return authFetch<TaskStatusUpdateResponse>(
    `/tasks/${taskId}/status`,
    "Failed to update task status",
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }
  );
}

export async function updateTaskDueDate(taskId: number, dueDate: string): Promise<void> {
  await authFetch(`/tasks/${taskId}/due-date`, "Failed to update task due date", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ due_date: dueDate }),
  });
}

export async function updateTaskOwner(
  taskId: number,
  ownerId: number | null
): Promise<void> {
  await authFetch(`/tasks/${taskId}/owner`, "Failed to update task owner", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ owner_id: ownerId }),
  });
}

export async function deleteTask(taskId: number): Promise<void> {
  await authFetch(`/tasks/${taskId}?confirm=true`, "Failed to delete task", {
    method: "DELETE",
  });
}

export async function deleteProject(
  projectId: number,
  confirm: boolean
): Promise<void> {
  await authFetch(
    `/projects/${projectId}?confirm=${confirm}`,
    "Failed to delete project",
    { method: "DELETE" }
  );
}

export async function deleteClient(clientId: number, confirm: boolean): Promise<void> {
  await authFetch(
    `/clients/${clientId}?confirm=${confirm}`,
    "Failed to delete client",
    { method: "DELETE" }
  );
}
