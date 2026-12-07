import React, { useEffect, useState } from "react";
import {
  Activity,
  Bot,
  Briefcase,
  CheckSquare,
  LayoutDashboard,
  Menu,
  Settings,
  Brain,
  Shield,
  Lock,
} from "lucide-react";
import { apiFetch, setAuthToken } from "./api/client";
import { VoiceOrbHUD } from "./components/VoiceOrbHUD";
import { DashboardPage } from "./pages/DashboardPage";
import { TasksPage } from "./pages/TasksPage";
import { BusinessHubPage } from "./pages/BusinessHubPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { MemoryPage } from "./pages/MemoryPage";
import { SettingsPage } from "./pages/SettingsPage";

type NavPage = "voice" | "dashboard" | "tasks" | "business" | "monitoring" | "memory" | "settings";

export default function App() {
  const [page, setPage] = useState<NavPage>("voice");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [clock, setClock] = useState(new Date().toLocaleString());
  const [authRequired, setAuthRequired] = useState(false);
  const [password, setPassword] = useState("");
  const [authErr, setAuthErr] = useState("");

  useEffect(() => {
    const timer = setInterval(() => setClock(new Date().toLocaleString()), 1000);
    checkAuth();
    return () => clearInterval(timer);
  }, []);

  async function checkAuth() {
    try {
      const status = await apiFetch<{ auth_required: boolean }>("/api/auth/status");
      if (status.auth_required) {
        try {
          await apiFetch("/api/dashboard/overview");
          setAuthRequired(false);
        } catch (err: any) {
          if (err.message === "AUTH_REQUIRED") setAuthRequired(true);
        }
      }
    } catch {
      // ignore
    }
  }

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthErr("");
    try {
      const res = await apiFetch<{ access_token: string }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ password }),
      });
      setAuthToken(res.access_token);
      setAuthRequired(false);
    } catch (err: any) {
      setAuthErr(err.message);
    }
  }

  if (authRequired) {
    return (
      <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}>
        <form className="glass-card" style={{ width: "100%", maxWidth: 380, padding: 24 }} onSubmit={handleLogin}>
          <div className="mono" style={{ color: "#22d3ee", fontSize: 12, marginBottom: 6 }}>ULTRON SECURITY GATE</div>
          <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
            <Lock size={20} color="#22d3ee" /> Boss Authentication
          </h2>
          <input
            className="input"
            type="password"
            placeholder="Enter ADMIN_PASSWORD..."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {authErr && <div style={{ color: "#fda4af", fontSize: 12.5, marginTop: 8 }}>{authErr}</div>}
          <button type="submit" className="btn btn-primary" style={{ width: "100%", marginTop: 14 }}>
            Unlock ULTRON
          </button>
        </form>
      </div>
    );
  }

  const navItems: { id: NavPage; label: string; icon: React.ReactNode }[] = [
    { id: "voice", label: "Voice HUD", icon: <Bot size={17} /> },
    { id: "dashboard", label: "Command Center", icon: <LayoutDashboard size={17} /> },
    { id: "tasks", label: "Tasks (tasks.md)", icon: <CheckSquare size={17} /> },
    { id: "business", label: "Business Hub", icon: <Briefcase size={17} /> },
    { id: "monitoring", label: "Monitoring & Approvals", icon: <Shield size={17} /> },
    { id: "memory", label: "Memory", icon: <Brain size={17} /> },
    { id: "settings", label: "Settings & APIs", icon: <Settings size={17} /> },
  ];

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div style={{ padding: "8px 6px 16px", borderBottom: "1px solid rgba(34,211,238,0.18)" }}>
          <div className="mono" style={{ fontSize: 18, fontWeight: 800, color: "#22d3ee", letterSpacing: "0.08em" }}>
            ULTRON
          </div>
          <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>WEBRYVA AI COMMAND</div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 8 }}>
          {navItems.map((item) => (
            <button
              key={item.id}
              className={`btn ${page === item.id ? "btn-primary" : ""}`}
              style={{ justifyContent: "flex-start", width: "100%" }}
              onClick={() => {
                setPage(item.id);
                setSidebarOpen(false);
              }}
            >
              {item.icon} {item.label}
            </button>
          ))}
        </div>

        <div style={{ marginTop: "auto", padding: 10, borderRadius: 10, background: "rgba(15,23,42,0.65)", fontSize: 11.5 }} className="mono">
          <div style={{ color: "#34d399", display: "flex", alignItems: "center", gap: 6 }}>
            <Activity size={13} /> SYSTEM ONLINE
          </div>
          <div style={{ color: "#94a3b8", marginTop: 4 }}>{clock}</div>
        </div>
      </aside>

      <div className="main-area">
        <header
          style={{
            padding: "12px 18px",
            borderBottom: "1px solid rgba(34,211,238,0.18)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            background: "rgba(4, 9, 20, 0.72)",
            backdropFilter: "blur(8px)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <button className="btn" style={{ padding: 8 }} onClick={() => setSidebarOpen((o) => !o)}>
              <Menu size={17} />
            </button>
            <span className="mono" style={{ fontSize: 13, color: "#67e8f9" }}>
              ULTRON // {page.toUpperCase()}
            </span>
          </div>
          <span className="mono" style={{ fontSize: 12, color: "#94a3b8" }}>
            {clock}
          </span>
        </header>

        <main style={{ padding: 18, maxWidth: 1360, width: "100%", margin: "0 auto" }}>
          {page === "voice" && <VoiceOrbHUD onOpenSettings={() => setPage("settings")} />}
          {page === "dashboard" && <DashboardPage onNavigate={(t) => setPage(t as NavPage)} />}
          {page === "tasks" && <TasksPage />}
          {page === "business" && <BusinessHubPage />}
          {page === "monitoring" && <MonitoringPage />}
          {page === "memory" && <MemoryPage />}
          {page === "settings" && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}
