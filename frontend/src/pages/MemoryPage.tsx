import React, { useEffect, useState } from "react";
import { Brain, Plus, Trash2, Search } from "lucide-react";
import { apiFetch } from "../api/client";
import type { MemoryItem } from "../types";

export const MemoryPage: React.FC = () => {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [content, setContent] = useState("");
  const [category, setCategory] = useState("business");
  const [query, setQuery] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    loadMemories();
  }, []);

  async function loadMemories(search = "") {
    const res = await apiFetch<{ memories: MemoryItem[] }>(
      `/api/memory${search ? `?q=${encodeURIComponent(search)}` : ""}`
    );
    setMemories(res.memories || []);
  }

  async function addMemory(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    if (!content.trim()) return;
    try {
      await apiFetch("/api/memory", {
        method: "POST",
        body: JSON.stringify({ content, category, source: "manual" }),
      });
      setContent("");
      await loadMemories(query);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  async function removeMemory(id: number) {
    await apiFetch(`/api/memory/${id}`, { method: "DELETE" });
    await loadMemories(query);
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="glass-card" style={{ padding: 18 }}>
        <h2 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <Brain size={20} color="#22d3ee" /> ULTRON Memory System (memory.json + DB)
        </h2>
        <div style={{ fontSize: 12.5, color: "#94a3b8", marginTop: 4 }}>
          Voice/chat me &quot;Yaad rakhna ...&quot; bol kar bhi memories add kar sakte hain. Sensitive secrets automatically blocked hain.
        </div>
      </div>

      <form className="glass-card" style={{ padding: 16 }} onSubmit={addMemory}>
        <div className="grid-3" style={{ alignItems: "end" }}>
          <div>
            <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>FACT / PREFERENCE / MEETING NOTE</label>
            <input className="input" value={content} onChange={(e) => setContent(e.target.value)} placeholder="e.g., Marblous Eid campaign budget max 50k PKR" />
          </div>
          <div>
            <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>CATEGORY</label>
            <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="business">business</option>
              <option value="preference">preference</option>
              <option value="meeting">meeting</option>
              <option value="personal">personal</option>
            </select>
          </div>
          <button type="submit" className="btn btn-primary"><Plus size={15} /> Save Memory</button>
        </div>
        {err && <div style={{ color: "#fda4af", fontSize: 12.5, marginTop: 8 }}>{err}</div>}
      </form>

      <div className="glass-card" style={{ padding: 16 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
          <input className="input" placeholder="Search memories..." value={query} onChange={(e) => setQuery(e.target.value)} />
          <button className="btn" onClick={() => loadMemories(query)}><Search size={14} /> Search</button>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {memories.length === 0 ? (
            <div style={{ color: "#94a3b8", fontSize: 13 }}>No memories saved yet.</div>
          ) : (
            memories.map((m) => (
              <div key={m.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "10px 12px", borderRadius: 10, background: "rgba(15, 23, 42, 0.7)", gap: 10 }}>
                <div>
                  <div>{m.content}</div>
                  <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>{m.category} • source: {m.source}</div>
                </div>
                <button className="btn btn-danger" style={{ padding: "5px 8px" }} onClick={() => removeMemory(m.id)}>
                  <Trash2 size={14} />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
