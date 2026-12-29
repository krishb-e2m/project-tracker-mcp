"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  API_BASE_URL,
  clearStoredToken,
  fetchTeamMembers,
  getStoredToken,
  login,
  TeamMember,
  UnauthorizedError,
} from "@/lib/api";

export default function HomePage() {
  const [authenticated, setAuthenticated] = useState<boolean>(false);
  const [checkingSession, setCheckingSession] = useState<boolean>(true);
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  const [members, setMembers] = useState<TeamMember[]>([]);
  const [loadingMembers, setLoadingMembers] = useState<boolean>(false);
  const [membersError, setMembersError] = useState<string | null>(null);

  const loadMembers = useCallback(async () => {
    setLoadingMembers(true);
    setMembersError(null);
    try {
      const data = await fetchTeamMembers();
      setMembers(data);
      setAuthenticated(true);
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        setAuthenticated(false);
        setMembers([]);
        setLoginError(err.message);
      } else {
        setMembersError(err instanceof Error ? err.message : "Failed to load team members");
      }
    } finally {
      setLoadingMembers(false);
      setCheckingSession(false);
    }
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    const check = token
      ? fetchTeamMembers().then((data) => {
          setMembers(data);
          setAuthenticated(true);
          setMembersError(null);
        })
      : Promise.resolve();

    check
      .catch((err) => {
        if (err instanceof UnauthorizedError) {
          setAuthenticated(false);
          setMembers([]);
          setLoginError(err.message);
        } else {
          setAuthenticated(true);
          setMembersError(err instanceof Error ? err.message : "Failed to load team members");
        }
      })
      .finally(() => {
        setCheckingSession(false);
      });
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setLoginError(null);
    try {
      await login(email, password);
      setPassword("");
      setAuthenticated(true);
      await loadMembers();
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    clearStoredToken();
    setAuthenticated(false);
    setMembers([]);
    setMembersError(null);
    setLoginError(null);
  }

  if (checkingSession) {
    return (
      <main className="container">
        <section className="card">
          <h1>Project Tracker</h1>
          <div className="status-box">Checking session...</div>
        </section>
      </main>
    );
  }

  if (!authenticated) {
    return (
      <main className="container">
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

          <p className="meta">API URL: {API_BASE_URL}</p>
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
            <p className="subtitle">Signed in. Task board comes in S3.</p>
          </div>
          <button
            type="button"
            className="button button-secondary"
            onClick={handleLogout}
          >
            Log out
          </button>
        </div>

        <h2>Team Members</h2>

        {loadingMembers && <div className="status-box">Loading team members...</div>}

        {!loadingMembers && membersError && (
          <div className="status-box status-error" role="alert">
            {membersError}
          </div>
        )}

        {!loadingMembers && !membersError && members.length === 0 && (
          <div className="status-box">No team members found.</div>
        )}

        {!loadingMembers && !membersError && members.length > 0 && (
          <ul className="member-list">
            {members.map((member) => (
              <li key={member.id} className="member-item">
                <strong>{member.name}</strong>
                <span className="member-email">{member.email}</span>
              </li>
            ))}
          </ul>
        )}

        <p className="meta">API URL: {API_BASE_URL}</p>
      </section>
    </main>
  );
}
