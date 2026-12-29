"use client";

import { useCallback, useEffect, useState } from "react";
import { API_BASE_URL, fetchHealth, HealthResponse } from "@/lib/api";

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err) {
      setHealth(null);
      setError(err instanceof Error ? err.message : "Failed to reach backend API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (!active) return;
        setHealth(data);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setHealth(null);
        setError(err instanceof Error ? err.message : "Failed to reach backend API");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="container">
      <section className="card">
        <h1>Project Tracker</h1>
        <p className="subtitle">
          Skeleton slice (S0): frontend connected to the FastAPI backend.
        </p>

        {loading && <div className="status-box">Checking backend health...</div>}

        {!loading && error && (
          <div className="status-box status-error" role="alert">
            Backend error: {error}
          </div>
        )}

        {!loading && !error && health && (
          <div className="status-box status-ok">
            Backend status: <strong>{health.status}</strong> ({health.service})
          </div>
        )}

        <button
          type="button"
          className="button"
          onClick={() => void checkHealth()}
          disabled={loading}
        >
          {loading ? "Checking..." : "Recheck /health"}
        </button>

        <p className="meta">API URL: {API_BASE_URL}</p>
      </section>
    </main>
  );
}
