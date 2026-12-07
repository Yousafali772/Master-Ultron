import React, { useEffect, useState } from "react";
import { Save, PlugZap, Unplug, ExternalLink } from "lucide-react";
import { apiFetch } from "../api/client";
import type { IntegrationStatusItem, SettingItem } from "../types";

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<SettingItem[]>([]);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [integrations, setIntegrations] = useState<IntegrationStatusItem[]>([]);
  const [statusMsg, setStatusMsg] = useState("");
  const [testResults, setTestResults] = useState<Record<string, any>>({});

  useEffect(() => {
    loadAll();
  }, []);

  async function loadAll() {
    const [sRes, iRes] = await Promise.all([
      apiFetch<{ settings: SettingItem[] }>("/api/settings"),
      apiFetch<{ integrations: IntegrationStatusItem[] }>("/api/integrations/status"),
    ]);
    setSettings(sRes.settings || []);
    setIntegrations(iRes.integrations || []);
    const initialDraft: Record<string, string> = {};
    for (const s of sRes.settings || []) {
      initialDraft[s.key] = s.value || "";
    }
    setDraft(initialDraft);
  }

  async function saveAll() {
    setStatusMsg("Saving configuration...");
    try {
      const res = await apiFetch<{ updated: string[]; settings: SettingItem[] }>("/api/settings", {
        method: "PUT",
        body: JSON.stringify({ settings: draft }),
      });
      setSettings(res.settings);
      setStatusMsg(`Saved ${res.updated.length} setting(s) securely.`);
      const iRes = await apiFetch<{ integrations: IntegrationStatusItem[] }>("/api/integrations/status");
      setIntegrations(iRes.integrations || []);
    } catch (err: any) {
      setStatusMsg(`Save failed: ${err.message}`);
    }
  }

  async function testIntegration(name: string) {
    setTestResults((prev) => ({ ...prev, [name]: { loading: true } }));
    try {
      const res = await apiFetch(`/api/integrations/${name}/test`, { method: "POST" });
      setTestResults((prev) => ({ ...prev, [name]: res }));
      const iRes = await apiFetch<{ integrations: IntegrationStatusItem[] }>("/api/integrations/status");
      setIntegrations(iRes.integrations || []);
    } catch (err: any) {
      setTestResults((prev) => ({ ...prev, [name]: { ok: false, error: err.message } }));
    }
  }

  async function disconnect(name: string) {
    await apiFetch(`/api/integrations/${name}/disconnect`, { method: "POST" });
    loadAll();
  }

  async function openOAuth(provider: "google" | "linkedin") {
    const res = await apiFetch<{ ok: boolean; auth_url?: string; message?: string }>(
      `/api/integrations/${provider}/auth-url`
    );
    if (res.ok && res.auth_url) {
      window.open(res.auth_url, "_blank", "noopener,noreferrer");
    } else {
      setStatusMsg(res.message || `Configure ${provider} Client ID & Secret first.`);
    }
  }

  const categories = Array.from(new Set(settings.map((s) => s.category)));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="glass-card" style={{ padding: 18 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div>
            <h2 style={{ margin: 0 }}>Settings &amp; API Integration Hub</h2>
            <div style={{ fontSize: 12.5, color: "#94a3b8" }}>
              Secrets are encrypted on the backend and masked here. Voice name, Voice ID, models, and schedules are editable live.
            </div>
          </div>
          <button className="btn btn-primary" onClick={saveAll}>
            <Save size={15} /> Save All Settings
          </button>
        </div>
        {statusMsg && <div className="mono" style={{ color: "#67e8f9", fontSize: 12.5, marginTop: 10 }}>{statusMsg}</div>}
      </div>

      {/* Integration Status & Connection Test Cards */}
      <div className="glass-card" style={{ padding: 18 }}>
        <h3 style={{ marginTop: 0 }}>Connection Status &amp; Diagnostics</h3>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}>
          <button className="btn" onClick={() => openOAuth("google")}>Google OAuth Sign-In <ExternalLink size={13} /></button>
          <button className="btn" onClick={() => openOAuth("linkedin")}>LinkedIn OAuth Sign-In <ExternalLink size={13} /></button>
        </div>
        <div className="grid-2">
          {integrations.map((integ) => (
            <div key={integ.name} style={{ padding: 12, borderRadius: 10, background: "rgba(15,23,42,0.7)", border: "1px solid rgba(148,163,184,0.18)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                <strong style={{ fontSize: 13.5 }}>{integ.display_name}</strong>
                <span className={`badge ${integ.status === "connected" ? "badge-ok" : integ.status === "error" ? "badge-err" : "badge-dim"}`}>
                  {integ.status}
                </span>
              </div>
              <div className="mono" style={{ fontSize: 11, color: "#94a3b8", marginTop: 4 }}>
                Last Sync: {integ.last_sync || "Never"} {integ.last_error ? `• Error: ${integ.last_error}` : ""}
              </div>
              <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                <button className="btn" style={{ padding: "5px 10px", fontSize: 12 }} onClick={() => testIntegration(integ.name)}>
                  <PlugZap size={13} /> Test
                </button>
                <button className="btn btn-danger" style={{ padding: "5px 10px", fontSize: 12 }} onClick={() => disconnect(integ.name)}>
                  <Unplug size={13} /> Disconnect
                </button>
              </div>
              {testResults[integ.name] && (
                <pre className="mono" style={{ fontSize: 11, color: "#a5f3fc", marginTop: 8, whiteSpace: "pre-wrap" }}>
                  {JSON.stringify(testResults[integ.name], null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Dynamic Config Fields by Category */}
      {categories.map((cat) => (
        <div key={cat} className="glass-card" style={{ padding: 18 }}>
          <h3 className="mono" style={{ marginTop: 0, textTransform: "uppercase", color: "#22d3ee", fontSize: 13 }}>
            {cat.replace(/_/g, " ")}
          </h3>
          <div className="grid-2">
            {settings
              .filter((s) => s.category === cat)
              .map((s) => (
                <div key={s.key}>
                  <label className="mono" style={{ fontSize: 11, color: "#94a3b8", display: "block", marginBottom: 4 }}>
                    {s.label} ({s.key}) • <span style={{ color: "#38bdf8" }}>{s.source}</span>
                  </label>
                  <input
                    className="input"
                    type={s.is_secret ? "password" : "text"}
                    placeholder={s.is_secret && s.has_value ? s.value : `Enter ${s.key}`}
                    value={draft[s.key] ?? ""}
                    onChange={(e) => setDraft({ ...draft, [s.key]: e.target.value })}
                  />
                </div>
              ))}
          </div>
        </div>
      ))}
    </div>
  );
};
