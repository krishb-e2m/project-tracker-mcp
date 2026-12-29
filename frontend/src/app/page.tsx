"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  clearStoredToken,
  ClientItem,
  createClient,
  createProject,
  createTask,
  DueFilter,
  fetchClients,
  fetchProjects,
  fetchTasks,
  fetchTeamMembers,
  getStoredToken,
  login,
  ProjectItem,
  TeamMemberItem,
  TaskListResponse,
  UnauthorizedError,
} from "@/lib/api";

type Screen = "clients" | "board";

const STATUS_LABELS: Record<string, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

export default function HomePage() {
  const [authenticated, setAuthenticated] = useState<boolean>(false);
  const [checkingSession, setCheckingSession] = useState<boolean>(true);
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
  const [dueFilter, setDueFilter] = useState<DueFilter>("all");
  const [taskData, setTaskData] = useState<TaskListResponse | null>(null);
  const [tasksLoading, setTasksLoading] = useState<boolean>(false);
  const [tasksError, setTasksError] = useState<string | null>(null);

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
  const [newTaskStatus, setNewTaskStatus] = useState<"todo" | "in_progress" | "done">("todo");
  const [creatingTask, setCreatingTask] = useState<boolean>(false);
  const [createTaskError, setCreateTaskError] = useState<string | null>(null);

  const handleUnauthorized = useCallback((message: string) => {
    clearStoredToken();
    setAuthenticated(false);
    setClients([]);
    setTaskData(null);
    setLoginError(message);
  }, []);

  const loadClients = useCallback(async () => {
    setClientsLoading(true);
    setClientsError(null);
    try {
      const list = await fetchClients();
      setClients(list);
      setAuthenticated(true);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        handleUnauthorized(err.message);
      } else {
        setClientsError(err instanceof Error ? err.message : "Failed to load clients");
      }
    } finally {
      setClientsLoading(false);
      setCheckingSession(false);
    }
  }, [handleUnauthorized]);

  const loadTasks = useCallback(
    async (clientName: string, due: DueFilter) => {
      setTasksLoading(true);
      setTasksError(null);
      try {
        const data = await fetchTasks({
          client: clientName || undefined,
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

  const loadBoardOptions = useCallback(async () => {
    setOptionsLoading(true);
    setOptionsError(null);
    try {
      const [projectList, memberList] = await Promise.all([fetchProjects(), fetchTeamMembers()]);
      setProjects(projectList);
      setTeamMembers(memberList);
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

  useEffect(() => {
    const token = getStoredToken();
    const check = token
      ? fetchClients().then((list) => {
          setClients(list);
          setAuthenticated(true);
          setClientsError(null);
        })
      : Promise.resolve();

    check
      .catch((err) => {
        if (err instanceof UnauthorizedError) {
          handleUnauthorized(err.message);
        } else {
          setAuthenticated(true);
          setClientsError(err instanceof Error ? err.message : "Failed to load clients");
        }
      })
      .finally(() => {
        setCheckingSession(false);
      });
  }, [handleUnauthorized]);

  useEffect(() => {
    if (!authenticated || screen !== "board") return;
    const run = Promise.resolve().then(() => loadTasks(selectedClient, dueFilter));
    void run;
  }, [authenticated, screen, selectedClient, dueFilter, loadTasks]);

  useEffect(() => {
    if (!authenticated || screen !== "board") return;
    const run = Promise.resolve().then(() => loadBoardOptions());
    void run;
  }, [authenticated, screen, loadBoardOptions]);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setLoginError(null);
    try {
      await login(email, password);
      setPassword("");
      setAuthenticated(true);
      setScreen("clients");
      await loadClients();
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    clearStoredToken();
    setAuthenticated(false);
    setClients([]);
    setTaskData(null);
    setSelectedClient("");
    setDueFilter("all");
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
      await Promise.all([loadBoardOptions(), loadTasks(selectedClient, dueFilter)]);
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
      await loadTasks(selectedClient, dueFilter);
    } catch (err) {
      setCreateTaskError(err instanceof Error ? err.message : "Failed to create task");
    } finally {
      setCreatingTask(false);
    }
  }

  const taskProjectOptions = projects.filter(
    (project) => !selectedClient || project.client === selectedClient
  );

  if (checkingSession) {
    return (
      <main className="container container-narrow">
        <section className="card">
          <h1>Project Tracker</h1>
          <div className="status-box">Checking session...</div>
        </section>
      </main>
    );
  }

  if (!authenticated) {
    return (
      <main className="container container-narrow">
        <section className="card">
          <h1>Project Tracker</h1>
          <p className="subtitle">Sign in with your team member account.</p>

          {loginError && (
            <div className="status-box status-error" role="alert">
              {loginError}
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
    <main className="container">
      <section className="card">
        <div className="header-row">
          <div>
            <h1>Project Tracker</h1>
            <p className="subtitle">Clients and task board</p>
          </div>

          <div className="nav-row">
            <button
              type="button"
              className={`button button-secondary ${screen === "clients" ? "button-active" : ""}`}
              onClick={() => setScreen("clients")}
            >
              Clients
            </button>
            <button
              type="button"
              className={`button button-secondary ${screen === "board" ? "button-active" : ""}`}
              onClick={() => openBoard(selectedClient)}
            >
              Board
            </button>
            <button
              type="button"
              className="button button-secondary"
              onClick={handleLogout}
            >
              Log out
            </button>
          </div>
        </div>

        {screen === "clients" && (
          <div>
            <div className="toolbar">
              <h2>Clients</h2>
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

            {clientsLoading && <div className="status-box">Loading clients...</div>}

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
              <div className="status-box">No clients found.</div>
            )}

            {!clientsLoading && !clientsError && clients.length > 0 && (
              <div className="client-grid">
                {clients.map((client) => (
                  <button
                    key={client.id}
                    type="button"
                    className="client-card"
                    onClick={() => openBoard(client.name)}
                  >
                    <strong>{client.name}</strong>
                    <span className="client-card-hint">Open board &rarr;</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {screen === "board" && (
          <div>
            <div className="toolbar">
              <div className="toolbar-group">
                <label htmlFor="client-select" className="subtitle" style={{ margin: 0 }}>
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
                    onClick={() => setDueFilter(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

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
                      {teamMembers.map((member) => (
                        <option key={member.id} value={member.name}>
                          {member.name}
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
                        if (value === "todo" || value === "in_progress" || value === "done") {
                          setNewTaskStatus(value);
                        }
                      }}
                      disabled={creatingTask}
                    >
                      <option value="todo">To do</option>
                      <option value="in_progress">In progress</option>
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

            {tasksLoading && <div className="status-box">Loading tasks...</div>}

            {!tasksLoading && tasksError && (
              <div className="status-box status-error" role="alert">
                {tasksError}
              </div>
            )}

            {!tasksLoading && !tasksError && taskData && (
              <>
                <p className="meta" style={{ marginTop: 0, marginBottom: "0.75rem" }}>
                  Total matching tasks: <strong>{taskData.total}</strong> &middot; Today (IST):{" "}
                  {taskData.today}
                </p>

                {taskData.truncated && (
                  <div className="status-box status-warn" role="status">
                    Showing the first {taskData.items.length} of {taskData.total} matching tasks
                    (limit 200). Filter by client or due date to narrow results.
                  </div>
                )}

                {taskData.items.length === 0 ? (
                  <div className="status-box">No tasks match the selected filters.</div>
                ) : (
                  <div className="table-wrap">
                    <table className="task-table">
                      <thead>
                        <tr>
                          <th>Client</th>
                          <th>Project</th>
                          <th>Task</th>
                          <th>Owner</th>
                          <th>Status</th>
                          <th>Due</th>
                        </tr>
                      </thead>
                      <tbody>
                        {taskData.items.map((task) => {
                          const isOverdue =
                            task.due_date < taskData.today && task.status !== "done";
                          return (
                            <tr key={task.id}>
                              <td>{task.client}</td>
                              <td>{task.project}</td>
                              <td>{task.title}</td>
                              <td>{task.owner ?? "Unassigned"}</td>
                              <td>
                                <span className={`badge badge-${task.status}`}>
                                  {STATUS_LABELS[task.status] ?? task.status}
                                </span>
                              </td>
                              <td className={isOverdue ? "overdue-date" : "due-date"}>
                                {task.due_date}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
