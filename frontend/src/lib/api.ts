export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_STORAGE_KEY = "pt_access_token";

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
}

export interface TaskItem {
  id: number;
  title: string;
  status: "todo" | "in_progress" | "done";
  due_date: string;
  client: string;
  project: string;
  owner: string | null;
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

async function readErrorDetail(response: Response, fallback: string): Promise<string> {
  try {
    const data = (await response.json()) as {
      detail?: string | { loc?: string[]; msg?: string }[];
    };
    if (typeof data.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data.detail)) {
      const messages = data.detail.map((error) => {
        const field = error.loc?.filter((part) => part !== "body").join(".");
        const message = error.msg || "Invalid value";
        return field ? `${field}: ${message}` : message;
      });
      if (messages.length > 0) return messages.join("; ");
    }
  } catch {
    // Ignore non-JSON error bodies
  }
  return fallback;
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
    throw new UnauthorizedError();
  }

  if (!response.ok) {
    const message = await readErrorDetail(response, `${fallbackError} (${response.status})`);
    throw new Error(message);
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
    const message = await readErrorDetail(response, `Sign in failed (${response.status})`);
    throw new Error(message);
  }

  const data = (await response.json()) as LoginResponse;
  setStoredToken(data.access_token);
  return data;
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

export async function fetchTeamMembers(): Promise<TeamMemberItem[]> {
  return authFetch<TeamMemberItem[]>("/team-members", "Failed to load team members");
}

export async function createTask(input: {
  project_id: number;
  title: string;
  due_date: string;
  owner: string | null;
  status: TaskItem["status"];
}): Promise<TaskItem> {
  return authFetch<TaskItem>("/tasks", "Failed to create task", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
}

export async function fetchTasks(params: {
  client?: string;
  due?: DueFilter;
}): Promise<TaskListResponse> {
  const search = new URLSearchParams();
  search.set("limit", "200");
  if (params.client) {
    search.set("client", params.client);
  }
  if (params.due && params.due !== "all") {
    search.set("due", params.due);
  }
  return authFetch<TaskListResponse>(`/tasks?${search.toString()}`, "Failed to load tasks");
}
