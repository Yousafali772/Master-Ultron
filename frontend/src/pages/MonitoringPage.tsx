import React, { useEffect, useState } from "react";
import { ShieldAlert, Globe, Play, Check, X } from "lucide-react";
import { apiFetch } from "../api/client";
import type { ApprovalItem } from "../types";

export const MonitoringPage: React.FC = () => {
  const [targets, setTargets] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [audit, setAudit] = useState<any[]>([]);
  const [newName, setNewName] = useState("");
  const [newUrl, setNewUrl] = useState("");
  const [inspectUrl, setInspectUrl] = useState("");
  const [inspectRes, setInspectRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    loadAll();
  }, []);

  async function loadAll() {
    const [t, a, ap, au] = await Promise.all([
      apiFetch("/api/monitoring/targets"),
      apiFetch("/api/monitoring/alerts"),
      apiFetch("/api/approvals"),
      apiFetch("/api/monitoring/audit?limit=25"),
    ]);
    setTargets(t.targets || []);
    setAlerts(a.alerts || []);
    setApprovals(ap.approvals || []);
    setAudit(au.logs || []);
  }

  async function addTarget(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim() || !newUrl.trim()) return;
    await apiFetch("/api/monitoring/targets", {
      method: "POST",
      body: JSON.stringify({ name: newName, url: newUrl, target_type: "seo", interval_minutes: 15 }),
    });
    setNewName("");
    setNewUrl("");
    loadAll();
  }

  async function runMonitorNow() {
    setBusy(true);
    try {
      await apiFetch("/api/monitoring/run-now", { method: "POST" });
      await loadAll();
    } finally {
      setBusy(false);
    }
  }

  async function inspectSite(e: React.FormEvent) {
    e.preventDefault();
    if (!inspectUrl.trim()) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/api/monitoring/inspect?url=${encodeURIComponent(inspectUrl)}&check_links=true`, {
        method: "POST",
      });
      setInspectRes(res);
    } finally {
      setBusy(false);
    }
  }

  async function decideApproval(id: number, decision: "approve" | "reject") {
    await apiFetch(`/api/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    loadAll();
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Instant Website & SEO Inspector */}
      <form className="glass-card" style={{ padding: 18 }} onSubmit={inspectSite}>
        <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <Globe size={18} color="#22d3ee" /> Instant Website Health, SSL &amp; Technical SEO Audit
        </h3>
        <div style={{ display: "flex", gap: 10 }}>
          <input className="input" placeholder="https://example.com" value={inspectUrl} onChange={(e) => setInspectUrl(e.target.value)} />
          <button className="btn btn-primary" type="submit" disabled={busy}>Inspect Now</button>
        </div>
        {inspectRes && (
          <pre className="mono" style={{ marginTop: 12, fontSize: 12, whiteSpace: "pre-wrap", color: "#cbd5e1", background: "rgba(3,7,18,0.7)", padding: 12, borderRadius: 10 }}>
            {JSON.stringify(inspectRes, null, 2)}
          </pre>
        )}
      </form>

      {/* Scheduled Monitor Targets */}
      <div className="glass-card" style={{ padding: 18 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10, marginBottom: 12 }}>
          <h3 style={{ margin: 0 }}>Background Monitor Targets ({targets.length})</h3>
          <button className="btn" onClick={runMonitorNow} disabled={busy}>
            <Play size={14} /> Run All Checks Now
          </button>
        </div>
        <form onSubmit={addTarget} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
          <input className="input" style={{ maxWidth: 220 }} placeholder="Label (e.g. Marblous)" value={newName} onChange={(e) => setNewName(e.target.value)} />
          <input className="input" style={{ flex: 1 }} placeholder="https://marblous.pk" value={newUrl} onChange={(e) => setNewUrl(e.target.value)} />
          <button className="btn btn-primary" type="submit">Add Monitor</button>
        </form>
        {targets.map((t) => (
          <div key={t.id} style={{ display: "flex", justifyContent: "space-between", padding: "8px 10px", borderRadius: 8, background: "rgba(15,23,42,0.65)", marginBottom: 6 }}>
            <div>
              <strong>{t.name}</strong> ({t.url})
              <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>
                Code: {t.last_http_code ?? "-"} • Latency: {t.last_latency_ms ?? "-"} ms {t.last_error ? `• ${t.last_error}` : ""}
              </div>
            </div>
            <span className={`badge ${t.last_status === "healthy" ? "badge-ok" : t.last_status === "down" ? "badge-err" : "badge-dim"}`}>{t.last_status}</span>
          </div>
        ))}
      </div>

      {/* Boss Approval Queue */}
      <div className="glass-card" style={{ padding: 18 }}>
        <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <ShieldAlert size={18} color="#f59e0b" /> Security &amp; Execution Approval Queue
        </h3>
        {approvals.length === 0 ? (
          <div style={{ color: "#94a3b8", fontSize: 13 }}>No pending or past approval requests.</div>
        ) : (
          approvals.map((a) => (
            <div key={a.id} style={{ padding: 12, borderRadius: 10, background: "rgba(15,23,42,0.7)", marginBottom: 8 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <strong>[{a.action_type}] {a.title}</strong>
                <span className={`badge ${a.status === "pending" ? "badge-warn" : a.status === "executed" ? "badge-ok" : "badge-dim"}`}>{a.status}</span>
              </div>
              <p style={{ margin: "6px 0", fontSize: 13, color: "#cbd5e1" }}>{a.summary}</p>
              {a.status === "pending" && (
                <div style={{ display: "flex", gap: 8 }}>
                  <button className="btn btn-success" onClick={() => decideApproval(a.id, "approve")}><Check size={14} /> Approve &amp; Execute</button>
                  <button className="btn btn-danger" onClick={() => decideApproval(a.id, "reject")}><X size={14} /> Reject</button>
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Alerts & Audit Log */}
      <div className="grid-2">
        <div className="glass-card" style={{ padding: 16 }}>
          <h3 style={{ marginTop: 0 }}>Alerts ({alerts.length})</h3>
          {alerts.map((al) => (
            <div key={al.id} style={{ padding: "8px 0", borderBottom: "1px solid rgba(148,163,184,0.12)", fontSize: 13 }}>
              <span className={`badge ${al.severity === "critical" ? "badge-err" : "badge-warn"}`}>{al.severity}</span>{" "}
              <strong>{al.title}</strong> — {al.message}
            </div>
          ))}
        </div>
        <div className="glass-card" style={{ padding: 16 }}>
          <h3 style={{ marginTop: 0 }}>Security Audit Trail</h3>
          {audit.map((l) => (
            <div key={l.id} className="mono" style={{ padding: "6px 0", borderBottom: "1px solid rgba(148,163,184,0.12)", fontSize: 11.5, color: "#cbd5e1" }}>
              {l.action} • {l.resource} • [{l.status}]
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
