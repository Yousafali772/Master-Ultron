import React, { useEffect, useState } from "react";
import { Briefcase, ShoppingBag, Package, DollarSign, Megaphone, Code2, ExternalLink, Upload } from "lucide-react";
import { apiFetch } from "../api/client";

type SubTab = "webrayva" | "shopify" | "dropshipping" | "marketing" | "finance" | "coding";

export const BusinessHubPage: React.FC<{ initialTab?: SubTab }> = ({ initialTab = "webrayva" }) => {
  const [tab, setTab] = useState<SubTab>(initialTab);

  // WebRyva State
  const [leads, setLeads] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [leadForm, setLeadForm] = useState({ name: "", company: "", source: "WebRyva", phone: "", project_scope: "", quotation_amount: 0 });
  const [waPhone, setWaPhone] = useState("");
  const [waMsg, setWaMsg] = useState("");
  const [waUrl, setWaUrl] = useState("");

  // Shopify State
  const [panelCraft, setPanelCraft] = useState<any>(null);
  const [marblous, setMarblous] = useState<any>(null);

  // Dropshipping State
  const [dropship, setDropship] = useState<any[]>([]);
  const [dsForm, setDsForm] = useState({ supplier: "HHC", title: "", category: "Kitchen gadgets", cost_price: 0, selling_price: 0, shipping_cost: 200, ad_cost_estimate: 350 });
  const [adsKeyword, setAdsKeyword] = useState("kitchen gadget");
  const [adsLinks, setAdsLinks] = useState<any>(null);

  // Finance State
  const [finance, setFinance] = useState<any>(null);
  const [finForm, setFinForm] = useState({ record_type: "income", business_unit: "WebRyva", title: "", amount: 0, status: "paid", is_estimate: false });

  // Marketing State
  const [metaData, setMetaData] = useState<any>(null);
  const [ytData, setYtData] = useState<any>(null);
  const [liData, setLiData] = useState<any>(null);

  // Coding State
  const [codePlatform, setCodePlatform] = useState("Shopify Liquid");
  const [codePrompt, setCodePrompt] = useState("");
  const [existingCode, setExistingCode] = useState("");
  const [codeReply, setCodeReply] = useState("");
  const [codingBusy, setCodingBusy] = useState(false);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (tab === "webrayva") loadWebRyva();
    if (tab === "shopify") loadShopify();
    if (tab === "dropshipping") loadDropship();
    if (tab === "finance") loadFinance();
    if (tab === "marketing") loadMarketing();
  }, [tab]);

  async function loadWebRyva() {
    const [l, p] = await Promise.all([apiFetch("/api/business/leads"), apiFetch("/api/business/projects")]);
    setLeads(l.leads || []);
    setProjects(p.projects || []);
  }

  async function addLead(e: React.FormEvent) {
    e.preventDefault();
    if (!leadForm.name.trim()) return;
    await apiFetch("/api/business/leads", { method: "POST", body: JSON.stringify(leadForm) });
    setLeadForm({ name: "", company: "", source: "WebRyva", phone: "", project_scope: "", quotation_amount: 0 });
    loadWebRyva();
  }

  async function generateWaLink() {
    const res = await apiFetch<{ url: string }>("/api/business/whatsapp-link", {
      method: "POST",
      body: JSON.stringify({ phone: waPhone, message: waMsg }),
    });
    setWaUrl(res.url);
  }

  async function loadShopify() {
    const [pc, mb] = await Promise.all([
      apiFetch("/api/integrations/shopify/panel_craft/summary"),
      apiFetch("/api/integrations/shopify/marblous/summary"),
    ]);
    setPanelCraft(pc);
    setMarblous(mb);
  }

  async function loadDropship() {
    const res = await apiFetch("/api/business/dropshipping");
    setDropship(res.products || []);
  }

  async function addDropshipProduct(e: React.FormEvent) {
    e.preventDefault();
    if (!dsForm.title.trim()) return;
    await apiFetch("/api/business/dropshipping", { method: "POST", body: JSON.stringify(dsForm) });
    setDsForm({ supplier: "HHC", title: "", category: "Kitchen gadgets", cost_price: 0, selling_price: 0, shipping_cost: 200, ad_cost_estimate: 350 });
    loadDropship();
  }

  async function uploadDropshipCsv(file: File | undefined) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    await apiFetch("/api/business/dropshipping/import-csv?supplier=HHC", { method: "POST", body: fd });
    loadDropship();
  }

  async function lookupAds() {
    const res = await apiFetch(`/api/business/dropshipping/research?keyword=${encodeURIComponent(adsKeyword)}`);
    setAdsLinks(res);
  }

  async function loadFinance() {
    setFinance(await apiFetch("/api/business/finance"));
  }

  async function addFinance(e: React.FormEvent) {
    e.preventDefault();
    if (!finForm.title.trim()) return;
    await apiFetch("/api/business/finance", { method: "POST", body: JSON.stringify(finForm) });
    setFinForm({ record_type: "income", business_unit: "WebRyva", title: "", amount: 0, status: "paid", is_estimate: false });
    loadFinance();
  }

  async function loadMarketing() {
    const [m, y, l] = await Promise.all([
      apiFetch("/api/integrations/meta/overview"),
      apiFetch("/api/integrations/google/youtube"),
      apiFetch("/api/integrations/linkedin/auth-url"),
    ]);
    setMetaData(m);
    setYtData(y);
    setLiData(l);
  }

  async function runCodingAssistant(e: React.FormEvent) {
    e.preventDefault();
    if (!codePrompt.trim()) return;
    setCodingBusy(true);
    try {
      const res = await apiFetch<{ reply: string }>("/api/chat/coding", {
        method: "POST",
        body: JSON.stringify({ platform: codePlatform, prompt: codePrompt, existing_code: existingCode }),
      });
      setCodeReply(res.reply);
    } finally {
      setCodingBusy(false);
    }
  }

  const tabs: { id: SubTab; label: string; icon: React.ReactNode }[] = [
    { id: "webrayva", label: "WebRyva Agency", icon: <Briefcase size={15} /> },
    { id: "shopify", label: "Shopify Stores", icon: <ShoppingBag size={15} /> },
    { id: "dropshipping", label: "PK Dropshipping", icon: <Package size={15} /> },
    { id: "marketing", label: "Marketing & Social", icon: <Megaphone size={15} /> },
    { id: "finance", label: "Finance & P&L", icon: <DollarSign size={15} /> },
    { id: "coding", label: "Coding & Dev", icon: <Code2 size={15} /> },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {tabs.map((t) => (
          <button key={t.id} className={`btn ${tab === t.id ? "btn-primary" : ""}`} onClick={() => setTab(t.id)}>
            {t.icon} {t.label}
          </button>
        ))}
      </div>

      {/* 1. WEBRYVA */}
      {tab === "webrayva" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <form className="glass-card" style={{ padding: 16 }} onSubmit={addLead}>
            <h3 style={{ marginTop: 0 }}>Add WebRyva Client Lead</h3>
            <div className="grid-3">
              <input className="input" placeholder="Client Name" value={leadForm.name} onChange={(e) => setLeadForm({ ...leadForm, name: e.target.value })} />
              <input className="input" placeholder="Company / Brand" value={leadForm.company} onChange={(e) => setLeadForm({ ...leadForm, company: e.target.value })} />
              <select className="select" value={leadForm.source} onChange={(e) => setLeadForm({ ...leadForm, source: e.target.value })}>
                <option value="WebRyva">WebRyva Inquiry</option>
                <option value="LinkedIn">LinkedIn</option>
                <option value="Facebook">Facebook</option>
              </select>
              <input className="input" placeholder="WhatsApp / Phone" value={leadForm.phone} onChange={(e) => setLeadForm({ ...leadForm, phone: e.target.value })} />
              <input className="input" placeholder="Scope (e.g. Shopify / WordPress)" value={leadForm.project_scope} onChange={(e) => setLeadForm({ ...leadForm, project_scope: e.target.value })} />
              <input className="input" type="number" placeholder="Quotation (PKR)" value={leadForm.quotation_amount} onChange={(e) => setLeadForm({ ...leadForm, quotation_amount: Number(e.target.value) })} />
            </div>
            <div style={{ marginTop: 10 }}>
              <button className="btn btn-primary" type="submit">Save Lead</button>
            </div>
          </form>

          <div className="grid-2">
            <div className="glass-card" style={{ padding: 16 }}>
              <h3 style={{ marginTop: 0 }}>Leads ({leads.length})</h3>
              {leads.length === 0 ? <div style={{ color: "#94a3b8", fontSize: 13 }}>No leads added yet.</div> : leads.map((l) => (
                <div key={l.id} style={{ padding: "8px 0", borderBottom: "1px solid rgba(148,163,184,0.12)" }}>
                  <strong>{l.name}</strong> {l.company ? `(${l.company})` : ""} • <span className="badge badge-dim">{l.source}</span>
                  <div style={{ fontSize: 12, color: "#94a3b8" }}>{l.project_scope} • PKR {Number(l.quotation_amount || 0).toLocaleString()}</div>
                </div>
              ))}
            </div>

            <div className="glass-card" style={{ padding: 16 }}>
              <h3 style={{ marginTop: 0 }}>WhatsApp Prefilled Chat Opener</h3>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <input className="input" placeholder="Phone with country code (e.g. 923001234567)" value={waPhone} onChange={(e) => setWaPhone(e.target.value)} />
                <textarea className="textarea" rows={3} placeholder="Prefilled message..." value={waMsg} onChange={(e) => setWaMsg(e.target.value)} />
                <button className="btn btn-primary" onClick={generateWaLink}>Generate wa.me Link</button>
                {waUrl && (
                  <a href={waUrl} target="_blank" rel="noreferrer" className="btn btn-success">
                    Open WhatsApp Chat <ExternalLink size={14} />
                  </a>
                )}
              </div>
              <div style={{ marginTop: 14, fontSize: 12, color: "#94a3b8" }}>
                Active Projects: {projects.length}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 2. SHOPIFY */}
      {tab === "shopify" && (
        <div className="grid-2">
          {[
            { label: "The Panel Craft", data: panelCraft },
            { label: "Marblous", data: marblous },
          ].map((s) => (
            <div key={s.label} className="glass-card" style={{ padding: 18 }}>
              <h3 style={{ marginTop: 0 }}>{s.label}</h3>
              {!s.data ? (
                <div>Loading store status...</div>
              ) : s.data.ok ? (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <span className="badge badge-ok">Connected • {s.data.domain}</span>
                  <div>Products: <strong>{s.data.products_count}</strong> • Collections: <strong>{s.data.collections_count}</strong></div>
                  <div>Recent Orders: <strong>{s.data.recent_orders_count}</strong> (Unfulfilled: {s.data.unfulfilled_orders})</div>
                  <div>Recent Revenue: <strong>{s.data.currency} {s.data.recent_orders_revenue}</strong></div>
                </div>
              ) : (
                <div>
                  <span className="badge badge-warn">{s.data.status || "awaiting_config"}</span>
                  <p style={{ color: "#94a3b8", fontSize: 13 }}>{s.data.message || s.data.error}</p>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* 3. DROPSHIPPING */}
      {tab === "dropshipping" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <form className="glass-card" style={{ padding: 16 }} onSubmit={addDropshipProduct}>
            <h3 style={{ marginTop: 0 }}>HHC &amp; AR Dropshipping Profit Calculator &amp; Catalog</h3>
            <div className="grid-4">
              <select className="select" value={dsForm.supplier} onChange={(e) => setDsForm({ ...dsForm, supplier: e.target.value })}>
                <option value="HHC">HHC Dropshipping</option>
                <option value="AR">AR Dropshipping</option>
              </select>
              <input className="input" placeholder="Product Title" value={dsForm.title} onChange={(e) => setDsForm({ ...dsForm, title: e.target.value })} />
              <select className="select" value={dsForm.category} onChange={(e) => setDsForm({ ...dsForm, category: e.target.value })}>
                <option value="Kitchen gadgets">Kitchen gadgets</option>
                <option value="Home gadgets">Home gadgets</option>
                <option value="Mobile accessories">Mobile accessories</option>
              </select>
              <input className="input" type="number" placeholder="Cost (PKR)" value={dsForm.cost_price} onChange={(e) => setDsForm({ ...dsForm, cost_price: Number(e.target.value) })} />
              <input className="input" type="number" placeholder="Selling Price (PKR)" value={dsForm.selling_price} onChange={(e) => setDsForm({ ...dsForm, selling_price: Number(e.target.value) })} />
              <input className="input" type="number" placeholder="Shipping (PKR)" value={dsForm.shipping_cost} onChange={(e) => setDsForm({ ...dsForm, shipping_cost: Number(e.target.value) })} />
              <input className="input" type="number" placeholder="Ad Cost Est (PKR)" value={dsForm.ad_cost_estimate} onChange={(e) => setDsForm({ ...dsForm, ad_cost_estimate: Number(e.target.value) })} />
              <button className="btn btn-primary" type="submit">Add &amp; Calculate</button>
            </div>
            <div style={{ marginTop: 12, display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <label className="btn" style={{ cursor: "pointer" }}>
                <Upload size={14} /> Import Supplier CSV
                <input type="file" accept=".csv" hidden onChange={(e) => uploadDropshipCsv(e.target.files?.[0])} />
              </label>
              <input className="input" style={{ maxWidth: 240 }} value={adsKeyword} onChange={(e) => setAdsKeyword(e.target.value)} placeholder="FB Ads Library keyword..." />
              <button type="button" className="btn" onClick={lookupAds}>FB Ads Library Research</button>
              {adsLinks && (
                <a href={adsLinks.facebook_ads_library_pk} target="_blank" rel="noreferrer" className="btn btn-success">
                  Open PK Ads Library <ExternalLink size={13} />
                </a>
              )}
            </div>
          </form>

          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ marginTop: 0 }}>Tracked Products ({dropship.length})</h3>
            {dropship.length === 0 ? (
              <div style={{ color: "#94a3b8", fontSize: 13 }}>No dropshipping products added or imported yet.</div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {dropship.map((d) => (
                  <div key={d.id} style={{ display: "flex", justifyContent: "space-between", padding: "8px 10px", borderRadius: 8, background: "rgba(15,23,42,0.65)" }}>
                    <div>
                      <strong>[{d.supplier}] {d.title}</strong> <span className="badge badge-dim">{d.category}</span>
                      <div style={{ fontSize: 12, color: "#94a3b8" }}>Cost: {d.cost_price} • Sell: {d.selling_price} • Ship: {d.shipping_cost} • Ads: {d.ad_cost_estimate}</div>
                    </div>
                    <span className={`badge ${d.margin_percent >= 20 ? "badge-ok" : "badge-warn"}`}>{d.margin_percent}% margin</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 4. MARKETING */}
      {tab === "marketing" && (
        <div className="grid-3">
          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ marginTop: 0 }}>Meta / Facebook</h3>
            <pre className="mono" style={{ fontSize: 11.5, whiteSpace: "pre-wrap", color: "#cbd5e1" }}>
              {JSON.stringify(metaData, null, 2)}
            </pre>
          </div>
          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ marginTop: 0 }}>YouTube Data v3</h3>
            <pre className="mono" style={{ fontSize: 11.5, whiteSpace: "pre-wrap", color: "#cbd5e1" }}>
              {JSON.stringify(ytData, null, 2)}
            </pre>
          </div>
          <div className="glass-card" style={{ padding: 16 }}>
            <h3 style={{ marginTop: 0 }}>LinkedIn</h3>
            <pre className="mono" style={{ fontSize: 11.5, whiteSpace: "pre-wrap", color: "#cbd5e1" }}>
              {JSON.stringify(liData, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* 5. FINANCE */}
      {tab === "finance" && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {finance && (
            <div className="grid-4">
              <div className="glass-card" style={{ padding: 14 }}>
                <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>ACTUAL INCOME</div>
                <div style={{ fontSize: 22, fontWeight: 700, color: "#34d399" }}>PKR {finance.summary.actual_income.toLocaleString()}</div>
              </div>
              <div className="glass-card" style={{ padding: 14 }}>
                <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>ACTUAL EXPENSES</div>
                <div style={{ fontSize: 22, fontWeight: 700, color: "#fb7185" }}>PKR {finance.summary.actual_expense.toLocaleString()}</div>
              </div>
              <div className="glass-card" style={{ padding: 14 }}>
                <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>PENDING INVOICES</div>
                <div style={{ fontSize: 22, fontWeight: 700, color: "#fcd34d" }}>PKR {finance.summary.pending_invoices_total.toLocaleString()}</div>
              </div>
              <div className="glass-card" style={{ padding: 14 }}>
                <div className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>ESTIMATED INCOME</div>
                <div style={{ fontSize: 22, fontWeight: 700, color: "#60a5fa" }}>PKR {finance.summary.estimated_income.toLocaleString()}</div>
              </div>
            </div>
          )}

          <form className="glass-card" style={{ padding: 16 }} onSubmit={addFinance}>
            <div className="grid-4" style={{ alignItems: "end" }}>
              <select className="select" value={finForm.record_type} onChange={(e) => setFinForm({ ...finForm, record_type: e.target.value })}>
                <option value="income">Income</option>
                <option value="expense">Expense</option>
                <option value="invoice">Invoice</option>
                <option value="ad_spend">Ad Spend</option>
              </select>
              <select className="select" value={finForm.business_unit} onChange={(e) => setFinForm({ ...finForm, business_unit: e.target.value })}>
                <option value="WebRyva">WebRyva</option>
                <option value="The Panel Craft">The Panel Craft</option>
                <option value="Marblous">Marblous</option>
                <option value="Dropshipping">Dropshipping</option>
              </select>
              <input className="input" placeholder="Description" value={finForm.title} onChange={(e) => setFinForm({ ...finForm, title: e.target.value })} />
              <input className="input" type="number" placeholder="Amount (PKR)" value={finForm.amount} onChange={(e) => setFinForm({ ...finForm, amount: Number(e.target.value) })} />
            </div>
            <div style={{ marginTop: 10, display: "flex", gap: 14, alignItems: "center" }}>
              <label style={{ fontSize: 13 }}>
                <input type="checkbox" checked={finForm.is_estimate} onChange={(e) => setFinForm({ ...finForm, is_estimate: e.target.checked })} /> Estimate only (not actual)
              </label>
              <button className="btn btn-primary" type="submit">Add Financial Record</button>
            </div>
          </form>
        </div>
      )}

      {/* 6. CODING & DEV */}
      {tab === "coding" && (
        <form className="glass-card" style={{ padding: 18 }} onSubmit={runCodingAssistant}>
          <h3 style={{ marginTop: 0 }}>Website Development &amp; Coding Assistant</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <select className="select" value={codePlatform} onChange={(e) => setCodePlatform(e.target.value)}>
              <option>Shopify Liquid</option>
              <option>WordPress / Elementor</option>
              <option>HTML / CSS / Bootstrap / JS</option>
              <option>Technical SEO / Schema</option>
            </select>
            <textarea className="textarea" rows={3} placeholder="Describe section, bug fix, or optimization..." value={codePrompt} onChange={(e) => setCodePrompt(e.target.value)} />
            <textarea className="textarea mono" rows={4} placeholder="Optional existing snippet to debug or improve..." value={existingCode} onChange={(e) => setExistingCode(e.target.value)} />
            <button className="btn btn-primary" type="submit" disabled={codingBusy}>
              {codingBusy ? "Analyzing..." : "Generate / Debug Code"}
            </button>
          </div>
          {codeReply && (
            <pre className="mono" style={{ marginTop: 14, padding: 14, borderRadius: 10, background: "rgba(3,7,18,0.8)", whiteSpace: "pre-wrap", fontSize: 12.5 }}>
              {codeReply}
            </pre>
          )}
        </form>
      )}
    </div>
  );
};
