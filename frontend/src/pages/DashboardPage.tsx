import React, { useEffect, useState } from "react";
import { RefreshCw, Sun, Volume2, AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { apiFetch } from "../api/client";

interface DashboardPageProps {
  onNavigate: (tab: string) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onNavigate }) => {
  const [data, setData] = useState<any>(null);
  const [briefing, setBriefing] = useState<any>(null);
  const [loadingBriefing, setLoadingBriefing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    loadOverview();
  }, []);

  async function loadOverview() {
    try {
      const res = await apiFetch("/api/dashboard/overview");
      setData(res);
      setError("");
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function generateBriefing() {
    setLoadingBriefing(true);
    try {
      const res = await apiFetch("/api/dashboard/briefing");
      setBriefing(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoadingBriefing(false);
    }
  }

  async function speakBriefing() {
    if (!briefing?.spoken_script) return;
    try {
      const blob = await apiFetch<Blob>("/api/voice/tts", {
        method: "POST",
        body: JSON.stringify({ text: briefing.spoken_script }),
      });
      const url = URL.createObjectURL(blob);
      new Audio(url).play();
    } catch {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.speak(new SpeechSynthesisUtterance(briefing.spoken_script));
      }
    }
  }

  if (!data) {
    return (
      <div className="glass-card" style={{ padding: 24 }}>
        {error ? <span style={{ color: "#fda4af" }}>{error}</span> : "Loading ULTRON Command Center..."}
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Top KPI Row */}
      <div className="grid-4">
        <div className="glass-card" style={{ padding: 16 }}>
          <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>TASKS.MD PENDING</div>
          <div style={{ fontSize: 28, fontWeight: 700, color: "#22d3ee", marginTop: 4 }}>{data.tasks.pending}</div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>{data.tasks.completed} completed</div>
        </div>
        <div className="glass-card" style={{ padding: 16 }}>
          <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>WEBRYVA LEADS / PROJECTS</div>
          <div style={{ fontSize: 28, fontWeight: 700, color: "#60a5fa", marginTop: 4 }}>
            {data.business.webrayva_leads} / {data.business.active_projects}
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>{data.business.webrayva_new_leads} new leads</div>
        </div>
        <div className="glass-card" style={{ padding: 16 }}>
          <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>ACTUAL NET PROFIT</div>
          <div style={{ fontSize: 28, fontWeight: 700, color: "#34d399", marginTop: 4 }}>
            PKR {Number(data.business.net_actual_profit || 0).toLocaleString()}
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>
            Pending invoices: PKR {Number(data.business.pending_invoices || 0).toLocaleString()}
          </div>
        </div>
        <div className="glass-card" style={{ padding: 16 }}>
          <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>ALERTS & APPROVALS</div>
          <div style={{ fontSize: 28, fontWeight: 700, color: data.monitoring.open_alerts > 0 ? "#fb7185" : "#a7f3d0", marginTop: 4 }}>
            {data.monitoring.open_alerts} / {data.monitoring.pending_approvals}
          </div>
          <div style={{ fontSize: 12, color: "#94a3b8" }}>
            Scheduler: {data.scheduler_active ? "ACTIVE" : "OFFLINE"}
          </div>
        </div>
      </div>

      {/* Daily Morning Briefing */}
      <div className="glass-card" style={{ padding: 18 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
              <Sun size={18} color="#f59e0b" /> Daily Morning Briefing
            </h3>
            <div style={{ fontSize: 12.5, color: "#94a3b8", marginTop: 4 }}>
              Real-time summary from tasks.md, WebRyva, Shopify, Dropshipping, Google, Meta, Weather &amp; Monitors.
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn btn-primary" onClick={generateBriefing} disabled={loadingBriefing}>
              <RefreshCw size={14} /> {loadingBriefing ? "Compiling..." : "Generate Briefing"}
            </button>
            {briefing && (
              <button className="btn" onClick={speakBriefing}>
                <Volume2 size={14} /> Speak Briefing
              </button>
            )}
          </div>
        </div>

        {briefing && (
          <div style={{ marginTop: 14, padding: 14, borderRadius: 10, background: "rgba(3, 8, 20, 0.7)", border: "1px solid rgba(34,211,238,0.2)" }}>
            <div className="mono" style={{ fontSize: 11, color: "#22d3ee", marginBottom: 6 }}>SPOKEN BRIEFING SCRIPT</div>
            <p style={{ margin: 0, lineHeight: 1.6, fontSize: 14 }}>{briefing.spoken_script}</p>
          </div>
        )}
      </div>

      {/* Pending Tasks + Connected Integrations */}
      <div className="grid-2">
        <div className="glass-card" style={{ padding: 18 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h3 style={{ margin: 0 }}>Priority Tasks (tasks.md)</h3>
            <button className="btn" onClick={() => onNavigate("tasks")}>Open Tasks</button>
          </div>
          {data.tasks.top_pending.length === 0 ? (
            <div style={{ color: "#94a3b8", fontSize: 13 }}>
              No pending tasks in <code>tasks.md</code> yet. Add tasks in the Tasks tab or directly in <code>tasks.md</code>.
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {data.tasks.top_pending.map((t: any) => (
                <div
                  key={t.id}
                  style={{
                    padding: "9px 12px",
                    borderRadius: 10,
                    background: "rgba(15, 23, 42, 0.65)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 8,
                  }}
                >
                  <div>
                    <div style={{ fontSize: 13.5 }}>{t.title}</div>
                    <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>{t.category}</div>
                  </div>
                  <span className={`badge ${t.priority === "high" ? "badge-err" : "badge-dim"}`}>{t.priority}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="glass-card" style={{ padding: 18 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h3 style={{ margin: 0 }}>API Integrations Status</h3>
            <button className="btn" onClick={() => onNavigate("settings")}>Configure APIs</button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8, maxHeight: 280, overflowY: "auto" }}>
            {data.integrations.map((integ: any) => (
              <div
                key={integ.name}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "8px 10px",
                  borderRadius: 8,
                  background: "rgba(15, 23, 42, 0.55)",
                }}
              >
                <span style={{ fontSize: 13 }}>{integ.display_name}</span>
                <span
                  className={`badge ${
                    integ.status === "connected"
                      ? "badge-ok"
                      : integ.status === "error"
                      ? "badge-err"
                      : integ.configured
                      ? "badge-warn"
                      : "badge-dim"
                  }`}
                >
                  {integ.status === "connected" ? <CheckCircle2 size={11} /> : integ.status === "error" ? <AlertTriangle size={11} /> : <Clock size={11} />}
                  {integ.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
