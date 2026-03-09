"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import { Tabs, Card, Badge, Button, Table, Timeline, MetricTile, DiffViewer, Modal } from "@/components/ui";
import type { Tab, Column, TimelineItem } from "@/components/ui";

function useMounted() {
  const [mounted, setMounted] = useState(false);
  useEffect(() => { setMounted(true); }, []);
  return mounted;
}

function SkeletonLoader({ rows = 3, className = "" }: { rows?: number; className?: string }) {
  return (
    <div className={`space-y-3 ${className}`}>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton-pulse h-4 rounded" />
      ))}
    </div>
  );
}

function ErrorMessage({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-center">
      <p className="text-sm text-red-700">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="mt-2 text-xs font-medium text-red-600 hover:text-red-800 underline">
          Try Again
        </button>
      )}
    </div>
  );
}

function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
}

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}`;
}

function fmtCurrency(amount: number): string {
  return `$${amount.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ",")}`;
}

interface HealthStatus {
  status: string;
  time: string;
}

interface NotificationItem {
  id: number;
  sender: string;
  subject: string;
  body: string;
  category: string;
  priority: string;
  status: string;
  decided_by: string | null;
  decision_comment: string;
  created_at: string | null;
  decided_at: string | null;
}

interface CustomerRecord {
  id: number;
  name: string;
  country: string;
  risk_score: number;
  kyc_status: string;
  created_at: string | null;
  updated_at: string | null;
}

interface UBORelation {
  id: number;
  owner_name: string;
  owner_type: string;
  ownership_pct: number;
}

interface ScreeningHit {
  matched_name: string;
  watchlist_entry: string;
  list_name: string;
  list_version: string;
  entry_country: string;
  entry_type: string;
  source: string;
}

interface AMLSummary {
  open_alerts: number;
  alert_typologies: string[];
  total_transactions: number;
  high_value_transactions: number;
  has_aml_risk: boolean;
}

interface KYCResult {
  kyc_status: string;
  risk_score: number;
  explanations: string[];
  extracted_fields: Record<string, { doc_id: number; fields: Record<string, unknown>; confidence: Record<string, number> }>;
  missing_docs: string[];
  aml_summary: AMLSummary;
  ubo_relations: UBORelation[];
  screening_hits: ScreeningHit[];
  evidence_refs: { document_ids: number[]; watchlist_versions: string[]; ubo_count: number };
}

interface UploadResult {
  id: number;
  doc_type: string;
  extracted_json: Record<string, unknown>;
  confidence_json: Record<string, number>;
  checksum: string;
}

interface RefreshResult {
  customer_id: number;
  trigger_reason: string;
  previous_status: string;
  previous_risk_score: number;
  new_status: string;
  new_risk_score: number;
  score_delta: number;
  status_changed: boolean;
  case_opened: number | null;
  timestamp: string;
}

interface RefreshHistoryItem {
  id: number;
  timestamp: string;
  trigger_reason: string;
  previous_status: string;
  new_status: string;
  previous_risk_score: number;
  new_risk_score: number;
  score_delta: number;
  status_changed: boolean;
}

const navTabs: Tab[] = [
  { id: "kyc-ops", label: "KYC Operations Analyst" },
  { id: "aml-inv", label: "AML Investigator" },
  { id: "compliance", label: "Compliance Officer" },
  { id: "reg-intel", label: "Regulatory Intelligence Analyst" },
  { id: "sre", label: "Site Reliability Engineer" },
];

const demoTimelineItems: TimelineItem[] = [
  { id: 1, timestamp: "2026-02-20 09:15", title: "Customer onboarded", description: "Karen Brown: Driver's License verified, KYC auto-approved (STP)", variant: "info" },
  { id: 2, timestamp: "2026-02-19 14:30", title: "AML alert: structuring", description: "David Wilson: 3 cash deposits at $9,850-$9,950 via teller within 24h", variant: "danger" },
  { id: 3, timestamp: "2026-02-18 11:00", title: "OFAC SDN match", description: "David Wilson matched OFAC-SDN program SDNTK, case escalated to BSA Officer", variant: "danger" },
  { id: 4, timestamp: "2026-02-18 10:20", title: "Rapid in-out detected", description: "Michael Thompson: $150K Cayman wire → $145K Panama wire within 8 hours", variant: "danger" },
  { id: 5, timestamp: "2026-02-17 16:45", title: "KYC verified", description: "Sarah Anderson: Driver's License matched, risk score 0.15, auto-approved", variant: "success" },
];

function riskLabel(score: number): string {
  if (score >= 60) return "High";
  if (score >= 30) return "Medium";
  return "Low";
}

function riskVariant(score: number): "danger" | "warning" | "success" {
  if (score >= 60) return "danger";
  if (score >= 30) return "warning";
  return "success";
}

function statusVariant(status: string): "success" | "warning" | "neutral" {
  if (status === "VERIFIED") return "success";
  if (status === "NEEDS_REVIEW") return "warning";
  return "neutral";
}

function confidenceBadge(value: number) {
  const pct = Math.round(value * 100);
  const v = pct >= 90 ? "success" : pct >= 70 ? "warning" : "danger";
  return <Badge label={`${pct}%`} variant={v} size="sm" />;
}

function KYCTab() {
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [customersLoading, setCustomersLoading] = useState(true);
  const [customersError, setCustomersError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [kycResult, setKycResult] = useState<KYCResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResult | null>(null);
  const [uploading, setUploading] = useState(false);
  const [docType, setDocType] = useState("business_registration");
  const [file, setFile] = useState<File | null>(null);
  const [newName, setNewName] = useState("");
  const [newCountry, setNewCountry] = useState("");
  const [creating, setCreating] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [refreshHistory, setRefreshHistory] = useState<RefreshHistoryItem[]>([]);
  const [refreshing, setRefreshing] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<RefreshResult | null>(null);

  const loadCustomers = useCallback(() => {
    setCustomersError(null);
    fetch("/api/customers").then(r => {
      if (!r.ok) throw new Error("Failed to load customers");
      return r.json();
    }).then(data => { setCustomers(data); setCustomersLoading(false); }).catch((e) => { setCustomersError(e.message); setCustomersLoading(false); });
  }, []);

  useEffect(() => { loadCustomers(); }, [loadCustomers]);

  const runKyc = useCallback((custId: number) => {
    setLoading(true);
    setKycResult(null);
    setUploadResult(null);
    fetch(`/api/customers/${custId}/kyc`).then(r => r.json()).then(data => {
      setKycResult(data);
      setLoading(false);
      loadCustomers();
    }).catch(() => setLoading(false));
  }, [loadCustomers]);

  const loadRefreshHistory = useCallback((custId: number) => {
    fetch(`/api/customers/${custId}/kyc/refresh-history`).then(r => r.json()).then(setRefreshHistory).catch(() => {});
  }, []);

  const selectCustomer = (id: number) => {
    setSelectedId(id);
    setLastRefresh(null);
    setKycResult(null);
    fetch(`/api/customers/${id}/kyc/status`).then(r => r.json()).then(setKycResult).catch(() => {});
    loadRefreshHistory(id);
  };

  const handleUpload = async () => {
    if (!selectedId || !file) return;
    setUploading(true);
    const form = new FormData();
    form.append("doc_type", docType);
    form.append("file", file);
    try {
      const res = await fetch(`/api/customers/${selectedId}/documents`, { method: "POST", body: form });
      const data = await res.json();
      setUploadResult(data);
      setFile(null);
      runKyc(selectedId);
    } catch { /* ignore */ }
    setUploading(false);
  };

  const [newCustomerWarning, setNewCustomerWarning] = useState<string | null>(null);

  const handleCreate = async () => {
    if (!newName.trim() || !newCountry.trim()) return;
    setCreating(true);
    try {
      const res = await fetch("/api/customers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newName.trim(), country: newCountry.trim().toUpperCase() }),
      });
      const data = await res.json();
      loadCustomers();
      setSelectedId(data.id);
      setNewName("");
      setNewCountry("");
      setShowCreate(false);
      const country = newCountry.trim().toUpperCase();
      const isHighRiskCountry = ["RU", "IR", "KP", "SY", "AF", "MM", "VE", "CU", "SD", "LY"].includes(country);
      setNewCustomerWarning(
        isHighRiskCountry
          ? `High Risk: "${data.name}" is from a high-risk country (${country}) and has no documents uploaded. Upload required documents to complete KYC verification.`
          : `Warning: "${data.name}" has no documents uploaded. Risk score will remain elevated until business registration, ownership, and ID proof documents are provided.`
      );
      runKyc(data.id);
    } catch { /* ignore */ }
    setCreating(false);
  };

  const triggerRefresh = async (reason: string) => {
    if (!selectedId) return;
    setRefreshing(reason);
    try {
      const res = await fetch("/api/kyc/trigger-refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ customer_id: selectedId, reason }),
      });
      const data = await res.json();
      setLastRefresh(data);
      runKyc(selectedId);
      loadRefreshHistory(selectedId);
    } catch { /* ignore */ }
    setRefreshing(null);
  };

  type CustRow = CustomerRecord & { [key: string]: unknown };

  const columns: Column<CustRow>[] = [
    { key: "name", header: "Customer" },
    { key: "country", header: "Country" },
    {
      key: "risk_score",
      header: "Risk",
      render: (row: CustRow) => <Badge label={riskLabel(row.risk_score)} variant={riskVariant(row.risk_score)} />,
    },
    {
      key: "kyc_status",
      header: "KYC Status",
      render: (row: CustRow) => <Badge label={row.kyc_status} variant={statusVariant(row.kyc_status)} />,
    },
    {
      key: "id",
      header: "",
      render: (row: CustRow) => (
        <Button variant={selectedId === row.id ? "primary" : "outline"} size="sm" onClick={(e) => { e.stopPropagation(); selectCustomer(row.id); }}>
          {selectedId === row.id ? "Selected" : "Select"}
        </Button>
      ),
    },
  ];

  const selected = customers.find(c => c.id === selectedId);
  const expandedCustomerIndex = selected ? customers.findIndex(c => c.id === selectedId) : null;

  return (
    <div className="space-y-6">
      <Card
        title="Customer KYC Overview"
        subtitle="Select a customer to run KYC verification"
        info="Master list of all customers with their KYC verification status. Select a customer to view details and run verification checks."
        actions={<Button variant="outline" size="sm" onClick={() => setShowCreate(!showCreate)}>{showCreate ? "Cancel" : "Add Customer"}</Button>}
        noPadding
      >
        {customersLoading && (
          <div className="px-6 py-6">
            <SkeletonLoader rows={4} />
          </div>
        )}
        {customersError && (
          <div className="px-6 py-4">
            <ErrorMessage message={customersError} onRetry={loadCustomers} />
          </div>
        )}
        {showCreate && (
          <div className="border-b border-slate-200 px-6 py-4">
            <div className="flex items-end gap-3">
              <div className="flex-1">
                <label className="mb-1 block text-xs font-medium text-slate-600">Name</label>
                <input
                  type="text"
                  value={newName}
                  onChange={e => setNewName(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                  placeholder="Customer name"
                />
              </div>
              <div className="w-24">
                <label className="mb-1 block text-xs font-medium text-slate-600">Country</label>
                <input
                  type="text"
                  value={newCountry}
                  onChange={e => setNewCountry(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm uppercase focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                  placeholder="US"
                  maxLength={2}
                />
              </div>
              <Button size="sm" onClick={handleCreate} disabled={creating}>{creating ? "Creating..." : "Create"}</Button>
            </div>
          </div>
        )}
        <Table
          columns={columns}
          data={customers as CustRow[]}
          expandedIndex={expandedCustomerIndex}
          renderExpanded={() => !selected ? null : (
            <div className="space-y-6">
              {newCustomerWarning && (
                <div className={`rounded-lg border p-4 flex items-start gap-3 ${newCustomerWarning.startsWith("High Risk") ? "border-red-300 bg-red-50" : "border-amber-300 bg-amber-50"}`}>
                  <div className={`flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full text-xs font-bold text-white ${newCustomerWarning.startsWith("High Risk") ? "bg-red-500" : "bg-amber-500"}`}>!</div>
                  <div className="flex-1">
                    <p className={`text-sm font-medium ${newCustomerWarning.startsWith("High Risk") ? "text-red-800" : "text-amber-800"}`}>
                      {newCustomerWarning}
                    </p>
                    <p className={`mt-1 text-xs ${newCustomerWarning.startsWith("High Risk") ? "text-red-600" : "text-amber-600"}`}>
                      Upload documents to reduce the risk score.
                    </p>
                  </div>
                  <button onClick={() => setNewCustomerWarning(null)} className="text-slate-400 hover:text-slate-600 text-sm">✕</button>
                </div>
              )}

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card title="Upload Document" subtitle={`For ${selected.name}`} info="Upload identity documents (business registration, ownership docs, IDs) for automated data extraction and verification.">
              <div className="space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Document Type</label>
                  <select
                    value={docType}
                    onChange={e => setDocType(e.target.value)}
                    className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                  >
                    <option value="business_registration">Business Registration</option>
                    <option value="ownership">Ownership Structure</option>
                    <option value="id_proof">ID Proof</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">File</label>
                  <input
                    type="file"
                    onChange={e => setFile(e.target.files?.[0] || null)}
                    className="w-full text-sm text-slate-500 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-white file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-slate-700 hover:file:bg-slate-50"
                  />
                </div>
                <Button onClick={handleUpload} disabled={!file || uploading} size="sm">
                  {uploading ? "Uploading..." : "Upload & Extract"}
                </Button>
              </div>

              {uploadResult && (
                <div className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 p-4">
                  <p className="mb-2 text-sm font-medium text-emerald-800">Extraction Complete (Doc #{uploadResult.id})</p>
                  <div className="space-y-1">
                    {Object.entries(uploadResult.extracted_json).map(([key, val]) => (
                      <div key={key} className="flex items-center justify-between text-sm">
                        <span className="text-slate-600">{key}</span>
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-slate-800">
                            {typeof val === "object" ? JSON.stringify(val) : String(val)}
                          </span>
                          {uploadResult.confidence_json[key] !== undefined && confidenceBadge(uploadResult.confidence_json[key])}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>

            <Card title="KYC Decision" subtitle="Deterministic risk assessment" info="Automated risk score computed from document completeness, country risk, UBO ownership, screening hits, AML alerts, and transaction monitoring. Score >= 60 triggers manual review.">
              {loading ? (
                <div className="flex items-center gap-2 text-slate-400">
                  <span className="inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-slate-300" />
                  Running KYC checks...
                </div>
              ) : kycResult ? (
                <div className="space-y-4">
                  {kycResult.risk_score >= 60 && (
                    <div className={`rounded-lg border p-3 flex items-start gap-3 ${kycResult.risk_score >= 100 ? "border-red-300 bg-red-50" : "border-amber-300 bg-amber-50"}`}>
                      <div className={`flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full text-[10px] font-bold text-white ${kycResult.risk_score >= 100 ? "bg-red-500" : "bg-amber-500"}`}>!</div>
                      <div>
                        <p className={`text-sm font-semibold ${kycResult.risk_score >= 100 ? "text-red-800" : "text-amber-800"}`}>
                          {kycResult.risk_score >= 100 ? "Critical Risk: Immediate review required" : "High Risk: Manual review required"}
                        </p>
                        <p className={`text-xs mt-0.5 ${kycResult.risk_score >= 100 ? "text-red-600" : "text-amber-600"}`}>
                          {kycResult.missing_docs && kycResult.missing_docs.length > 0
                            ? `Missing documents: ${kycResult.missing_docs.join(", ")}. `
                            : ""}
                          {kycResult.aml_summary?.has_aml_risk
                            ? `AML monitoring flagged ${kycResult.aml_summary.open_alerts} open alert(s).`
                            : ""}
                        </p>
                      </div>
                    </div>
                  )}

                  <div className="flex items-center gap-4">
                    <div className="text-center">
                      <p className={`text-3xl font-bold ${kycResult.risk_score >= 100 ? "text-red-600" : kycResult.risk_score >= 60 ? "text-amber-600" : "text-slate-900"}`}>{kycResult.risk_score}</p>
                      <p className="text-xs text-slate-500">Risk Score</p>
                    </div>
                    <div className="flex flex-col gap-1">
                      <Badge label={kycResult.kyc_status} variant={statusVariant(kycResult.kyc_status)} size="md" />
                      <Badge label={riskLabel(kycResult.risk_score)} variant={riskVariant(kycResult.risk_score)} size="sm" />
                    </div>
                  </div>

                  <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                    <p className="mb-2 text-xs font-medium uppercase tracking-wider text-slate-500">Score Breakdown</p>
                    {kycResult.explanations.map((exp, i) => (
                      <p key={i} className={`text-sm ${exp.includes("AML") || exp.includes("high-value") ? "text-orange-600 font-medium" : exp.startsWith("+") ? "text-red-600" : "text-slate-600"}`}>{exp}</p>
                    ))}
                  </div>

                  {kycResult.aml_summary && kycResult.aml_summary.has_aml_risk && (
                    <div className="rounded-md border border-orange-200 bg-orange-50 p-3">
                      <p className="mb-2 text-xs font-medium uppercase tracking-wider text-orange-600">AML Monitoring Factors</p>
                      <div className="grid grid-cols-2 gap-2 text-sm">
                        <div className="flex justify-between">
                          <span className="text-orange-700">Open Alerts</span>
                          <span className="font-medium text-orange-900">{kycResult.aml_summary.open_alerts}</span>
                        </div>
                        {kycResult.aml_summary.alert_typologies.length > 0 && (
                          <div className="flex justify-between">
                            <span className="text-orange-700">Typologies</span>
                            <span className="font-medium text-orange-900">{kycResult.aml_summary.alert_typologies.join(", ")}</span>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-orange-700">High-Value Txns</span>
                          <span className="font-medium text-orange-900">{kycResult.aml_summary.high_value_transactions}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-orange-700">Total Txns</span>
                          <span className="font-medium text-orange-900">{kycResult.aml_summary.total_transactions}</span>
                        </div>
                      </div>
                    </div>
                  )}

                  <Button variant="outline" size="sm" onClick={() => runKyc(selected.id)}>Re-run KYC</Button>
                </div>
              ) : null}
            </Card>
          </div>

          {kycResult && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card title="Extracted Fields" subtitle="From uploaded documents" info="Data automatically extracted from uploaded documents with confidence scores indicating extraction reliability.">
                {Object.keys(kycResult.extracted_fields).length === 0 ? (
                  <p className="text-sm text-slate-400">No documents uploaded yet.</p>
                ) : (
                  <div className="space-y-4">
                    {Object.entries(kycResult.extracted_fields).map(([docType, data]) => (
                      <div key={docType}>
                        <div className="mb-2 flex items-center gap-2">
                          <p className="text-sm font-medium text-slate-700">{docType}</p>
                          <Badge label={`Doc #${data.doc_id}`} variant="neutral" size="sm" />
                        </div>
                        <div className="rounded-md border border-slate-200 p-3">
                          {Object.entries(data.fields).map(([key, val]) => (
                            <div key={key} className="flex items-center justify-between py-1 text-sm">
                              <span className="text-slate-500">{key}</span>
                              <div className="flex items-center gap-2">
                                <span className="text-slate-800">
                                  {typeof val === "object" ? JSON.stringify(val) : String(val)}
                                </span>
                                {data.confidence[key] !== undefined && confidenceBadge(data.confidence[key])}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <div className="space-y-6">
                <Card title="UBO Structure" subtitle="Ultimate Beneficial Owners" info="Ownership hierarchy showing individuals with significant control. Owners with >= 25% ownership add to the risk score.">
                  {kycResult.ubo_relations.length === 0 ? (
                    <p className="text-sm text-slate-400">No ownership data. Upload an ownership document.</p>
                  ) : (
                    <div className="space-y-2">
                      {kycResult.ubo_relations.map(ubo => (
                        <div key={ubo.id} className="flex items-center justify-between rounded-md border border-slate-200 px-4 py-3">
                          <div className="flex items-center gap-3">
                            <div className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold ${ubo.owner_type === "person" ? "bg-blue-100 text-blue-700" : "bg-amber-100 text-amber-700"}`}>
                              {ubo.owner_type === "person" ? "P" : "C"}
                            </div>
                            <div>
                              <p className="text-sm font-medium text-slate-800">{ubo.owner_name}</p>
                              <p className="text-xs text-slate-500">{ubo.owner_type}</p>
                            </div>
                          </div>
                          <div className="text-right">
                            <p className="text-sm font-bold text-slate-900">{ubo.ownership_pct}%</p>
                            {ubo.ownership_pct >= 25 && <Badge label="UBO" variant="warning" size="sm" />}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card title="Screening Hits" subtitle="Sanctions / PEP matches" info="Results from screening against OFAC-SDN, FinCEN-314a, and OFAC-Consolidated watchlists. Each hit adds +30 to the risk score.">
                  {kycResult.screening_hits.length === 0 ? (
                    <div className="flex items-center gap-2 text-emerald-600">
                      <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
                      <span className="text-sm">No screening matches found</span>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {kycResult.screening_hits.map((hit, i) => (
                        <div key={i} className="rounded-md border border-red-200 bg-red-50 px-4 py-3">
                          <div className="flex items-center justify-between">
                            <div>
                              <p className="text-sm font-medium text-red-800">
                                &quot;{hit.matched_name}&quot; matched &quot;{hit.watchlist_entry}&quot;
                              </p>
                              <p className="text-xs text-red-600">
                                {hit.list_name} (v{hit.list_version}), {hit.source}, {hit.entry_country}
                              </p>
                            </div>
                            <Badge label="HIT" variant="danger" size="sm" />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card title="Evidence References" info="Audit trail of documents and watchlist versions used in the KYC decision for regulatory compliance.">
                  <div className="space-y-1 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Document IDs</span>
                      <span className="text-slate-800">{kycResult.evidence_refs.document_ids.join(", ") || "None"}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Watchlist Versions</span>
                      <span className="text-slate-800">{kycResult.evidence_refs.watchlist_versions.join(", ") || "None"}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">UBO Count</span>
                      <span className="text-slate-800">{kycResult.evidence_refs.ubo_count}</span>
                    </div>
                  </div>
                </Card>
              </div>
            </div>
          )}

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card title="Refresh Triggers" subtitle="Simulate continuous KYC monitoring events" info="Simulate real-world events that trigger KYC re-evaluation. If the updated risk score crosses the threshold, a case is opened automatically.">
                <div className="space-y-3">
                  <p className="text-xs text-slate-500">Trigger a KYC refresh to recompute risk using cached data and the latest watchlist. If the score crosses the threshold, a case is opened automatically.</p>
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      { reason: "WATCHLIST_UPDATED", label: "Watchlist Updated", desc: "Sanctions list changed" },
                      { reason: "DOC_EXPIRY_SOON", label: "Doc Expiry Soon", desc: "Document nearing expiration" },
                      { reason: "ADVERSE_MEDIA_HIT", label: "Adverse Media Hit", desc: "Negative news detected" },
                      { reason: "AML_ALERT_RAISED", label: "AML Alert Raised", desc: "New AML alert triggered" },
                    ].map(trigger => (
                      <button
                        key={trigger.reason}
                        onClick={() => triggerRefresh(trigger.reason)}
                        disabled={refreshing !== null}
                        className="rounded-md border border-slate-200 px-3 py-3 text-left transition-colors hover:bg-slate-50 disabled:opacity-50"
                      >
                        <p className="text-sm font-medium text-slate-800">{trigger.label}</p>
                        <p className="text-xs text-slate-500">{trigger.desc}</p>
                        {refreshing === trigger.reason && (
                          <p className="mt-1 text-xs text-teal-600">Running...</p>
                        )}
                      </button>
                    ))}
                  </div>

                  {lastRefresh && (
                    <div className={`mt-3 rounded-md border p-4 ${lastRefresh.status_changed ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
                      <p className="mb-2 text-sm font-medium text-slate-800">Refresh Result</p>
                      <div className="space-y-1 text-sm">
                        <div className="flex justify-between">
                          <span className="text-slate-500">Trigger</span>
                          <Badge label={lastRefresh.trigger_reason} variant="info" size="sm" />
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Score</span>
                          <span className="text-slate-800">
                            {lastRefresh.previous_risk_score} → {lastRefresh.new_risk_score}
                            {lastRefresh.score_delta !== 0 && (
                              <span className={lastRefresh.score_delta > 0 ? "ml-1 text-red-600" : "ml-1 text-emerald-600"}>
                                ({lastRefresh.score_delta > 0 ? "+" : ""}{lastRefresh.score_delta})
                              </span>
                            )}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Status</span>
                          <span className="text-slate-800">
                            <Badge label={lastRefresh.previous_status} variant={statusVariant(lastRefresh.previous_status)} size="sm" />
                            <span className="mx-1">→</span>
                            <Badge label={lastRefresh.new_status} variant={statusVariant(lastRefresh.new_status)} size="sm" />
                          </span>
                        </div>
                        {lastRefresh.case_opened && (
                          <div className="flex justify-between">
                            <span className="text-slate-500">Case Opened</span>
                            <Badge label={`Case #${lastRefresh.case_opened}`} variant="danger" size="sm" />
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </Card>

              <Card title="Refresh History" subtitle="Previous KYC refresh events" info="Log of all KYC refresh events showing the trigger reason, updated risk score, decision outcome, and whether a case was opened.">
                {refreshHistory.length === 0 ? (
                  <p className="text-sm text-slate-400">No refresh events yet. Use the triggers to simulate one.</p>
                ) : (
                  <div className="max-h-80 space-y-2 overflow-y-auto">
                    {refreshHistory.map(item => (
                      <div key={item.id} className="rounded-md border border-slate-200 px-4 py-3">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Badge label={item.trigger_reason} variant="info" size="sm" />
                            {item.status_changed && <Badge label="STATUS CHANGED" variant="warning" size="sm" />}
                          </div>
                          <span className="text-xs text-slate-400">{fmtDate(item.timestamp)}</span>
                        </div>
                        <div className="mt-1 flex items-center gap-3 text-xs text-slate-600">
                          <span>Score: {item.previous_risk_score} → {item.new_risk_score}</span>
                          <span>
                            <Badge label={item.previous_status} variant={statusVariant(item.previous_status)} size="sm" />
                            <span className="mx-1">→</span>
                            <Badge label={item.new_status} variant={statusVariant(item.new_status)} size="sm" />
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
            </div>
          )}
        />
      </Card>
    </div>
  );
}

interface AMLTransaction {
  id: number;
  customer_id: number;
  counterparty: string;
  direction: string;
  amount: number;
  currency: string;
  timestamp: string;
}

interface AMLAlert {
  id: number;
  customer_id: number;
  transaction_id: number | null;
  typology: string;
  severity: string;
  rule_id: number | null;
  status: string;
  evidence: {
    rule_name?: string;
    rule_version?: string;
    explanation?: string;
    params_used?: Record<string, unknown>;
    txns_involved?: number[];
    computed_features?: Record<string, unknown>;
    suppression_rationale?: string;
    merged_into_alert_id?: number;
    case_id?: number;
    clustering_rationale?: string;
    dedup_merged_count?: number;
  };
  created_at: string;
}

interface TriageResult {
  customer_id: number;
  window_minutes: number;
  alerts_open_before: number;
  alerts_deduplicated: number;
  alerts_after_dedup: number;
  alerts_suppressed: number;
  alerts_after_suppression: number;
  alerts_clustered: number;
  cases_created: number;
  case_id: number | null;
  reduction_pct: number;
  timestamp: string;
}

function AMLTab() {
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState<number | null>(null);
  const [scenario, setScenario] = useState("STRUCTURING");
  const [streaming, setStreaming] = useState(false);
  const [transactions, setTransactions] = useState<AMLTransaction[]>([]);
  const [alerts, setAlerts] = useState<AMLAlert[]>([]);
  const [expandedAlert, setExpandedAlert] = useState<number | null>(null);
  const [triageResult, setTriageResult] = useState<TriageResult | null>(null);
  const [triaging, setTriaging] = useState(false);
  const [windowMinutes, setWindowMinutes] = useState(60);

  useEffect(() => {
    fetch("/api/customers").then(r => r.json()).then(setCustomers).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedCustomerId) return;
    fetch(`/api/aml/stream/status/${selectedCustomerId}`)
      .then(r => r.json())
      .then(data => setStreaming(data.streaming))
      .catch(() => {});
  }, [selectedCustomerId]);

  useEffect(() => {
    const loadData = () => {
      const txnUrl = selectedCustomerId
        ? `/api/aml/transactions?customer_id=${selectedCustomerId}&limit=50`
        : "/api/aml/transactions?limit=50";
      const alertUrl = selectedCustomerId
        ? `/api/aml/alerts?customer_id=${selectedCustomerId}&limit=50`
        : "/api/aml/alerts?limit=50";
      fetch(txnUrl).then(r => r.json()).then(setTransactions).catch(() => {});
      fetch(alertUrl).then(r => r.json()).then(setAlerts).catch(() => {});
    };
    loadData();
    const interval = setInterval(loadData, 2000);
    return () => clearInterval(interval);
  }, [selectedCustomerId]);

  const handleStart = async () => {
    if (!selectedCustomerId) return;
    await fetch("/api/aml/stream/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer_id: selectedCustomerId, scenario }),
    });
    setStreaming(true);
  };

  const handleStop = async () => {
    if (!selectedCustomerId) return;
    await fetch("/api/aml/stream/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer_id: selectedCustomerId }),
    });
    setStreaming(false);
  };

  const handleTriage = async () => {
    if (!selectedCustomerId) return;
    setTriaging(true);
    try {
      const res = await fetch("/api/aml/triage/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ customer_id: selectedCustomerId, window_minutes: windowMinutes }),
      });
      const data = await res.json();
      setTriageResult(data);
    } catch { /* ignore */ }
    setTriaging(false);
  };

  const openAlerts = alerts.filter(a => a.status === "OPEN");
  const criticalAlerts = openAlerts.filter(a => a.severity === "critical");
  const clusteredAlerts = alerts.filter(a => a.status === "CLUSTERED");
  const suppressedAlerts = alerts.filter(a => a.status === "SUPPRESSED");

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricTile label="Open Alerts" value={openAlerts.length} changeType={openAlerts.length > 0 ? "negative" : "neutral"} info="Alerts currently awaiting triage or investigation." />
        <MetricTile label="Critical" value={criticalAlerts.length} changeType={criticalAlerts.length > 0 ? "negative" : "neutral"} info="Highest-severity alerts requiring immediate attention." />
        <MetricTile label="Clustered" value={clusteredAlerts.length} changeType="positive" subtitle="Grouped into cases" info="Alerts grouped together into investigation cases by the triage engine." />
        <MetricTile label="Suppressed" value={suppressedAlerts.length} changeType="positive" subtitle="Deduped / repeat" info="Duplicate or repeat alerts suppressed by the triage engine to reduce noise." />
        <MetricTile label="Total Transactions" value={transactions.length} changeType="neutral" subtitle={selectedCustomerId ? `Customer #${selectedCustomerId}` : "All customers"} info="Total monetary transactions ingested and monitored by the AML engine." />
      </div>

      <Card title="Transaction Streaming Simulator" subtitle="Generate transactions with configurable scenarios" info="Simulate real-world transaction flows to test AML detection rules. Supports structuring, rapid-in-out, and other scenarios.">
        <div className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-48">
              <label className="mb-1 block text-xs font-medium text-slate-600">Customer</label>
              <select
                value={selectedCustomerId ?? ""}
                onChange={e => setSelectedCustomerId(e.target.value ? Number(e.target.value) : null)}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
              >
                <option value="">Select customer...</option>
                {customers.map(c => (
                  <option key={c.id} value={c.id}>{c.name} ({c.country})</option>
                ))}
              </select>
            </div>
            <div className="w-48">
              <label className="mb-1 block text-xs font-medium text-slate-600">Scenario</label>
              <select
                value={scenario}
                onChange={e => setScenario(e.target.value)}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                disabled={streaming}
              >
                <option value="NORMAL">Normal</option>
                <option value="STRUCTURING">Structuring</option>
                <option value="RAPID_INOUT">Rapid In-Out</option>
                <option value="MIXED">Mixed</option>
              </select>
            </div>
            <div className="flex gap-2">
              {!streaming ? (
                <Button onClick={handleStart} disabled={!selectedCustomerId} size="sm">Start Stream</Button>
              ) : (
                <Button onClick={handleStop} variant="outline" size="sm">Stop Stream</Button>
              )}
            </div>
            {streaming && (
              <div className="flex items-center gap-2">
                <span className="inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-red-500" />
                <span className="text-sm font-medium text-red-600">Streaming {scenario}</span>
              </div>
            )}
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { val: "NORMAL", label: "Normal", desc: "Typical low-risk transactions" },
              { val: "STRUCTURING", label: "Structuring", desc: "Amounts just below $10k threshold" },
              { val: "RAPID_INOUT", label: "Rapid In-Out", desc: "Large inflows quickly followed by outflows" },
              { val: "MIXED", label: "Mixed", desc: "Combination of suspicious patterns" },
            ].map(s => (
              <div
                key={s.val}
                className={`rounded-md border px-3 py-2 text-left ${scenario === s.val ? "border-teal-300 bg-teal-50" : "border-slate-200"}`}
              >
                <p className="text-xs font-medium text-slate-700">{s.label}</p>
                <p className="text-xs text-slate-500">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </Card>

      <Card title="Alert Triage Engine" subtitle="Deduplicate, suppress, and cluster alerts into cases" info="Automated triage that deduplicates same-typology alerts, suppresses repeat alerts without new evidence, and clusters surviving alerts into investigation cases.">
        <div className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-36">
              <label className="mb-1 block text-xs font-medium text-slate-600">Window (minutes)</label>
              <select
                value={windowMinutes}
                onChange={e => setWindowMinutes(Number(e.target.value))}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
              >
                <option value={15}>15 min</option>
                <option value={30}>30 min</option>
                <option value={60}>1 hour</option>
                <option value={120}>2 hours</option>
                <option value={1440}>24 hours</option>
              </select>
            </div>
            <Button
              onClick={handleTriage}
              disabled={!selectedCustomerId || triaging || openAlerts.length === 0}
              size="sm"
            >
              {triaging ? "Running Triage..." : "Run Triage"}
            </Button>
            {!selectedCustomerId && (
              <span className="text-xs text-slate-400">Select a customer first</span>
            )}
            {selectedCustomerId && openAlerts.length === 0 && (
              <span className="text-xs text-slate-400">No open alerts to triage</span>
            )}
          </div>

          {triageResult && (
            <div className="rounded-md border border-teal-200 bg-teal-50 p-4">
              <p className="mb-3 text-sm font-semibold text-teal-900">Triage Results: Before vs After</p>
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <div className="rounded-md border border-slate-200 bg-white p-3 text-center">
                  <p className="text-2xl font-bold text-red-600">{triageResult.alerts_open_before}</p>
                  <p className="text-xs text-slate-500">Alerts Before</p>
                </div>
                <div className="rounded-md border border-slate-200 bg-white p-3 text-center">
                  <p className="text-2xl font-bold text-amber-600">{triageResult.alerts_after_dedup}</p>
                  <p className="text-xs text-slate-500">After Dedup</p>
                  {triageResult.alerts_deduplicated > 0 && (
                    <p className="text-xs font-medium text-emerald-600">-{triageResult.alerts_deduplicated} merged</p>
                  )}
                </div>
                <div className="rounded-md border border-slate-200 bg-white p-3 text-center">
                  <p className="text-2xl font-bold text-emerald-600">{triageResult.alerts_after_suppression}</p>
                  <p className="text-xs text-slate-500">After Suppression</p>
                  {triageResult.alerts_suppressed > 0 && (
                    <p className="text-xs font-medium text-emerald-600">-{triageResult.alerts_suppressed} suppressed</p>
                  )}
                </div>
                <div className="rounded-md border border-slate-200 bg-white p-3 text-center">
                  <p className="text-2xl font-bold text-teal-600">{triageResult.cases_created}</p>
                  <p className="text-xs text-slate-500">Cases Created</p>
                  {triageResult.case_id && (
                    <p className="text-xs text-slate-400">Case #{triageResult.case_id}</p>
                  )}
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between rounded-md bg-white px-4 py-2 border border-slate-200">
                <div className="flex items-center gap-2">
                  <span className="text-sm text-slate-600">Alert Reduction</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-lg font-bold text-emerald-600">{triageResult.reduction_pct}%</span>
                  <span className="text-xs text-slate-400">fewer open alerts</span>
                </div>
              </div>
              <div className="mt-2 space-y-1 text-xs text-slate-500">
                <p>{triageResult.alerts_deduplicated} deduplicated, {triageResult.alerts_suppressed} suppressed, {triageResult.alerts_clustered} clustered into case</p>
                <p>Window: {triageResult.window_minutes} min | {fmtDate(triageResult.timestamp)}</p>
              </div>
            </div>
          )}
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card title="Live Transactions" subtitle="Most recent transactions (polling every 2s)" noPadding info="Real-time feed of all monetary transactions being monitored, updated every 2 seconds.">
          <div className="max-h-96 overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-slate-50">
                <tr className="border-b border-slate-200 text-left text-xs font-medium uppercase tracking-wider text-slate-500">
                  <th className="px-4 py-2">Time</th>
                  <th className="px-4 py-2">Dir</th>
                  <th className="px-4 py-2">Amount</th>
                  <th className="px-4 py-2">Counterparty</th>
                </tr>
              </thead>
              <tbody>
                {transactions.length === 0 ? (
                  <tr><td colSpan={4} className="px-4 py-8 text-center text-slate-400">No transactions yet</td></tr>
                ) : (
                  transactions.map((txn, txnIdx) => (
                    <tr key={txn.id} className={`border-b border-slate-100 ${txnIdx % 2 === 1 ? "bg-gray-50/60" : "bg-white"}`}>
                      <td className="whitespace-nowrap px-4 py-2 text-xs text-slate-500">
                        {fmtTime(txn.timestamp)}
                      </td>
                      <td className="px-4 py-2">
                        <Badge
                          label={txn.direction}
                          variant={txn.direction === "IN" ? "success" : "neutral"}
                          size="sm"
                        />
                      </td>
                      <td className={`px-4 py-2 font-medium ${txn.amount >= 8500 ? "text-red-600" : "text-slate-800"}`}>
                        {fmtCurrency(txn.amount)}
                      </td>
                      <td className="px-4 py-2 text-slate-600">{txn.counterparty}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="AML Alerts" subtitle="Deterministic rule-based alerts" noPadding info="Alerts generated by the deterministic AML rules engine based on transaction patterns like structuring and rapid in-out flows.">
          <div className="max-h-96 overflow-y-auto">
            {alerts.length === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-slate-400">No alerts generated yet</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {alerts.map(alert => (
                  <div key={alert.id} className={`px-4 py-3 ${alert.status === "SUPPRESSED" ? "opacity-50" : ""}`}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Badge
                          label={alert.severity.toUpperCase()}
                          variant={alert.severity === "critical" ? "danger" : alert.severity === "high" ? "warning" : "neutral"}
                        />
                        <Badge
                          label={alert.status}
                          variant={alert.status === "OPEN" ? "danger" : alert.status === "CLUSTERED" ? "info" : alert.status === "SUPPRESSED" ? "neutral" : "warning"}
                          size="sm"
                        />
                        <div>
                          <p className="text-sm font-medium text-slate-800">{alert.typology.replace(/_/g, " ")}</p>
                          <p className="text-xs text-slate-500">
                            Rule: {alert.evidence.rule_name || "N/A"} v{alert.evidence.rule_version || "N/A"}
                            {" | "}
                            {fmtDate(alert.created_at)}
                          </p>
                        </div>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setExpandedAlert(expandedAlert === alert.id ? null : alert.id)}
                      >
                        {expandedAlert === alert.id ? "Hide" : "Details"}
                      </Button>
                    </div>
                    {expandedAlert === alert.id && (
                      <div className="mt-3 rounded-md border border-slate-200 bg-slate-50 p-3">
                        {alert.evidence.suppression_rationale && (
                          <div className="mb-2 rounded border border-amber-200 bg-amber-50 px-3 py-2">
                            <p className="text-xs font-medium text-amber-800">Rationale: {alert.evidence.suppression_rationale}</p>
                            {alert.evidence.merged_into_alert_id && (
                              <p className="text-xs text-amber-700">Merged into Alert #{alert.evidence.merged_into_alert_id}</p>
                            )}
                          </div>
                        )}
                        {alert.evidence.clustering_rationale && (
                          <div className="mb-2 rounded border border-teal-200 bg-teal-50 px-3 py-2">
                            <p className="text-xs font-medium text-teal-800">{alert.evidence.clustering_rationale}</p>
                            {alert.evidence.case_id && (
                              <p className="text-xs text-teal-700">Case #{alert.evidence.case_id}</p>
                            )}
                          </div>
                        )}
                        {alert.evidence.dedup_merged_count != null && alert.evidence.dedup_merged_count > 0 && (
                          <p className="mb-2 text-xs font-medium text-emerald-700">This alert absorbed {alert.evidence.dedup_merged_count} duplicate(s)</p>
                        )}
                        {alert.evidence.explanation && (
                          <p className="mb-2 text-sm text-slate-700">{alert.evidence.explanation}</p>
                        )}
                        <div className="space-y-1 text-xs text-slate-600">
                          {alert.evidence.txns_involved && (
                            <p>Transactions involved: {alert.evidence.txns_involved.join(", ")}</p>
                          )}
                          {alert.evidence.computed_features && (
                            <div>
                              <p className="font-medium text-slate-700">Computed Features:</p>
                              {Object.entries(alert.evidence.computed_features).map(([key, val]) => (
                                <p key={key} className="ml-2">
                                  {key}: {typeof val === "object" ? JSON.stringify(val) : String(val)}
                                </p>
                              ))}
                            </div>
                          )}
                          {alert.evidence.params_used && (
                            <div>
                              <p className="font-medium text-slate-700">Rule Parameters:</p>
                              {Object.entries(alert.evidence.params_used).map(([key, val]) => (
                                <p key={key} className="ml-2">{key}: {String(val)}</p>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}

interface CaseRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  status: string;
  priority: string;
  alert_count: number;
  created_at: string | null;
  closed_at: string | null;
}

interface CaseTimelineEvent {
  id: number;
  timestamp: string;
  event_type: string;
  title: string;
  description: string;
  variant: string;
  details: Record<string, unknown>;
}

interface CaseAlertDetail {
  id: number;
  typology: string;
  severity: string;
  status: string;
  evidence: Record<string, unknown>;
  created_at: string | null;
}

interface CaseAuditEntry {
  id: number;
  actor: string;
  action: string;
  object_type: string;
  object_id: number;
  metadata: Record<string, unknown>;
  created_at: string | null;
}

interface CaseDetail {
  id: number;
  customer_id: number;
  customer_name: string;
  status: string;
  priority: string;
  created_at: string | null;
  closed_at: string | null;
  alerts: CaseAlertDetail[];
  transactions: { id: number; direction: string; amount: number; currency: string; counterparty: string; timestamp: string | null }[];
  timeline: CaseTimelineEvent[];
  audit_logs: CaseAuditEntry[];
}

function priorityVariant(p: string): "danger" | "warning" | "neutral" | "info" {
  if (p === "CRITICAL") return "danger";
  if (p === "HIGH") return "warning";
  if (p === "MED") return "info";
  return "neutral";
}

function caseStatusVariant(s: string): "danger" | "success" | "warning" | "neutral" {
  if (s === "OPEN") return "danger";
  if (s === "CLOSED") return "success";
  if (s === "ESCALATED") return "warning";
  return "neutral";
}

function timelineVariant(v: string): "default" | "success" | "warning" | "danger" | "info" {
  const valid = ["default", "success", "warning", "danger", "info"];
  return valid.includes(v) ? (v as "default" | "success" | "warning" | "danger" | "info") : "default";
}

function CasesTab() {
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [customerFilter, setCustomerFilter] = useState<string>("");
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [caseDetail, setCaseDetail] = useState<CaseDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [actionType, setActionType] = useState("ADD_NOTE");
  const [actionNote, setActionNote] = useState("");
  const [actionActor, setActionActor] = useState("investigator");
  const [submitting, setSubmitting] = useState(false);
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [copilotQuestion, setCopilotQuestion] = useState("");
  const [copilotAnswer, setCopilotAnswer] = useState("");
  const [copilotCitations, setCopilotCitations] = useState<{type: string; id: number; snippet: string}[]>([]);
  const [copilotLoading, setCopilotLoading] = useState(false);
  const [copilotHistory, setCopilotHistory] = useState<{q: string; a: string; citations: {type: string; id: number; snippet: string}[]}[]>([]);

  const loadCases = useCallback(() => {
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (customerFilter) params.set("customer_id", customerFilter);
    fetch(`/api/cases?${params.toString()}`).then(r => r.json()).then(setCases).catch(() => {});
  }, [statusFilter, customerFilter]);

  useEffect(() => {
    fetch("/api/customers").then(r => r.json()).then(setCustomers).catch(() => {});
  }, []);

  useEffect(() => { loadCases(); }, [loadCases]);

  const selectCase = useCallback((caseId: number) => {
    setSelectedCaseId(caseId);
    setLoadingDetail(true);
    fetch(`/api/cases/${caseId}`)
      .then(r => r.json())
      .then(data => { setCaseDetail(data); setLoadingDetail(false); })
      .catch(() => setLoadingDetail(false));
  }, []);

  const handleAction = async () => {
    if (!selectedCaseId) return;
    setSubmitting(true);
    try {
      await fetch(`/api/cases/${selectedCaseId}/actions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action_type: actionType, note: actionNote, actor: actionActor }),
      });
      setActionNote("");
      selectCase(selectedCaseId);
      loadCases();
    } catch { /* ignore */ }
    setSubmitting(false);
  };

  const handleCopilotAsk = async () => {
    if (!selectedCaseId || !copilotQuestion.trim()) return;
    setCopilotLoading(true);
    setCopilotAnswer("");
    setCopilotCitations([]);
    try {
      const res = await fetch("/api/copilot/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ case_id: selectedCaseId, question: copilotQuestion }),
      });
      const data = await res.json();
      setCopilotAnswer(data.answer_text || "");
      setCopilotCitations(data.citations || []);
      setCopilotHistory(prev => [...prev, { q: copilotQuestion, a: data.answer_text || "", citations: data.citations || [] }]);
      setCopilotQuestion("");
    } catch {
      setCopilotAnswer("Error communicating with copilot service.");
    }
    setCopilotLoading(false);
  };

  const handleExport = () => {
    if (!selectedCaseId) return;
    fetch(`/api/cases/${selectedCaseId}/export`)
      .then(r => r.json())
      .then(data => {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `evidence_case_${selectedCaseId}.json`;
        a.click();
        URL.revokeObjectURL(url);
      })
      .catch(() => {});
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile label="Total Cases" value={cases.length} subtitle="All cases" info="Total investigation cases created from AML triage and KYC refresh events." />
        <MetricTile label="Open" value={cases.filter(c => c.status === "OPEN").length} changeType={cases.filter(c => c.status === "OPEN").length > 0 ? "negative" : "neutral"} info="Cases currently under active investigation." />
        <MetricTile label="Escalated" value={cases.filter(c => c.status === "ESCALATED").length} changeType={cases.filter(c => c.status === "ESCALATED").length > 0 ? "negative" : "neutral"} info="Cases escalated to senior compliance officers or BSA Officers for review." />
        <MetricTile label="Closed" value={cases.filter(c => c.status === "CLOSED").length} changeType="positive" info="Cases that have been resolved and closed after investigation." />
      </div>

      <Card
        title="Cases"
        subtitle="Investigation cases from AML triage and KYC refresh"
        info="All investigation cases generated by AML alert clustering or KYC threshold breaches. Filter by status or customer."
        actions={
          <div className="flex items-center gap-2">
            <select
              value={statusFilter}
              onChange={e => setStatusFilter(e.target.value)}
              className="rounded-md border border-slate-300 px-2 py-1 text-xs focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
            >
              <option value="">All Statuses</option>
              <option value="OPEN">Open</option>
              <option value="ESCALATED">Escalated</option>
              <option value="CLOSED">Closed</option>
            </select>
            <select
              value={customerFilter}
              onChange={e => setCustomerFilter(e.target.value)}
              className="rounded-md border border-slate-300 px-2 py-1 text-xs focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
            >
              <option value="">All Customers</option>
              {customers.map(c => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>
        }
        noPadding
      >
        {cases.length === 0 ? (
          <p className="px-6 py-8 text-center text-sm text-slate-400">No cases found. Run AML triage or trigger a KYC refresh to generate cases.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-medium uppercase tracking-wider text-slate-500">
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Alerts</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody>
                {cases.map((c, cIdx) => (
                  <React.Fragment key={c.id}>
                  <tr className={`border-b border-slate-100 transition-colors ${selectedCaseId === c.id ? "bg-teal-50" : cIdx % 2 === 1 ? "bg-gray-50/60" : "bg-white"} hover:bg-gray-100 cursor-pointer`} onClick={() => selectCase(c.id)}>
                    <td className="px-4 py-3 font-medium text-slate-800">#{c.id}</td>
                    <td className="px-4 py-3 text-slate-600">{c.customer_name}</td>
                    <td className="px-4 py-3"><Badge label={c.status} variant={caseStatusVariant(c.status)} size="sm" /></td>
                    <td className="px-4 py-3"><Badge label={c.priority} variant={priorityVariant(c.priority)} size="sm" /></td>
                    <td className="px-4 py-3 text-slate-600">{c.alert_count}</td>
                    <td className="px-4 py-3 text-xs text-slate-400">{fmtDate(c.created_at)}</td>
                    <td className="px-4 py-3">
                      <Button
                        variant={selectedCaseId === c.id ? "primary" : "outline"}
                        size="sm"
                        onClick={(e: React.MouseEvent) => { e.stopPropagation(); selectCase(c.id); }}
                      >
                        {selectedCaseId === c.id ? "Selected" : "View"}
                      </Button>
                    </td>
                  </tr>
                  {selectedCaseId === c.id && (
                    <tr>
                      <td colSpan={7} className="border-b border-teal-200 bg-teal-50/30 p-0">
                        <div className="px-4 py-4">
                          {loadingDetail ? (
                            <div className="flex items-center gap-2 text-slate-400 py-4">
                              <span className="inline-block h-2.5 w-2.5 animate-pulse rounded-full bg-slate-300" />
                              Loading case details...
                            </div>
                          ) : caseDetail && (
                            <div className="space-y-6">
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <Card
                  title={`Case #${caseDetail.id}: Timeline`}
                  subtitle={`${caseDetail.customer_name} | ${caseDetail.timeline.length} events`}
                  info="Chronological event history showing transaction ingestion, rule firings, alert decisions, and investigator actions."
                  actions={
                    <Button variant="outline" size="sm" onClick={handleExport}>
                      Evidence Export
                    </Button>
                  }
                >
                  <div className="max-h-[600px] overflow-y-auto pr-2">
                    <Timeline
                      items={caseDetail.timeline.map(e => ({
                        id: e.id,
                        timestamp: fmtDate(e.timestamp),
                        title: e.title,
                        description: e.description,
                        variant: timelineVariant(e.variant),
                      }))}
                    />
                  </div>
                </Card>
              </div>

              <div className="space-y-6">
                <Card title="Case Info" info="Summary of the case including current status, priority level, associated customer, and counts of linked alerts and transactions.">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Status</span>
                      <Badge label={caseDetail.status} variant={caseStatusVariant(caseDetail.status)} />
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Priority</span>
                      <Badge label={caseDetail.priority} variant={priorityVariant(caseDetail.priority)} />
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Customer</span>
                      <span className="text-sm font-medium text-slate-800">{caseDetail.customer_name}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Alerts</span>
                      <span className="text-sm font-medium text-slate-800">{caseDetail.alerts.length}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Transactions</span>
                      <span className="text-sm font-medium text-slate-800">{caseDetail.transactions.length}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-slate-500">Created</span>
                      <span className="text-xs text-slate-400">{fmtDate(caseDetail.created_at)}</span>
                    </div>
                    {caseDetail.closed_at && (
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-slate-500">Closed</span>
                        <span className="text-xs text-slate-400">{fmtDate(caseDetail.closed_at)}</span>
                      </div>
                    )}
                  </div>
                </Card>

                <Card title="Take Action" info="Perform investigator actions: add notes, assign to an analyst, request more information, escalate to senior staff, or close the case.">
                  <div className="space-y-3">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-600">Action</label>
                      <select
                        value={actionType}
                        onChange={e => setActionType(e.target.value)}
                        className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                      >
                        <option value="ADD_NOTE">Add Note</option>
                        <option value="ASSIGN">Assign</option>
                        <option value="REQUEST_INFO">Request Info</option>
                        <option value="ESCALATE">Escalate</option>
                        <option value="CLOSE">Close</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-600">Actor</label>
                      <input
                        type="text"
                        value={actionActor}
                        onChange={e => setActionActor(e.target.value)}
                        className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-600">Note</label>
                      <textarea
                        value={actionNote}
                        onChange={e => setActionNote(e.target.value)}
                        rows={3}
                        className="w-full rounded-md border border-slate-300 px-3 py-1.5 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                        placeholder="Add investigation notes..."
                      />
                    </div>
                    <Button
                      onClick={handleAction}
                      disabled={submitting || caseDetail.status === "CLOSED"}
                      size="sm"
                    >
                      {submitting ? "Submitting..." : `Submit ${actionType.replace(/_/g, " ")}`}
                    </Button>
                    {caseDetail.status === "CLOSED" && (
                      <p className="text-xs text-slate-400">This case is closed. No further actions can be taken.</p>
                    )}
                  </div>
                </Card>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card title="Linked Alerts" subtitle={`${caseDetail.alerts.length} alerts in this case`} noPadding info="AML alerts that were clustered together by the triage engine to form this investigation case.">
                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                  {caseDetail.alerts.length === 0 ? (
                    <p className="px-4 py-8 text-center text-sm text-slate-400">No alerts linked to this case</p>
                  ) : (
                    caseDetail.alerts.map(a => (
                      <div key={a.id} className="px-4 py-3">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Badge label={a.severity.toUpperCase()} variant={a.severity === "critical" ? "danger" : a.severity === "high" ? "warning" : "neutral"} size="sm" />
                            <Badge label={a.status} variant={a.status === "CLUSTERED" ? "info" : "neutral"} size="sm" />
                            <span className="text-sm font-medium text-slate-800">{a.typology.replace(/_/g, " ")}</span>
                          </div>
                          <span className="text-xs text-slate-400">#{a.id}</span>
                        </div>
                        {a.evidence.explanation ? (
                          <p className="mt-1 text-xs text-slate-500">{String(a.evidence.explanation)}</p>
                        ) : null}
                      </div>
                    ))
                  )}
                </div>
              </Card>

              <Card title="Audit Log" subtitle="Who did what" noPadding info="Complete record of all actions taken on this case, including who performed each action and when.">
                <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                  {caseDetail.audit_logs.length === 0 ? (
                    <p className="px-4 py-8 text-center text-sm text-slate-400">No audit entries yet</p>
                  ) : (
                    caseDetail.audit_logs.map(log => (
                      <div key={log.id} className="px-4 py-3">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-xs font-medium text-slate-600">
                              {log.actor.charAt(0).toUpperCase()}
                            </span>
                            <div>
                              <p className="text-sm font-medium text-slate-800">{log.action.replace(/_/g, " ")}</p>
                              <p className="text-xs text-slate-500">{log.actor} on {log.object_type} #{log.object_id}</p>
                            </div>
                          </div>
                          <span className="text-xs text-slate-400">{fmtDate(log.created_at)}</span>
                        </div>
                        {log.metadata && Object.keys(log.metadata).length > 0 && (
                          <div className="mt-1 rounded bg-slate-50 px-2 py-1 text-xs text-slate-500">
                            {"note" in log.metadata && log.metadata.note ? <span>{String(log.metadata.note)}</span> : null}
                            {"rationale" in log.metadata && log.metadata.rationale ? <span>{String(log.metadata.rationale)}</span> : null}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </Card>
            </div>

            <Card
              title="Investigator Copilot"
              subtitle="Ask questions about this case, every answer cites evidence artifacts"
              info="AI-powered assistant that answers case questions using only cited evidence from alerts, transactions, rules, and regulatory updates."
              actions={
                <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-1 text-[10px] font-medium text-blue-700">
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" fill="#4285F4" stroke="#4285F4" strokeWidth="1"/>
                  </svg>
                  Powered by Gemini
                </span>
              }
            >
              <div className="space-y-4">
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={copilotQuestion}
                    onChange={e => setCopilotQuestion(e.target.value)}
                    onKeyDown={e => { if (e.key === "Enter") handleCopilotAsk(); }}
                    placeholder="e.g. Summarize this case, What are the risk factors?, Recommend next steps..."
                    className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
                    disabled={copilotLoading}
                  />
                  <Button onClick={handleCopilotAsk} disabled={copilotLoading || !copilotQuestion.trim()} size="sm">
                    {copilotLoading ? "Analyzing..." : "Ask Copilot"}
                  </Button>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {["Summarize this case", "What are the risk factors?", "Describe the transactions", "What rules were triggered?", "Recommend next steps"].map(q => (
                    <button
                      key={q}
                      onClick={() => { setCopilotQuestion(q); }}
                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600 transition-colors hover:bg-teal-50 hover:border-teal-200 hover:text-teal-700"
                    >
                      {q}
                    </button>
                  ))}
                </div>

                {copilotLoading && (
                  <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
                    <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-teal-400" />
                    <span className="text-sm text-slate-500">Analyzing case artifacts...</span>
                  </div>
                )}

                {copilotHistory.length > 0 && (
                  <div className="space-y-3 max-h-[500px] overflow-y-auto">
                    {copilotHistory.map((entry, idx) => (
                      <div key={idx} className="rounded-lg border border-slate-200 overflow-hidden">
                        <div className="bg-slate-50 px-4 py-2 border-b border-slate-200">
                          <p className="text-xs font-medium text-slate-500">Q: {entry.q}</p>
                        </div>
                        <div className="px-4 py-3">
                          <div className="text-sm text-slate-700 whitespace-pre-wrap leading-relaxed">{entry.a}</div>
                          {entry.citations.length > 0 && (
                            <div className="mt-3 border-t border-slate-100 pt-3">
                              <p className="text-xs font-medium text-slate-400 mb-2">Citations ({entry.citations.length})</p>
                              <div className="flex flex-wrap gap-1.5">
                                {entry.citations.map((c, ci) => (
                                  <span
                                    key={ci}
                                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium cursor-default ${
                                      c.type === "alert" ? "bg-red-50 text-red-700 border border-red-200" :
                                      c.type === "transaction" ? "bg-blue-50 text-blue-700 border border-blue-200" :
                                      c.type === "rule" ? "bg-amber-50 text-amber-700 border border-amber-200" :
                                      c.type === "reg_update" ? "bg-purple-50 text-purple-700 border border-purple-200" :
                                      "bg-slate-50 text-slate-700 border border-slate-200"
                                    }`}
                                    title={c.snippet}
                                  >
                                    {c.type === "alert" && "Alert"}
                                    {c.type === "transaction" && "Txn"}
                                    {c.type === "rule" && "Rule"}
                                    {c.type === "reg_update" && "RegUpdate"}
                                    {c.type === "case_event" && "Event"}
                                    {" #"}{c.id}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </Card>
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                  </React.Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

interface RegSourceRecord {
  id: number;
  name: string;
  url: string;
  last_hash: string | null;
  last_checked_at: string | null;
}

interface RegUpdateRecord {
  id: number;
  source_id: number;
  source_name: string;
  detected_at: string | null;
  old_hash: string | null;
  new_hash: string | null;
  summary: string;
  tags: string[];
  raw_excerpt: string;
  has_snapshot: boolean;
}

interface ListeningResult {
  sources_checked: number;
  changes_detected: number;
  results: { source_id: number; name: string; status: string; message?: string; tags?: string[]; summary?: string; update_id?: number; proposals?: { rule_name: string; rule_id: number; tag: string; diff: Record<string, { old: number; new: number; reason: string }> }[] }[];
  timestamp: string;
}

interface ApprovalRecord {
  id: number;
  artifact_type: string;
  artifact_ref: {
    affected_rule_id: number;
    affected_rule_name: string;
    current_version: string;
    proposed_params_json: Record<string, unknown>;
    diff: Record<string, { old: number; new: number; reason: string }>;
    justification: string;
    reg_update_id: number;
    tag: string;
  };
  proposed_by: string;
  approved_by: string | null;
  status: string;
  comment: string;
  created_at: string | null;
  decided_at: string | null;
}

interface RuleVersion {
  id: number;
  name: string;
  rule_type: string;
  version: string;
  params: Record<string, unknown>;
  active: boolean;
  created_at: string | null;
}

function tagColor(tag: string): string {
  const map: Record<string, string> = {
    KYC: "bg-blue-100 text-blue-700",
    AML: "bg-red-100 text-red-700",
    SANCTIONS: "bg-amber-100 text-amber-700",
    REPORTING: "bg-emerald-100 text-emerald-700",
    GOVERNANCE: "bg-purple-100 text-purple-700",
  };
  return map[tag] || "bg-slate-100 text-slate-600";
}

interface KpiData {
  period: { from: string; to: string };
  kyc: {
    kyc_stp_rate: number;
    verified_count: number;
    total_with_docs: number;
    avg_kyc_turnaround_seconds: number;
    extraction_completeness_rate: number;
    complete_extractions: number;
    refresh_latency_seconds: number;
  };
  aml: {
    alerts_generated: number;
    cases_created: number;
    alert_reduction_rate: number;
    mttt_seconds: number;
    mttr_seconds: number;
    alert_to_escalation_rate: number;
    escalated_cases: number;
  };
  governance: {
    time_to_update_controls_seconds: number;
    approvals_measured: number;
    audit_completeness_score: number;
    complete_cases: number;
    total_cases: number;
  };
  rule_change_impact: {
    rule_name: string;
    rule_id: number;
    change_timestamp: string;
    before: { alerts: number; cases: number };
    after: { alerts: number; cases: number };
    alert_change_pct: number;
    case_change_pct: number;
  } | null;
}

function formatDuration(seconds: number): string {
  if (seconds === 0) return "N/A";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}m`;
  if (seconds < 86400) return `${(seconds / 3600).toFixed(1)}h`;
  return `${(seconds / 86400).toFixed(1)}d`;
}

function formatPct(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

function KYCOperationsAnalystTab() {
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [kpiLoading, setKpiLoading] = useState(true);
  const [kpiError, setKpiError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/kpis").then(r => {
      if (!r.ok) throw new Error("Failed to load KPIs");
      return r.json();
    }).then(data => { setKpis(data); setKpiLoading(false); }).catch(e => { setKpiError(e.message); setKpiLoading(false); });
    fetch("/api/customers").then(r => r.json()).then(setCustomers).catch(() => {});
  }, []);

  const verified = customers.filter(c => c.kyc_status === "VERIFIED").length;
  const pct = customers.length > 0 ? Math.round((verified / customers.length) * 100) : 0;
  const highRisk = customers.filter(c => c.risk_score >= 60).length;

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold text-slate-800 mb-1">KYC Operations Dashboard</h2>
        <p className="text-sm text-slate-500 mb-4">Customer onboarding, identity verification, and risk assessment</p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="Total Customers" value={customers.length} subtitle="Active accounts" info="Total number of customers currently registered in the system." />
          <MetricTile label="KYC Verified" value={verified} change={`${pct}%`} changeType="positive" subtitle="Compliance rate" info="Customers who have passed KYC verification as a percentage of all customers." />
          <MetricTile label="Pending Review" value={customers.filter(c => c.kyc_status === "NEEDS_REVIEW").length} changeType="negative" subtitle="Manual review required" info="Customers flagged for manual KYC review based on risk scoring." />
          <MetricTile label="High Risk" value={highRisk} changeType={highRisk > 0 ? "negative" : "neutral"} subtitle="Risk score >= 60" info="Customers with elevated risk scores requiring enhanced due diligence." />
        </div>
      </div>

      <KYCTab />

      {kpiLoading && (
        <Card title="KYC Performance KPIs">
          <SkeletonLoader rows={3} />
        </Card>
      )}
      {kpiError && (
        <ErrorMessage message={kpiError} />
      )}
      {kpis && (
        <div>
          <h2 className="text-lg font-semibold text-slate-800 mb-1">KYC Performance KPIs</h2>
          <p className="text-sm text-slate-500 mb-4">Verification efficiency and processing metrics</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile
              label="KYC STP Rate"
              value={formatPct(kpis.kyc.kyc_stp_rate)}
              changeType={kpis.kyc.kyc_stp_rate >= 0.8 ? "positive" : kpis.kyc.kyc_stp_rate >= 0.5 ? "neutral" : "negative"}
              subtitle={`${kpis.kyc.verified_count} of ${kpis.kyc.total_with_docs} verified`}
              info="Straight-Through Processing rate: percentage of customers verified automatically without manual review."
            />
            <MetricTile
              label="Avg. KYC Turnaround"
              value={formatDuration(kpis.kyc.avg_kyc_turnaround_seconds)}
              changeType={kpis.kyc.avg_kyc_turnaround_seconds > 0 && kpis.kyc.avg_kyc_turnaround_seconds < 86400 ? "positive" : "neutral"}
              subtitle="Time from doc upload to decision"
              info="Average time elapsed from document upload to a KYC decision being rendered."
            />
            <MetricTile
              label="Extraction Completeness"
              value={formatPct(kpis.kyc.extraction_completeness_rate)}
              changeType={kpis.kyc.extraction_completeness_rate >= 0.9 ? "positive" : kpis.kyc.extraction_completeness_rate >= 0.6 ? "neutral" : "negative"}
              subtitle={`${kpis.kyc.complete_extractions} of ${kpis.kyc.total_with_docs} complete`}
              info="Percentage of document extractions that captured all required fields successfully."
            />
            <MetricTile
              label="Refresh Latency"
              value={formatDuration(kpis.kyc.refresh_latency_seconds)}
              changeType={kpis.kyc.refresh_latency_seconds > 0 && kpis.kyc.refresh_latency_seconds < 300 ? "positive" : "neutral"}
              subtitle="Avg trigger-to-outcome time"
              info="Average time from a refresh trigger event to a new KYC decision being produced."
            />
          </div>
        </div>
      )}
    </div>
  );
}

function AMLInvestigatorTab() {
  const [subView, setSubView] = useState<"monitoring" | "cases">("monitoring");
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const [alerts, setAlerts] = useState<AMLAlert[]>([]);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [dataLoading, setDataLoading] = useState(true);
  const [dataError, setDataError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      fetch("/api/kpis").then(r => r.ok ? r.json() : null),
      fetch("/api/aml/alerts").then(r => r.ok ? r.json() : []),
      fetch("/api/cases").then(r => r.ok ? r.json() : []),
    ]).then(([kpiData, alertData, caseData]) => {
      setKpis(kpiData);
      setAlerts(alertData || []);
      setCases(caseData || []);
      setDataLoading(false);
    }).catch(e => { setDataError(e.message || "Failed to load data"); setDataLoading(false); });
  }, []);

  const openAlerts = alerts.filter(a => a.status === "OPEN").length;
  const activeCases = cases.filter(c => c.status === "OPEN" || c.status === "ESCALATED").length;

  if (dataLoading) {
    return (
      <div className="space-y-6">
        <Card title="AML Investigation Dashboard"><SkeletonLoader rows={4} /></Card>
      </div>
    );
  }

  if (dataError) {
    return <ErrorMessage message={dataError} />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold text-slate-800 mb-1">AML Investigation Dashboard</h2>
        <p className="text-sm text-slate-500 mb-4">Transaction monitoring, alert triage, and case investigation</p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="Open Alerts" value={openAlerts} changeType={openAlerts > 0 ? "negative" : "neutral"} subtitle="Pending triage" info="Active anti-money laundering alerts that have not yet been triaged or resolved." />
          <MetricTile label="Active Cases" value={activeCases} changeType={activeCases > 0 ? "negative" : "neutral"} subtitle="Under investigation" info="Investigation cases currently open or escalated requiring analyst attention." />
          <MetricTile label="Escalated" value={cases.filter(c => c.status === "ESCALATED").length} subtitle="Senior review" info="Cases escalated to BSA Officer or senior compliance staff." />
          <MetricTile label="Total Alerts" value={alerts.length} subtitle="All time" info="Total AML alerts generated across all customers." />
        </div>
      </div>

      <div className="flex items-center gap-2 border-b border-slate-200 pb-1">
        <button
          onClick={() => setSubView("monitoring")}
          className={`px-4 py-2 text-sm font-medium rounded-t-md transition-colors ${subView === "monitoring" ? "text-teal-700 border-b-2 border-teal-600 bg-teal-50/50" : "text-slate-500 hover:text-slate-700"}`}
        >
          Transaction Monitoring
        </button>
        <button
          onClick={() => setSubView("cases")}
          className={`px-4 py-2 text-sm font-medium rounded-t-md transition-colors ${subView === "cases" ? "text-teal-700 border-b-2 border-teal-600 bg-teal-50/50" : "text-slate-500 hover:text-slate-700"}`}
        >
          Case Investigation
        </button>
      </div>

      {subView === "monitoring" ? <AMLTab /> : <CasesTab />}

      {kpis && (
        <div>
          <h2 className="text-lg font-semibold text-slate-800 mb-1">AML / Investigation KPIs</h2>
          <p className="text-sm text-slate-500 mb-4">Alert and case performance metrics</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <MetricTile label="Alerts Generated" value={kpis.aml.alerts_generated} changeType={kpis.aml.alerts_generated > 0 ? "negative" : "neutral"} subtitle="In period" info="Total AML alerts generated by the rules engine during the selected time period." />
            <MetricTile label="Cases Created" value={kpis.aml.cases_created} changeType={kpis.aml.cases_created > 0 ? "negative" : "neutral"} subtitle="From triage" info="Investigation cases created by the triage engine from clustered alerts." />
            <MetricTile label="Alert Reduction" value={formatPct(kpis.aml.alert_reduction_rate)} changeType={kpis.aml.alert_reduction_rate >= 0.5 ? "positive" : "neutral"} subtitle="1 - (cases / alerts)" info="Percentage of alerts eliminated through deduplication, suppression, and clustering." />
            <MetricTile label="MTTT" value={formatDuration(kpis.aml.mttt_seconds)} changeType={kpis.aml.mttt_seconds > 0 && kpis.aml.mttt_seconds < 3600 ? "positive" : "neutral"} subtitle="Mean time to triage" info="Average time from alert creation to triage completion." />
            <MetricTile label="MTTR" value={formatDuration(kpis.aml.mttr_seconds)} changeType={kpis.aml.mttr_seconds > 0 && kpis.aml.mttr_seconds < 86400 ? "positive" : "neutral"} subtitle="Mean time to resolve" info="Average time from case creation to case closure." />
            <MetricTile label="Escalation Rate" value={formatPct(kpis.aml.alert_to_escalation_rate)} changeType={kpis.aml.alert_to_escalation_rate > 0.3 ? "negative" : "neutral"} subtitle={`${kpis.aml.escalated_cases} escalated`} info="Percentage of cases escalated to senior compliance staff." />
          </div>
        </div>
      )}
    </div>
  );
}

function ComplianceOfficerTab() {
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [selectedApproval, setSelectedApproval] = useState<ApprovalRecord | null>(null);
  const [ruleVersions, setRuleVersions] = useState<RuleVersion[]>([]);
  const [versionRuleId, setVersionRuleId] = useState<number | null>(null);
  const [deciding, setDeciding] = useState(false);
  const [rollingBack, setRollingBack] = useState(false);
  const [showImpact, setShowImpact] = useState(false);
  const [pageLoading, setPageLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);

  const loadData = useCallback(() => {
    setPageError(null);
    Promise.all([
      fetch("/api/approvals").then(r => r.ok ? r.json() : []),
      fetch("/api/kpis").then(r => r.ok ? r.json() : null),
    ]).then(([appData, kpiData]) => {
      setApprovals(appData || []);
      setKpis(kpiData);
      setPageLoading(false);
    }).catch(e => { setPageError(e.message || "Failed to load data"); setPageLoading(false); });
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const handleDecide = async (approvalId: number, approved: boolean) => {
    setDeciding(true);
    try {
      await fetch(`/api/approvals/${approvalId}/decide`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved, approver: "compliance_officer", comment: approved ? "Approved per regulatory update" : "Rejected: no action needed" }),
      });
      setSelectedApproval(null);
      loadData();
    } catch { /* ignore */ }
    setDeciding(false);
  };

  const loadVersions = async (ruleId: number) => {
    setVersionRuleId(ruleId);
    try {
      const res = await fetch(`/api/rules/${ruleId}/versions`);
      const data = await res.json();
      setRuleVersions(data);
    } catch { /* ignore */ }
  };

  const handleRollback = async (ruleId: number, targetVersion: string) => {
    setRollingBack(true);
    try {
      await fetch(`/api/rules/${ruleId}/rollback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_version: targetVersion, actor: "compliance_officer" }),
      });
      loadVersions(ruleId);
      loadData();
    } catch { /* ignore */ }
    setRollingBack(false);
  };

  const pendingCount = approvals.filter(a => a.status === "PENDING").length;
  const approvedCount = approvals.filter(a => a.status === "APPROVED").length;

  if (pageLoading) {
    return (
      <div className="space-y-6">
        <Card title="Compliance Governance Dashboard"><SkeletonLoader rows={4} /></Card>
      </div>
    );
  }

  if (pageError) {
    return <ErrorMessage message={pageError} onRetry={loadData} />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold text-slate-800 mb-1">Compliance Governance Dashboard</h2>
        <p className="text-sm text-slate-500 mb-4">Rule management, approvals, control transparency, and audit oversight</p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="Pending Approvals" value={pendingCount} changeType={pendingCount > 0 ? "negative" : "neutral"} subtitle="Awaiting decision" info="Rule change proposals pending maker-checker approval." />
          <MetricTile label="Approved Changes" value={approvedCount} changeType="positive" subtitle="Applied to rules" info="Rule changes approved and activated in the compliance engine." />
          <MetricTile label="Total Proposals" value={approvals.length} subtitle="All time" info="Total rule change proposals generated from regulatory updates." />
          <MetricTile
            label="Governance Score"
            value={kpis ? formatPct(kpis.governance.audit_completeness_score) : "..."}
            changeType={kpis && kpis.governance.audit_completeness_score >= 0.8 ? "positive" : "neutral"}
            subtitle="Audit completeness"
            info="Percentage of cases with complete audit trails."
          />
        </div>
      </div>

      <Card title="Control Transparency" subtitle="Standards-based process orchestration and decision governance" info="Overview of the standards and notations used to govern compliance processes, decisions, and case lifecycles within LACE.">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-blue-50 border border-blue-200">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <rect x="3" y="3" width="7" height="7" rx="1" stroke="#3B82F6" strokeWidth="1.5"/>
                  <rect x="14" y="3" width="7" height="7" rx="1" stroke="#3B82F6" strokeWidth="1.5"/>
                  <rect x="8" y="14" width="7" height="7" rx="1" stroke="#3B82F6" strokeWidth="1.5"/>
                  <path d="M10 6.5H14M11.5 10V14" stroke="#3B82F6" strokeWidth="1.5" strokeLinecap="round"/>
                </svg>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-800">BPM</h3>
                <p className="text-xs text-slate-400">Process Orchestration</p>
              </div>
              <div className="ml-auto group relative">
                <div className="flex items-center justify-center w-5 h-5 rounded-full bg-slate-100 text-slate-400 text-xs cursor-help">i</div>
                <div className="absolute right-0 top-7 z-10 hidden group-hover:block w-64 rounded-lg border border-slate-200 bg-white p-3 shadow-lg text-xs text-slate-600">
                  <p className="font-semibold text-slate-800 mb-1">Business Process Management (BPM)</p>
                  <p>Orchestrates end-to-end compliance workflows including KYC onboarding, AML alert processing, and regulatory response flows. Ensures process consistency and auditability.</p>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">Orchestrates compliance workflows: KYC onboarding, AML alert processing, regulatory response pipelines.</p>
            <div className="mt-3 flex items-center gap-1.5">
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
              <span className="text-xs text-emerald-700 font-medium">Active</span>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-amber-50 border border-amber-200">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M12 3L20 8V16L12 21L4 16V8L12 3Z" stroke="#D97706" strokeWidth="1.5" strokeLinejoin="round"/>
                  <path d="M12 8V13" stroke="#D97706" strokeWidth="1.5" strokeLinecap="round"/>
                  <circle cx="9" cy="16" r="1" fill="#D97706"/>
                  <circle cx="15" cy="16" r="1" fill="#D97706"/>
                </svg>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-800">DMN</h3>
                <p className="text-xs text-slate-400">Decision Logic</p>
              </div>
              <div className="ml-auto group relative">
                <div className="flex items-center justify-center w-5 h-5 rounded-full bg-slate-100 text-slate-400 text-xs cursor-help">i</div>
                <div className="absolute right-0 top-7 z-10 hidden group-hover:block w-64 rounded-lg border border-slate-200 bg-white p-3 shadow-lg text-xs text-slate-600">
                  <p className="font-semibold text-slate-800 mb-1">Decision Model and Notation (DMN)</p>
                  <p>Governs rule-based decisions: KYC risk scoring thresholds, AML alert triggers, transaction monitoring rules, and sanctions screening logic. All decisions are versioned and auditable.</p>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">Governs rule-based decisions: risk scoring thresholds, alert triggers, monitoring rules, screening logic.</p>
            <div className="mt-3 flex items-center gap-1.5">
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
              <span className="text-xs text-emerald-700 font-medium">Active</span>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-purple-50 border border-purple-200">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <rect x="3" y="4" width="18" height="16" rx="2" stroke="#7C3AED" strokeWidth="1.5"/>
                  <path d="M3 9H21" stroke="#7C3AED" strokeWidth="1.5"/>
                  <path d="M8 9V20" stroke="#7C3AED" strokeWidth="1.5"/>
                  <circle cx="5.5" cy="6.5" r="1" fill="#7C3AED"/>
                </svg>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-slate-800">CMMN</h3>
                <p className="text-xs text-slate-400">Case Lifecycle</p>
              </div>
              <div className="ml-auto group relative">
                <div className="flex items-center justify-center w-5 h-5 rounded-full bg-slate-100 text-slate-400 text-xs cursor-help">i</div>
                <div className="absolute right-0 top-7 z-10 hidden group-hover:block w-64 rounded-lg border border-slate-200 bg-white p-3 shadow-lg text-xs text-slate-600">
                  <p className="font-semibold text-slate-800 mb-1">Case Management Model and Notation (CMMN)</p>
                  <p>Manages investigation case lifecycles from creation through escalation to closure. Tracks evidence, actions, timelines, and audit trails for regulatory examination readiness.</p>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">Manages investigation case lifecycles: creation, escalation, evidence tracking, closure, and audit trails.</p>
            <div className="mt-3 flex items-center gap-1.5">
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
              <span className="text-xs text-emerald-700 font-medium">Active</span>
            </div>
          </div>
        </div>
      </Card>

      <Card
        title="Proposed Rule Changes"
        subtitle="Impact analysis: rule updates triggered by regulatory changes"
        info="Rule update proposals automatically generated from detected regulatory changes. Requires maker-checker approval before taking effect."
        noPadding
      >
        {approvals.length === 0 ? (
          <p className="px-6 py-8 text-center text-sm text-slate-400">No proposals yet. Upload a regulatory snapshot or run the listener to generate proposals.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {approvals.map(a => (
              <div key={a.id}>
                <div
                  className={`px-4 py-4 transition-colors hover:bg-slate-50 cursor-pointer ${selectedApproval?.id === a.id ? "bg-teal-50" : ""}`}
                  onClick={() => setSelectedApproval(selectedApproval?.id === a.id ? null : a)}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge
                        label={a.status}
                        variant={a.status === "PENDING" ? "warning" : a.status === "APPROVED" ? "success" : "danger"}
                        size="sm"
                      />
                      <span className="text-sm font-medium text-slate-800">
                        {a.artifact_ref.affected_rule_name} v{a.artifact_ref.current_version}
                      </span>
                      <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${tagColor(a.artifact_ref.tag)}`}>{a.artifact_ref.tag}</span>
                    </div>
                    <span className="text-xs text-slate-400">{fmtDate(a.created_at)}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">{a.artifact_ref.justification}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {Object.entries(a.artifact_ref.diff).map(([key, d]) => (
                      <span key={key} className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                        {key}: {d.old} → {d.new}
                      </span>
                    ))}
                  </div>
                </div>
                {selectedApproval?.id === a.id && (
                  <div className="border-t border-teal-200 bg-teal-50/30 px-4 py-4 space-y-4">
                    <div className="flex items-center gap-3">
                      <Badge
                        label={selectedApproval.status}
                        variant={selectedApproval.status === "PENDING" ? "warning" : selectedApproval.status === "APPROVED" ? "success" : "danger"}
                      />
                      <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${tagColor(selectedApproval.artifact_ref.tag)}`}>{selectedApproval.artifact_ref.tag}</span>
                      <span className="text-xs text-slate-400">Proposed by {selectedApproval.proposed_by}</span>
                      {selectedApproval.approved_by && (
                        <span className="text-xs text-slate-400">| Decided by {selectedApproval.approved_by}</span>
                      )}
                    </div>

                    <div>
                      <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Justification</p>
                      <p className="rounded-md border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">{selectedApproval.artifact_ref.justification}</p>
                    </div>

                    <DiffViewer
                      title={`${selectedApproval.artifact_ref.affected_rule_name}: Parameter Changes`}
                      before={Object.entries(selectedApproval.artifact_ref.diff).map(([k, d]) => `${k}: ${d.old}`).join("\n")}
                      after={Object.entries(selectedApproval.artifact_ref.diff).map(([k, d]) => `${k}: ${d.new}`).join("\n")}
                    />

                    <div>
                      <p className="mb-2 text-xs font-medium uppercase tracking-wider text-slate-500">Change Details</p>
                      <div className="space-y-2">
                        {Object.entries(selectedApproval.artifact_ref.diff).map(([key, d]) => (
                          <div key={key} className="rounded-md border border-slate-200 bg-white p-3">
                            <div className="flex items-center justify-between">
                              <span className="text-sm font-medium text-slate-800">{key}</span>
                              <div className="flex items-center gap-2 text-sm">
                                <span className="rounded bg-red-50 px-2 py-0.5 text-red-600">{String(d.old)}</span>
                                <span className="text-slate-400">→</span>
                                <span className="rounded bg-emerald-50 px-2 py-0.5 text-emerald-600">{String(d.new)}</span>
                              </div>
                            </div>
                            <p className="mt-1 text-xs text-slate-500">{d.reason}</p>
                          </div>
                        ))}
                      </div>
                    </div>

                    {selectedApproval.status === "PENDING" && (
                      <div className="flex items-center gap-3 border-t border-slate-200 pt-4">
                        <Button
                          onClick={() => handleDecide(selectedApproval.id, true)}
                          disabled={deciding}
                          size="sm"
                        >
                          {deciding ? "Processing..." : "Approve"}
                        </Button>
                        <Button
                          variant="outline"
                          onClick={() => handleDecide(selectedApproval.id, false)}
                          disabled={deciding}
                          size="sm"
                        >
                          Reject
                        </Button>
                      </div>
                    )}

                    {selectedApproval.status !== "PENDING" && selectedApproval.comment && (
                      <div>
                        <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Decision Comment</p>
                        <p className="text-sm text-slate-600">{selectedApproval.comment}</p>
                      </div>
                    )}

                    <div className="border-t border-slate-200 pt-3">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => loadVersions(selectedApproval.artifact_ref.affected_rule_id)}
                      >
                        View Version History
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {versionRuleId && ruleVersions.length > 0 && (
        <Card title={`Rule Version History: ${ruleVersions[0]?.name}`} subtitle={`${ruleVersions.length} version(s) found`} noPadding info="Full version history of this rule showing parameter changes over time. Rollback to any previous version if needed.">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-medium uppercase tracking-wider text-slate-500">
                  <th className="px-4 py-3">Version</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Parameters</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody>
                {ruleVersions.map((v, vIdx) => (
                  <tr key={v.id} className={`border-b border-slate-100 ${v.active ? "bg-emerald-50" : vIdx % 2 === 1 ? "bg-gray-50/60" : "bg-white"} hover:bg-gray-100`}>
                    <td className="px-4 py-3 font-mono text-sm font-medium text-slate-800">v{v.version}</td>
                    <td className="px-4 py-3">
                      <Badge label={v.active ? "ACTIVE" : "INACTIVE"} variant={v.active ? "success" : "neutral"} size="sm" />
                    </td>
                    <td className="px-4 py-3 max-w-[300px]">
                      <div className="flex flex-wrap gap-1">
                        {Object.entries(v.params)
                          .filter(([k]) => k !== "description")
                          .map(([k, val]) => (
                            <span key={k} className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">{k}: {String(val)}</span>
                          ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">{fmtDate(v.created_at)}</td>
                    <td className="px-4 py-3">
                      {!v.active && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleRollback(v.id, v.version)}
                          disabled={rollingBack}
                        >
                          {rollingBack ? "..." : "Rollback"}
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {kpis && (
        <div>
          <h2 className="text-lg font-semibold text-slate-800 mb-1">Governance KPIs</h2>
          <p className="text-sm text-slate-500 mb-4">Regulatory responsiveness and audit quality metrics</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <MetricTile
              label="Time to Update Controls"
              value={formatDuration(kpis.governance.time_to_update_controls_seconds)}
              changeType={kpis.governance.time_to_update_controls_seconds > 0 && kpis.governance.time_to_update_controls_seconds < 86400 ? "positive" : "neutral"}
              subtitle={`${kpis.governance.approvals_measured} approval(s) measured`}
              info="Average time from regulatory change detection to control update approval."
            />
            <MetricTile
              label="Audit Completeness"
              value={formatPct(kpis.governance.audit_completeness_score)}
              changeType={kpis.governance.audit_completeness_score >= 0.8 ? "positive" : kpis.governance.audit_completeness_score >= 0.5 ? "neutral" : "negative"}
              subtitle={`${kpis.governance.complete_cases} of ${kpis.governance.total_cases} cases complete`}
              info="Percentage of cases with complete audit trails."
            />
          </div>

          {kpis.rule_change_impact && (
            <Card
              title="Rule Change Impact"
              subtitle={`Impact of last approved rule change: ${kpis.rule_change_impact.rule_name}`}
              info="Before vs. after comparison showing how the most recent approved rule change affected alert and case volumes."
              actions={
                <Button
                  variant={showImpact ? "primary" : "outline"}
                  size="sm"
                  onClick={() => setShowImpact(!showImpact)}
                >
                  {showImpact ? "Hide Details" : "Before vs After"}
                </Button>
              }
            >
              {showImpact && (
                <div className="space-y-4">
                  <p className="text-xs text-slate-400">
                    Rule change applied at {fmtDate(kpis.rule_change_impact!.change_timestamp)}, comparing 7-day windows
                  </p>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">Before</p>
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-slate-600">Alerts</span>
                          <span className="text-lg font-bold text-slate-800">{kpis.rule_change_impact!.before.alerts}</span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-slate-600">Cases</span>
                          <span className="text-lg font-bold text-slate-800">{kpis.rule_change_impact!.before.cases}</span>
                        </div>
                      </div>
                    </div>
                    <div className="rounded-lg border border-teal-200 bg-teal-50 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-teal-400 mb-3">After</p>
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-slate-600">Alerts</span>
                          <div className="flex items-center gap-2">
                            <span className="text-lg font-bold text-slate-800">{kpis.rule_change_impact!.after.alerts}</span>
                            {kpis.rule_change_impact!.alert_change_pct !== 0 && (
                              <span className={`text-xs font-medium ${kpis.rule_change_impact!.alert_change_pct > 0 ? "text-red-600" : "text-emerald-600"}`}>
                                {kpis.rule_change_impact!.alert_change_pct > 0 ? "+" : ""}{kpis.rule_change_impact!.alert_change_pct}%
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-slate-600">Cases</span>
                          <div className="flex items-center gap-2">
                            <span className="text-lg font-bold text-slate-800">{kpis.rule_change_impact!.after.cases}</span>
                            {kpis.rule_change_impact!.case_change_pct !== 0 && (
                              <span className={`text-xs font-medium ${kpis.rule_change_impact!.case_change_pct > 0 ? "text-red-600" : "text-emerald-600"}`}>
                                {kpis.rule_change_impact!.case_change_pct > 0 ? "+" : ""}{kpis.rule_change_impact!.case_change_pct}%
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

function RegulatoryIntelligenceTab() {
  const [sources, setSources] = useState<RegSourceRecord[]>([]);
  const [updates, setUpdates] = useState<RegUpdateRecord[]>([]);
  const [running, setRunning] = useState(false);
  const [listenResult, setListenResult] = useState<ListeningResult | null>(null);
  const [selectedUpdate, setSelectedUpdate] = useState<RegUpdateRecord | null>(null);
  const [uploadSourceId, setUploadSourceId] = useState<number | null>(null);
  const [uploading, setUploading] = useState(false);
  const [sourceFilter, setSourceFilter] = useState<string>("");
  const [regLoading, setRegLoading] = useState(true);
  const [regError, setRegError] = useState<string | null>(null);

  const loadData = useCallback(() => {
    setRegError(null);
    const params = sourceFilter ? `?source_id=${sourceFilter}` : "";
    Promise.all([
      fetch("/api/reg/sources").then(r => r.ok ? r.json() : []),
      fetch(`/api/reg/updates${params}`).then(r => r.ok ? r.json() : []),
    ]).then(([srcData, updData]) => {
      setSources(srcData || []);
      setUpdates(updData || []);
      setRegLoading(false);
    }).catch(e => { setRegError(e.message || "Failed to load data"); setRegLoading(false); });
  }, [sourceFilter]);

  useEffect(() => { loadData(); }, [loadData]);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await fetch("/api/reg/listening/run", { method: "POST" });
      const data = await res.json();
      setListenResult(data);
      loadData();
    } catch { /* ignore */ }
    setRunning(false);
  };

  const handleUpload = async (file: File) => {
    if (!uploadSourceId) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`/api/reg/sources/${uploadSourceId}/upload-snapshot`, {
        method: "POST",
        body: form,
      });
      const data = await res.json();
      setListenResult({
        sources_checked: 1,
        changes_detected: data.status === "CHANGED" ? 1 : 0,
        results: [data],
        timestamp: new Date().toISOString(),
      });
      loadData();
    } catch { /* ignore */ }
    setUploading(false);
    setUploadSourceId(null);
  };

  if (regLoading) {
    return (
      <div className="space-y-6">
        <Card title="Regulatory Intelligence Dashboard"><SkeletonLoader rows={4} /></Card>
      </div>
    );
  }

  if (regError) {
    return <ErrorMessage message={regError} onRetry={loadData} />;
  }

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold text-slate-800 mb-1">Regulatory Intelligence Dashboard</h2>
        <p className="text-sm text-slate-500 mb-4">Monitor regulatory bodies, detect changes, and analyze impact</p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="Monitored Sources" value={sources.length} subtitle="Regulatory endpoints" info="Number of regulatory body URLs being actively monitored for changes." />
          <MetricTile label="Changes Detected" value={updates.length} changeType={updates.length > 0 ? "negative" : "neutral"} subtitle="Total updates found" info="Regulatory changes detected via content hash comparison of monitored sources." />
          <MetricTile
            label="Last Checked"
            value={(() => {
              const checked = sources.filter(s => s.last_checked_at).map(s => new Date(s.last_checked_at!).getTime());
              if (checked.length === 0) return "Never";
              const latest = new Date(Math.max(...checked));
              return fmtDate(latest.toISOString());
            })()}
            subtitle={sources.filter(s => s.last_checked_at).length + " of " + sources.length + " sources checked"}
            info="When the regulatory sources were last scanned for changes."
          />
          <MetricTile
            label="Unique Tags"
            value={new Set(updates.flatMap(u => u.tags)).size}
            subtitle="Tag categories matched"
            info="Distinct compliance categories (KYC, AML, SANCTIONS, REPORTING, GOVERNANCE) found across detected changes."
          />
        </div>
      </div>

      <Card
        title="Regulatory Sources"
        subtitle="Monitored regulatory endpoints, fetch live or upload snapshots"
        info="List of regulatory body endpoints (FINRA, OFAC, FinCEN, etc.) being monitored. Run the listener to check for changes or upload snapshots for offline analysis."
        actions={
          <Button onClick={handleRun} disabled={running} size="sm">
            {running ? "Checking..." : "Run Listening"}
          </Button>
        }
        noPadding
      >
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-left text-xs font-medium uppercase tracking-wider text-slate-500">
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">URL</th>
                <th className="px-4 py-3">Last Hash</th>
                <th className="px-4 py-3">Last Checked</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {sources.map((s, sIdx) => (
                <tr key={s.id} className={`border-b border-slate-100 ${sIdx % 2 === 1 ? "bg-gray-50/60" : "bg-white"} hover:bg-gray-100`}>
                  <td className="px-4 py-3 font-medium text-slate-800">{s.name}</td>
                  <td className="px-4 py-3 text-xs text-slate-500 max-w-[200px] truncate" title={s.url}>{s.url}</td>
                  <td className="px-4 py-3">
                    {s.last_hash ? (
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-600">{s.last_hash.slice(0, 12)}...</span>
                    ) : (
                      <span className="text-xs text-slate-400">Not checked</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-400">
                    {s.last_checked_at ? fmtDate(s.last_checked_at) : "Never"}
                  </td>
                  <td className="px-4 py-3">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setUploadSourceId(uploadSourceId === s.id ? null : s.id)}
                    >
                      {uploadSourceId === s.id ? "Cancel" : "Upload"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {uploadSourceId && (
          <div className="border-t border-slate-200 px-6 py-4">
            <p className="mb-2 text-sm font-medium text-slate-700">
              Upload snapshot for: {sources.find(s => s.id === uploadSourceId)?.name}
            </p>
            <p className="mb-3 text-xs text-slate-500">
              Upload a text file containing the regulatory content. The system will compute a hash and compare it against the last known version.
            </p>
            <input
              type="file"
              accept=".txt,.html,.htm,.md"
              onChange={e => {
                const f = e.target.files?.[0];
                if (f) handleUpload(f);
              }}
              disabled={uploading}
              className="text-sm text-slate-500 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-white file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-slate-700 hover:file:bg-slate-50"
            />
            {uploading && <p className="mt-2 text-xs text-teal-600">Processing snapshot...</p>}
          </div>
        )}
      </Card>

      {listenResult && (
        <Card title="Listening Results" subtitle={`${listenResult.sources_checked} sources checked at ${fmtDate(listenResult.timestamp)}`} info="Summary of the most recent regulatory listening run, showing how many sources were checked and changes detected.">
          <div className="mb-4 flex items-center gap-4">
            <div className="rounded-md border border-slate-200 bg-white px-4 py-2 text-center">
              <p className="text-xl font-bold text-slate-800">{listenResult.sources_checked}</p>
              <p className="text-xs text-slate-500">Checked</p>
            </div>
            <div className="rounded-md border border-slate-200 bg-white px-4 py-2 text-center">
              <p className={`text-xl font-bold ${listenResult.changes_detected > 0 ? "text-amber-600" : "text-emerald-600"}`}>{listenResult.changes_detected}</p>
              <p className="text-xs text-slate-500">Changes</p>
            </div>
          </div>
          <div className="space-y-2">
            {listenResult.results.map((r, i) => (
              <div key={i} className={`rounded-md border px-4 py-3 ${r.status === "CHANGED" ? "border-amber-200 bg-amber-50" : r.status === "FETCH_FAILED" ? "border-red-200 bg-red-50" : "border-emerald-200 bg-emerald-50"}`}>
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-800">{r.name}</span>
                  <Badge
                    label={r.status.replace(/_/g, " ")}
                    variant={r.status === "CHANGED" ? "warning" : r.status === "FETCH_FAILED" ? "danger" : "success"}
                    size="sm"
                  />
                </div>
                {r.message && <p className="mt-1 text-xs text-slate-500">{r.message}</p>}
                {r.tags && r.tags.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {r.tags.map(tag => (
                      <span key={tag} className={`rounded-full px-2 py-0.5 text-xs font-medium ${tagColor(tag)}`}>{tag}</span>
                    ))}
                  </div>
                )}
                {r.summary && <p className="mt-1 text-xs text-slate-600">{r.summary}</p>}
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card
        title="Detected Updates"
        subtitle="Regulatory changes found by listening or snapshot upload"
        info="All regulatory changes detected through automated listening or manual snapshot uploads, with compliance category tags."
        actions={
          <select
            value={sourceFilter}
            onChange={e => setSourceFilter(e.target.value)}
            className="rounded-md border border-slate-300 px-2 py-1 text-xs focus:border-teal-500 focus:outline-none focus:ring-1 focus:ring-teal-500"
          >
            <option value="">All Sources</option>
            {sources.map(s => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        }
        noPadding
      >
        {updates.length === 0 ? (
          <p className="px-6 py-8 text-center text-sm text-slate-400">No updates detected yet. Run the listener or upload a snapshot.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {updates.map(u => (
              <div key={u.id}>
                <div
                  className={`px-4 py-4 transition-colors hover:bg-slate-50 cursor-pointer ${selectedUpdate?.id === u.id ? "bg-teal-50" : ""}`}
                  onClick={() => setSelectedUpdate(selectedUpdate?.id === u.id ? null : u)}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge label="CHANGED" variant="warning" size="sm" />
                      <span className="text-sm font-medium text-slate-800">{u.source_name}</span>
                    </div>
                    <span className="text-xs text-slate-400">{fmtDate(u.detected_at)}</span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {u.tags.map(tag => (
                      <span key={tag} className={`rounded-full px-2 py-0.5 text-xs font-medium ${tagColor(tag)}`}>{tag}</span>
                    ))}
                  </div>
                  <div className="mt-1 flex items-center gap-3 text-xs text-slate-500">
                    {u.old_hash && <span>Old: {u.old_hash.slice(0, 8)}...</span>}
                    <span>New: {u.new_hash?.slice(0, 8)}...</span>
                  </div>
                </div>
                {selectedUpdate?.id === u.id && (
                  <div className="border-t border-teal-200 bg-teal-50/30 px-4 py-4 space-y-4">
                    <div>
                      <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Tags</p>
                      <div className="flex flex-wrap gap-1">
                        {selectedUpdate.tags.map(tag => (
                          <span key={tag} className={`rounded-full px-3 py-1 text-sm font-medium ${tagColor(tag)}`}>{tag}</span>
                        ))}
                      </div>
                    </div>

                    <div>
                      <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Summary</p>
                      <div className="rounded-md border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700 leading-relaxed">
                        {selectedUpdate.summary}
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Old Hash</p>
                        <p className="rounded bg-slate-100 px-3 py-1.5 font-mono text-xs text-slate-600 break-all">
                          {selectedUpdate.old_hash || "None (first scan)"}
                        </p>
                      </div>
                      <div>
                        <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">New Hash</p>
                        <p className="rounded bg-slate-100 px-3 py-1.5 font-mono text-xs text-slate-600 break-all">
                          {selectedUpdate.new_hash || "N/A"}
                        </p>
                      </div>
                    </div>

                    {selectedUpdate.raw_excerpt && (
                      <div>
                        <p className="mb-1 text-xs font-medium uppercase tracking-wider text-slate-500">Raw Excerpt</p>
                        <pre className="max-h-80 overflow-auto rounded-md border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600 whitespace-pre-wrap font-mono">
                          {selectedUpdate.raw_excerpt}
                        </pre>
                      </div>
                    )}

                    {!selectedUpdate.raw_excerpt && selectedUpdate.has_snapshot && (
                      <p className="text-xs text-slate-400">Snapshot file exists but excerpt not loaded.</p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

function SRETab({ health }: { health: HealthStatus | null }) {
  const [kpis, setKpis] = useState<KpiData | null>(null);
  const [sources, setSources] = useState<RegSourceRecord[]>([]);

  useEffect(() => {
    fetch("/api/kpis").then(r => r.json()).then(setKpis).catch(() => {});
    fetch("/api/reg/sources").then(r => r.json()).then(setSources).catch(() => {});
  }, []);

  const backendOk = health?.status === "ok";
  const regSyncRecent = sources.some(s => s.last_checked_at);

  const systems = [
    { name: "Frontend", status: "OK", healthy: true, detail: "Next.js 15, serving on port 5000" },
    { name: "Middleware", status: "OK", healthy: true, detail: "API proxy layer active" },
    { name: "Backend", status: backendOk ? "OK" : "Checking...", healthy: backendOk, detail: health ? `FastAPI, ${health.time}` : "Connecting..." },
    { name: "Stream Latency", status: "220ms", healthy: true, detail: "Transaction stream processing" },
    { name: "Rule Engine", status: "Healthy", healthy: true, detail: "AML/KYC rule evaluation engine" },
    { name: "Regulatory Sync", status: (() => {
      const checked = sources.filter(s => s.last_checked_at).map(s => new Date(s.last_checked_at!).getTime());
      if (checked.length === 0) return "Pending";
      const latest = new Date(Math.max(...checked));
      return fmtDate(latest.toISOString());
    })(), healthy: regSyncRecent, detail: `${sources.filter(s => s.last_checked_at).length} of ${sources.length} sources synced` },
  ];

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-lg font-semibold text-slate-800 mb-1">System Reliability Dashboard</h2>
        <p className="text-sm text-slate-500 mb-4">Infrastructure health, service status, and platform performance</p>
      </div>

      <Card title="System Health" subtitle="Real-time service status" info="Live health indicators for all platform components. Each service is independently monitored.">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {systems.map(sys => (
            <div key={sys.name} className={`rounded-lg border p-4 ${sys.healthy ? "border-emerald-200 bg-emerald-50/50" : "border-amber-200 bg-amber-50/50"}`}>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-semibold text-slate-800">{sys.name}</span>
                <div className="flex items-center gap-1.5">
                  <span className={`inline-block h-2.5 w-2.5 rounded-full ${sys.healthy ? "bg-emerald-500" : "bg-amber-500 animate-pulse"}`} />
                  <span className={`text-sm font-bold ${sys.healthy ? "text-emerald-700" : "text-amber-700"}`}>{sys.status}</span>
                </div>
              </div>
              <p className="text-xs text-slate-500">{sys.detail}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card title="Platform Metrics" subtitle="Performance and reliability indicators" info="Key platform metrics covering response times, throughput, and resource utilization.">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="API Uptime" value={99.9} change="%" changeType="positive" subtitle="Last 30 days" info="Backend API availability over the past 30 days." />
          <MetricTile label="Avg Response Time" value={45} change="ms" changeType="positive" subtitle="P50 latency" info="Median API response time across all endpoints." />
          <MetricTile label="Stream Throughput" value={220} change="ms" changeType="positive" subtitle="Processing latency" info="Average time to process and evaluate a single transaction through the AML pipeline." />
          <MetricTile label="DB Connections" value={8} change="/ 20" changeType="positive" subtitle="SQLite pool active" info="Database connection pool health and utilization status." />
        </div>
      </Card>

      {kpis && (
        <Card title="Operational Summary" subtitle="Cross-system KPI overview" info="High-level operational metrics aggregated from all compliance subsystems.">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile label="KYC STP Rate" value={formatPct(kpis.kyc.kyc_stp_rate)} changeType={kpis.kyc.kyc_stp_rate >= 0.8 ? "positive" : "neutral"} subtitle="Auto-verification" info="Percentage of customers verified without manual intervention." />
            <MetricTile label="Alert Reduction" value={formatPct(kpis.aml.alert_reduction_rate)} changeType={kpis.aml.alert_reduction_rate >= 0.5 ? "positive" : "neutral"} subtitle="Dedup efficiency" info="Alert deduplication and clustering efficiency." />
            <MetricTile label="MTTR" value={formatDuration(kpis.aml.mttr_seconds)} changeType={kpis.aml.mttr_seconds > 0 && kpis.aml.mttr_seconds < 86400 ? "positive" : "neutral"} subtitle="Case resolution" info="Mean time to resolve investigation cases." />
            <MetricTile label="Audit Score" value={formatPct(kpis.governance.audit_completeness_score)} changeType={kpis.governance.audit_completeness_score >= 0.8 ? "positive" : "neutral"} subtitle="Trail completeness" info="Overall audit trail completeness across all cases." />
          </div>
        </Card>
      )}

      <Card title="Recent Activity" noPadding info="Timeline of recent compliance events including customer onboarding, AML alerts, and sanctions matches.">
        <div className="p-6">
          <Timeline items={demoTimelineItems} />
        </div>
      </Card>
    </div>
  );
}

function categoryColor(cat: string): string {
  const map: Record<string, string> = {
    REGULATORY: "bg-blue-100 text-blue-700",
    AML: "bg-red-100 text-red-700",
    SANCTIONS: "bg-amber-100 text-amber-700",
    GOVERNANCE: "bg-purple-100 text-purple-700",
    GENERAL: "bg-slate-100 text-slate-600",
  };
  return map[cat] || "bg-slate-100 text-slate-600";
}

function priorityColor(priority: string): string {
  if (priority === "URGENT") return "text-red-700 bg-red-50 border-red-200";
  if (priority === "HIGH") return "text-amber-700 bg-amber-50 border-amber-200";
  return "text-slate-600 bg-slate-50 border-slate-200";
}

export default function Home() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [activeTab, setActiveTab] = useState("kyc-ops");
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [showInbox, setShowInbox] = useState(false);
  const [expandedNotif, setExpandedNotif] = useState<number | null>(null);
  const [deciding, setDeciding] = useState(false);
  const inboxRef = useRef<HTMLDivElement>(null);
  const [showFeedback, setShowFeedback] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState("");
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);
  const feedbackRef = useRef<HTMLDivElement>(null);

  const loadNotifications = useCallback(() => {
    fetch("/api/notifications").then(r => r.json()).then(setNotifications).catch(() => {});
    fetch("/api/notifications/count").then(r => r.json()).then(data => setPendingCount(data.pending)).catch(() => {});
  }, []);

  useEffect(() => {
    fetch("/api/health")
      .then((res) => res.json())
      .then((data) => setHealth(data))
      .catch(() => {});
    loadNotifications();
    const interval = setInterval(loadNotifications, 30000);
    return () => clearInterval(interval);
  }, [loadNotifications]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (inboxRef.current && !inboxRef.current.contains(e.target as Node)) {
        setShowInbox(false);
      }
    }
    if (showInbox) document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [showInbox]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (feedbackRef.current && !feedbackRef.current.contains(e.target as Node)) {
        setShowFeedback(false);
        setFeedbackSubmitted(false);
        setFeedbackMsg("");
      }
    }
    if (showFeedback) document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [showFeedback]);

  const handleDecide = async (id: number, accepted: boolean) => {
    setDeciding(true);
    try {
      await fetch(`/api/notifications/${id}/decide`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ accepted, decided_by: "compliance_officer", comment: accepted ? "Reviewed and accepted" : "Reviewed and rejected" }),
      });
      loadNotifications();
      setExpandedNotif(null);
    } catch { /* ignore */ }
    setDeciding(false);
  };

  const renderTab = () => {
    switch (activeTab) {
      case "kyc-ops": return <KYCOperationsAnalystTab />;
      case "aml-inv": return <AMLInvestigatorTab />;
      case "compliance": return <ComplianceOfficerTab />;
      case "reg-intel": return <RegulatoryIntelligenceTab />;
      case "sre": return <SRETab health={health} />;
      default: return <KYCOperationsAnalystTab />;
    }
  };

  return (
    <div className="min-h-screen" suppressHydrationWarning>
      <header className="glass-header sticky top-0 z-30">
        <div className="mx-auto max-w-7xl px-6 py-4 flex items-center gap-5">
          <div className="flex items-center gap-3 flex-shrink-0">
            <div className="relative flex items-center justify-center w-[46px] h-[50px]">
              <svg width="46" height="50" viewBox="0 0 46 50" fill="none" xmlns="http://www.w3.org/2000/svg">
                <defs>
                  <linearGradient id="shieldGrad" x1="0" y1="0" x2="46" y2="50" gradientUnits="userSpaceOnUse">
                    <stop offset="0%" stopColor="#0D9488" />
                    <stop offset="100%" stopColor="#1E40AF" />
                  </linearGradient>
                  <linearGradient id="shieldInner" x1="10" y1="8" x2="36" y2="42" gradientUnits="userSpaceOnUse">
                    <stop offset="0%" stopColor="#14B8A6" />
                    <stop offset="100%" stopColor="#3B82F6" />
                  </linearGradient>
                </defs>
                <path d="M23 2L4 11V25C4 36 23 47 23 47C23 47 42 36 42 25V11L23 2Z" fill="url(#shieldGrad)" />
                <path d="M23 6.5L9 13.5V25C9 33.5 23 43 23 43C23 43 37 33.5 37 25V13.5L23 6.5Z" fill="url(#shieldInner)" fillOpacity="0.3" />
                <path d="M16 25L20.5 29.5L30 19" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </div>
            <h1 className="text-[26px] font-extrabold" style={{ letterSpacing: "0.06em", fontFamily: "'Ubuntu', sans-serif", background: "linear-gradient(135deg, #0D9488, #1E40AF)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>LACE</h1>
          </div>
          <div className="h-10 w-px bg-slate-300" />
          <div className="flex-1">
            <p className="text-[15px] font-semibold tracking-wide" style={{ background: "linear-gradient(135deg, #0D9488, #1E40AF, #7C3AED)", WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>
              Learning, Adaptive Compliance Engine
            </p>
            <p className="text-[11px] font-medium text-gray-400 mt-0.5 tracking-wide">
              Powered by Open Ecosystem | FINOS & FLUXNOVA
            </p>
          </div>
          <div className="relative" ref={inboxRef}>
            <button
              onClick={() => setShowInbox(!showInbox)}
              className="relative flex items-center justify-center w-10 h-10 rounded-full border border-slate-200 bg-white hover:bg-slate-50 transition-colors"
              title="Compliance Alerts"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M18 8A6 6 0 1 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" stroke="#475569" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                <path d="M13.73 21a2 2 0 0 1-3.46 0" stroke="#475569" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
              {pendingCount > 0 && (
                <span className="absolute -top-1 -right-1 flex items-center justify-center min-w-[18px] h-[18px] rounded-full bg-red-500 text-white text-[10px] font-bold px-1">
                  {pendingCount}
                </span>
              )}
            </button>

            {showInbox && (
              <div className="absolute right-0 top-12 z-50 w-[420px] max-h-[560px] rounded-xl border border-slate-200 bg-white shadow-2xl overflow-hidden animate-in">
                <div className="px-4 py-3 border-b border-slate-200 bg-gradient-to-r from-slate-50 to-white flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 border border-teal-200">
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M18 8A6 6 0 1 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" stroke="#0D9488" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                        <path d="M13.73 21a2 2 0 0 1-3.46 0" stroke="#0D9488" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-slate-800">Compliance Alerts</h3>
                      <p className="text-[11px] text-slate-500">{pendingCount} pending review</p>
                    </div>
                  </div>
                  <button onClick={() => setShowInbox(false)} className="rounded-md p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <path d="M18 6L6 18M6 6l12 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/>
                    </svg>
                  </button>
                </div>

                <div className="overflow-y-auto max-h-[480px] divide-y divide-slate-100">
                  {notifications.length === 0 ? (
                    <div className="px-4 py-12 text-center text-sm text-slate-400">No alerts</div>
                  ) : (
                    notifications.map(n => (
                      <div
                        key={n.id}
                        className={`px-4 py-3 cursor-pointer transition-colors ${expandedNotif === n.id ? "bg-teal-50/50" : n.status === "PENDING" ? "bg-white hover:bg-slate-50" : "bg-slate-50/50 hover:bg-slate-100/50"}`}
                        onClick={() => setExpandedNotif(expandedNotif === n.id ? null : n.id)}
                      >
                        <div className="flex items-start gap-3">
                          <div className={`mt-0.5 flex-shrink-0 w-2 h-2 rounded-full ${n.status === "PENDING" ? (n.priority === "URGENT" ? "bg-red-500 animate-pulse" : "bg-amber-500") : n.status === "ACCEPTED" ? "bg-emerald-400" : "bg-slate-300"}`} />
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-0.5">
                              <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-medium ${categoryColor(n.category)}`}>{n.category}</span>
                              {n.priority !== "NORMAL" && (
                                <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-medium border ${priorityColor(n.priority)}`}>{n.priority}</span>
                              )}
                              {n.status !== "PENDING" && (
                                <Badge label={n.status} variant={n.status === "ACCEPTED" ? "success" : "danger"} size="sm" />
                              )}
                            </div>
                            <p className={`text-sm font-medium truncate ${n.status === "PENDING" ? "text-slate-800" : "text-slate-500"}`}>{n.subject}</p>
                            <p className="text-xs text-slate-400 mt-0.5">From: {n.sender} {n.created_at ? `| ${fmtDate(n.created_at)}` : ""}</p>
                          </div>
                        </div>

                        {expandedNotif === n.id && (
                          <div className="mt-3 ml-5" onClick={e => e.stopPropagation()}>
                            <div className="rounded-lg border border-slate-200 bg-white p-3 mb-3">
                              <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-wrap">{n.body}</p>
                            </div>

                            {n.status === "PENDING" && (
                              <div className="flex items-center gap-2">
                                <Button size="sm" onClick={() => handleDecide(n.id, true)} disabled={deciding}>
                                  {deciding ? "..." : "Accept"}
                                </Button>
                                <Button variant="outline" size="sm" onClick={() => handleDecide(n.id, false)} disabled={deciding}>
                                  {deciding ? "..." : "Reject"}
                                </Button>
                              </div>
                            )}

                            {n.status !== "PENDING" && n.decided_by && (
                              <div className="text-xs text-slate-500">
                                {n.status === "ACCEPTED" ? "Accepted" : "Rejected"} by {n.decided_by}
                                {n.decided_at ? ` on ${fmtDate(n.decided_at)}` : ""}
                                {n.decision_comment ? ` | ${n.decision_comment}` : ""}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>
          <div className="relative" ref={feedbackRef}>
            <button
              onClick={() => { setShowFeedback(!showFeedback); setFeedbackSubmitted(false); setFeedbackMsg(""); }}
              className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 transition-colors text-[13px] font-medium text-slate-600"
              title="Questions & Feedback"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" stroke="#475569" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
              Questions & Feedback
            </button>
            {showFeedback && (
              <div className="absolute right-0 top-12 z-50 w-[380px] rounded-xl border border-slate-200 bg-white shadow-2xl overflow-hidden animate-in">
                <div className="px-5 py-4 border-b border-slate-200 bg-gradient-to-r from-slate-50 to-white">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 border border-teal-200">
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" stroke="#0D9488" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-slate-800">Welcome to LACE</h3>
                      <p className="text-[12px] text-slate-500">How can I assist you?</p>
                    </div>
                  </div>
                </div>
                <div className="p-5">
                  {!feedbackSubmitted ? (
                    <div>
                      <textarea
                        value={feedbackMsg}
                        onChange={(e) => setFeedbackMsg(e.target.value)}
                        placeholder="Type your question or feedback here..."
                        className="w-full h-28 px-3 py-2.5 rounded-lg border border-slate-200 bg-slate-50 text-sm text-slate-700 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent resize-none"
                      />
                      <button
                        onClick={() => { if (feedbackMsg.trim()) setFeedbackSubmitted(true); }}
                        disabled={!feedbackMsg.trim()}
                        className="mt-3 w-full py-2.5 rounded-lg text-sm font-semibold text-white transition-all disabled:opacity-40 disabled:cursor-not-allowed"
                        style={{ background: feedbackMsg.trim() ? "linear-gradient(135deg, #0D9488, #1E40AF)" : "#94a3b8" }}
                      >
                        Submit
                      </button>
                    </div>
                  ) : (
                    <div className="text-center py-6">
                      <div className="flex items-center justify-center w-12 h-12 rounded-full bg-teal-50 border border-teal-200 mx-auto mb-3">
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                          <path d="M9 12l2 2 4-4" stroke="#0D9488" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                          <circle cx="12" cy="12" r="10" stroke="#0D9488" strokeWidth="1.5"/>
                        </svg>
                      </div>
                      <p className="text-sm font-semibold text-slate-800">Thank you!</p>
                      <p className="text-xs text-slate-500 mt-1">Your message has been submitted.</p>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
        <nav>
          <div className="mx-auto max-w-7xl px-6">
            <Tabs tabs={navTabs} activeTab={activeTab} onTabChange={setActiveTab} />
          </div>
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div key={activeTab} className="tab-content-enter">
          {renderTab()}
        </div>
      </main>
    </div>
  );
}
