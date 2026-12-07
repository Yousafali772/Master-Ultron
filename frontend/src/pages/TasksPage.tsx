import React, { useEffect, useState } from "react";
import { CheckSquare, Square, Plus, Trash2, RefreshCw, FileText } from "lucide-react";
import { apiFetch } from "../api/client";
import type { TaskItem } from "../types";

export const TasksPage: React.FC = () => {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCat, setSelectedCat] = useState<string>("ALL");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("WebRyva Agency");
  const [priority, setPriority] = useState<"high" | "medium" | "low">("medium");
  const [dueDate, setDueDate] = useState("");
  const [showRaw, setShowRaw] = useState(false);
  const [rawMd, setRawMd] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    loadTasks();
  }, []);

  async function loadTasks(forceReload = false) {
    const res = await apiFetch<any>(forceReload ? "/api/tasks/reload" : "/api/tasks", {
      method: forceReload ? "POST" : "GET",
    });
    setTasks(res.tasks || []);
    setCategories(res.categories || []);
    if (res.categories?.length && !res.categories.includes(category)) {
      setCategory(res.categories[0]);
    }
    if (res.template_created) {
      setNotice("Blank tasks.md template created in project root. Add your tasks below or edit tasks.md directly.");
    }
  }

  async function addTask(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    await apiFetch("/api/tasks", {
      method: "POST",
      body: JSON.stringify({ title, category, priority, due_date: dueDate }),
    });
    setTitle("");
    setDueDate("");
    await loadTasks();
  }

  async function toggleTask(t: TaskItem) {
    await apiFetch(`/api/tasks/${t.id}`, {
      method: "PATCH",
      body: JSON.stringify({ completed: !t.completed }),
    });
    await loadTasks();
  }

  async function removeTask(id: string) {
    await apiFetch(`/api/tasks/${id}`, { method: "DELETE" });
    await loadTasks();
  }

  async function toggleRawView() {
    if (!showRaw) {
      const res = await apiFetch<{ content: string }>("/api/tasks/raw");
      setRawMd(res.content);
    }
    setShowRaw((s) => !s);
  }

  const filtered = selectedCat === "ALL" ? tasks : tasks.filter((t) => t.category === selectedCat);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="glass-card" style={{ padding: 18 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div>
            <h2 style={{ margin: 0 }}>tasks.md — Live Task Manager</h2>
            <div style={{ fontSize: 12.5, color: "#94a3b8" }}>
              Synced directly with <code>tasks.md</code> in project root. Original Markdown headings &amp; structure stay intact.
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn" onClick={() => loadTasks(true)}>
              <RefreshCw size={14} /> Reload tasks.md
            </button>
            <button className="btn" onClick={toggleRawView}>
              <FileText size={14} /> {showRaw ? "Hide Markdown" : "View Raw tasks.md"}
            </button>
          </div>
        </div>
        {notice && <div style={{ marginTop: 10, color: "#67e8f9", fontSize: 13 }}>{notice}</div>}
      </div>

      {showRaw && (
        <div className="glass-card" style={{ padding: 16 }}>
          <pre className="mono" style={{ margin: 0, fontSize: 12.5, whiteSpace: "pre-wrap", color: "#cbd5e1" }}>
            {rawMd}
          </pre>
        </div>
      )}

      {/* Add Task Form */}
      <form className="glass-card" style={{ padding: 16 }} onSubmit={addTask}>
        <div className="grid-4" style={{ alignItems: "end" }}>
          <div>
            <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>TASK DESCRIPTION</label>
            <input
              className="input"
              placeholder="e.g., Follow up WebRyva lead..."
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div>
            <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>CATEGORY</label>
            <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>PRIORITY &amp; DEADLINE</label>
            <div style={{ display: "flex", gap: 6 }}>
              <select
                className="select"
                value={priority}
                onChange={(e) => setPriority(e.target.value as any)}
              >
                <option value="high">high</option>
                <option value="medium">medium</option>
                <option value="low">low</option>
              </select>
              <input className="input" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">
            <Plus size={15} /> Add to tasks.md
          </button>
        </div>
      </form>

      {/* Category Filter Pills */}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <button className={`btn ${selectedCat === "ALL" ? "btn-primary" : ""}`} onClick={() => setSelectedCat("ALL")}>
          All ({tasks.length})
        </button>
        {categories.map((c) => (
          <button
            key={c}
            className={`btn ${selectedCat === c ? "btn-primary" : ""}`}
            onClick={() => setSelectedCat(c)}
          >
            {c} ({tasks.filter((t) => t.category === c).length})
          </button>
        ))}
      </div>

      {/* Tasks List */}
      <div className="glass-card" style={{ padding: 16 }}>
        {filtered.length === 0 ? (
          <div style={{ color: "#94a3b8", fontSize: 13 }}>No tasks in this category yet.</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {filtered.map((t) => (
              <div
                key={t.id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "10px 12px",
                  borderRadius: 10,
                  background: "rgba(15, 23, 42, 0.7)",
                  gap: 10,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }} onClick={() => toggleTask(t)}>
                  {t.completed ? <CheckSquare size={18} color="#34d399" /> : <Square size={18} color="#38bdf8" />}
                  <div>
                    <div style={{ textDecoration: t.completed ? "line-through" : "none", color: t.completed ? "#64748b" : "#f1f5f9" }}>
                      {t.title}
                    </div>
                    <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>
                      {t.category} {t.due_date ? `• due ${t.due_date}` : ""}
                    </div>
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className={`badge ${t.priority === "high" ? "badge-err" : t.priority === "low" ? "badge-dim" : "badge-warn"}`}>
                    {t.priority}
                  </span>
                  <button className="btn btn-danger" style={{ padding: "5px 8px" }} onClick={() => removeTask(t.id)}>
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
