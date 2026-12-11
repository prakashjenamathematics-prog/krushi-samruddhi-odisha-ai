import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  UserPlus,
  Edit2,
  RefreshCw,
  MessageSquareText,
  CheckCircle2,
  Clock,
  Inbox,
  Trash2,
} from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import {
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingState,
  Modal,
  PasswordInput,
  RoleBadge,
  StatusBadge,
} from "../components/UI";

export default function AdministrationPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const [searchParams, setSearchParams] = useSearchParams();
  const { districts, notify } = useApp();

  const initialTab = searchParams.get("tab") || "inquiries";
  const [tab, setTab] = useState(initialTab);
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [sysStatus, setSysStatus] = useState(null);
  const [logs, setLogs] = useState([]);
  const [inquiries, setInquiries] = useState([]);
  const [inquirySummary, setInquirySummary] = useState({
    total: 0,
    open_count: 0,
    in_progress_count: 0,
    resolved_count: 0,
  });
  const [inqStatusFilter, setInqStatusFilter] = useState("");
  const [inqDistrictFilter, setInqDistrictFilter] = useState("");
  const [inqSearch, setInqSearch] = useState("");
  const [activeInquiry, setActiveInquiry] = useState(null);
  const [inqEditStatus, setInqEditStatus] = useState("IN_PROGRESS");
  const [inqEditNotes, setInqEditNotes] = useState("");
  const [savingInq, setSavingInq] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editUser, setEditUser] = useState(null);
  const [userForm, setUserForm] = useState({
    username: "",
    email: "",
    password: "",
    full_name: "",
    full_name_or: "",
    phone: "",
    role_id: 4,
    district_id: "",
  });

  const loadAdminData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const [uRes, rRes, sRes, lRes, iRes] = await Promise.all([
        api.get("/admin/users"),
        api.get("/admin/roles"),
        api.get("/admin/system-status"),
        api.get("/admin/audit-logs?limit=100"),
        api.get("/admin/inquiries?limit=250").catch(() => ({ data: { data: [], summary: {} } })),
      ]);
      setUsers(uRes.data?.data || []);
      setRoles(rRes.data?.data || []);
      setSysStatus(sRes.data?.data || null);
      setLogs(lRes.data?.data || []);
      setInquiries(iRes.data?.data || []);
      setInquirySummary(
        iRes.data?.summary || { total: 0, open_count: 0, in_progress_count: 0, resolved_count: 0 }
      );
    } catch (err) {
      setError(err.response?.data?.message || "Failed to load administration data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  useEffect(() => {
    const paramTab = searchParams.get("tab");
    if (paramTab && ["inquiries", "users", "models", "system", "logs"].includes(paramTab)) {
      setTab(paramTab);
    }
  }, [searchParams]);

  const switchTab = (nextTab) => {
    setTab(nextTab);
    setSearchParams(nextTab === "inquiries" ? {} : { tab: nextTab }, { replace: true });
  };

  const openCreateUser = () => {
    setEditUser(null);
    setUserForm({
      username: "",
      email: "",
      password: "",
      full_name: "",
      full_name_or: "",
      phone: "",
      role_id: 4,
      district_id: "",
    });
    setModalOpen(true);
  };

  const openEditUser = (u) => {
    setEditUser(u);
    setUserForm({
      username: u.username,
      email: u.email,
      password: "",
      full_name: u.full_name,
      full_name_or: u.full_name_or || "",
      phone: u.phone || "",
      role_id: u.role_id,
      district_id: u.district_id || "",
    });
    setModalOpen(true);
  };

  const handleSaveUser = async (e) => {
    e.preventDefault();
    try {
      if (editUser) {
        await api.put(`/admin/users/${editUser.user_id}`, userForm);
      } else {
        await api.post("/admin/users", userForm);
      }
      setModalOpen(false);
      notify("User saved.");
      loadAdminData();
    } catch (err) {
      setError(err.response?.data?.message || "Unable to save user.");
    }
  };

  const handleToggleActive = async (u) => {
    try {
      await api.patch(`/admin/users/${u.user_id}/status`, { is_active: !u.is_active });
      notify("Account status updated.");
      loadAdminData();
    } catch (err) {
      setError(err.response?.data?.message || "Cannot modify user status.");
    }
  };

  const openInquiryModal = (inq) => {
    setActiveInquiry(inq);
    setInqEditStatus(inq.status || "OPEN");
    setInqEditNotes(inq.admin_notes || "");
  };

  const handleUpdateInquiry = async (e) => {
    e.preventDefault();
    if (!activeInquiry) return;
    try {
      setSavingInq(true);
      await api.patch(`/admin/inquiries/${activeInquiry.inquiry_id}`, {
        status: inqEditStatus,
        admin_notes: inqEditNotes,
      });
      setActiveInquiry(null);
      notify(isOr ? "କୃଷକ ଅନୁରୋଧ ଅପଡେଟ୍ ହୋଇଛି।" : "Farmer inquiry updated.");
      loadAdminData();
    } catch (err) {
      setError(err.response?.data?.message || "Unable to update inquiry.");
    } finally {
      setSavingInq(false);
    }
  };

  const handleQuickResolve = async (inq) => {
    try {
      await api.patch(`/admin/inquiries/${inq.inquiry_id}`, { status: "RESOLVED" });
      notify(isOr ? "ଅନୁରୋଧ ସମାଧାନ ଭାବେ ଚିହ୍ନିତ ହେଲା।" : "Inquiry marked as resolved.");
      loadAdminData();
    } catch (err) {
      setError(err.response?.data?.message || "Unable to resolve inquiry.");
    }
  };

  const handleDeleteInquiry = async (inq) => {
    try {
      await api.delete(`/admin/inquiries/${inq.inquiry_id}`);
      notify(isOr ? "ଅନୁରୋଧ ହଟାଗଲା।" : "Inquiry deleted.");
      loadAdminData();
    } catch (err) {
      setError(err.response?.data?.message || "Unable to delete inquiry.");
    }
  };

  const filteredInquiries = inquiries.filter((inq) => {
    if (inqStatusFilter && inq.status !== inqStatusFilter) return false;
    if (inqDistrictFilter && String(inq.district_id || "") !== String(inqDistrictFilter)) return false;
    if (inqSearch.trim()) {
      const q = inqSearch.trim().toLowerCase();
      const hay = [
        inq.reference_code,
        inq.full_name,
        inq.contact_info,
        inq.district_name_en,
        inq.district_name_or,
        inq.topic_label_en,
        inq.topic_label_or,
        inq.message,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (loading) return <LoadingState />;

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("admin.title")}</h2>
          <p>{t("admin.subtitle")}</p>
        </div>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button type="button" className="ks-btn ks-btn-secondary" onClick={loadAdminData}>
            <RefreshCw size={15} />
            <span>{t("app.refresh")}</span>
          </button>
          <button type="button" className="ks-btn ks-btn-primary" onClick={openCreateUser}>
            <UserPlus size={16} />
            <span>{t("admin.createUser")}</span>
          </button>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-tabs">
        {[
          {
            k: "inquiries",
            label: `${isOr ? "କୃଷକ ଅନୁରୋଧ" : "Farmer Inquiries"} (${inquirySummary.open_count} ${
              isOr ? "ନୂଆ" : "Open"
            })`,
          },
          { k: "users", label: t("admin.tabUsers") },
          { k: "models", label: t("admin.tabModels") },
          { k: "system", label: t("admin.tabSystem") },
          { k: "logs", label: t("admin.tabLogs") },
        ].map((tb) => (
          <button
            key={tb.k}
            type="button"
            className={`ks-tab ${tab === tb.k ? "active" : ""}`}
            onClick={() => switchTab(tb.k)}
          >
            {tb.label}
          </button>
        ))}
      </div>

      {tab === "inquiries" && (
        <div>
          <div className="ks-kpi-grid" style={{ marginBottom: "18px" }}>
            <KpiCard
              label={isOr ? "ମୋଟ କୃଷକ ଅନୁରୋଧ" : "Total Inquiries"}
              value={inquirySummary.total}
              icon={Inbox}
              tone="blue"
            />
            <KpiCard
              label={isOr ? "ନୂଆ / ବିଚାରାଧୀନ (Open)" : "Open Inquiries"}
              value={inquirySummary.open_count}
              icon={MessageSquareText}
              tone="red"
            />
            <KpiCard
              label={isOr ? "କାର୍ଯ୍ୟ ଚାଲିଛି" : "In Progress"}
              value={inquirySummary.in_progress_count}
              icon={Clock}
              tone="amber"
            />
            <KpiCard
              label={isOr ? "ସମାଧାନ ହୋଇଛି" : "Resolved"}
              value={inquirySummary.resolved_count}
              icon={CheckCircle2}
              tone="green"
            />
          </div>

          <div className="ks-card">
            <div className="ks-card-header">
              <h3>
                {isOr
                  ? `କୃଷକ ସହାୟତା ଓ ମତାମତ ତାଲିକା (${filteredInquiries.length})`
                  : `Farmer Support Inquiries & Feedback (${filteredInquiries.length})`}
              </h3>
            </div>

            <div className="ks-form-grid" style={{ marginBottom: "16px" }}>
              <div className="ks-field">
                <label>{t("app.status")}</label>
                <select value={inqStatusFilter} onChange={(e) => setInqStatusFilter(e.target.value)}>
                  <option value="">{isOr ? "ସମସ୍ତ ସ୍ଥିତି" : "All Statuses"}</option>
                  <option value="OPEN">{isOr ? "ନୂଆ (OPEN)" : "OPEN"}</option>
                  <option value="IN_PROGRESS">{isOr ? "କାର୍ଯ୍ୟ ଚାଲିଛି (IN_PROGRESS)" : "IN_PROGRESS"}</option>
                  <option value="RESOLVED">{isOr ? "ସମାଧାନ (RESOLVED)" : "RESOLVED"}</option>
                </select>
              </div>
              <div className="ks-field">
                <label>{t("app.district")}</label>
                <select value={inqDistrictFilter} onChange={(e) => setInqDistrictFilter(e.target.value)}>
                  <option value="">{t("app.allDistricts")}</option>
                  {districts.map((d) => (
                    <option key={d.district_id} value={d.district_id}>
                      {isOr && d.district_name_or
                        ? `${d.district_name_or} (${d.district_name_en})`
                        : d.district_name_en}
                    </option>
                  ))}
                </select>
              </div>
              <div className="ks-field">
                <label>{t("app.search")}</label>
                <input
                  type="text"
                  value={inqSearch}
                  onChange={(e) => setInqSearch(e.target.value)}
                  placeholder={
                    isOr ? "ନାମ, ରେଫରେନ୍ସ, ଜିଲ୍ଲା ବା ବାର୍ତ୍ତା ଖୋଜନ୍ତୁ..." : "Search name, reference, district, or message..."
                  }
                />
              </div>
            </div>

            {filteredInquiries.length === 0 ? (
              <EmptyState
                message={
                  isOr
                    ? "ବର୍ତ୍ତମାନ କୌଣସି କୃଷକ ଅନୁରୋଧ ଉପଲବ୍ଧ ନାହିଁ।"
                    : "No farmer support inquiries received yet."
                }
              />
            ) : (
              <div className="ks-table-wrap">
                <table className="ks-table">
                  <thead>
                    <tr>
                      <th>{isOr ? "ରେଫରେନ୍ସ ଓ ସମୟ" : "Ref & Date"}</th>
                      <th>{isOr ? "କୃଷକ ଓ ଯୋଗାଯୋଗ" : "Farmer & Contact"}</th>
                      <th>{isOr ? "ଜିଲ୍ଲା ଓ ବିଷୟ" : "District & Topic"}</th>
                      <th>{isOr ? "ବାର୍ତ୍ତା / ପ୍ରଶ୍ନ" : "Message"}</th>
                      <th>{t("app.status")}</th>
                      <th>{t("app.actions")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredInquiries.map((inq) => (
                      <tr key={inq.inquiry_id}>
                        <td style={{ whiteSpace: "nowrap" }}>
                          <strong style={{ color: "#0f3b2a" }}>{inq.reference_code}</strong>
                          <div style={{ fontSize: "11.5px", color: "#64776d", marginTop: "2px" }}>
                            {inq.created_at ? inq.created_at.slice(0, 16).replace("T", " ") : "—"}
                          </div>
                        </td>
                        <td>
                          <strong>{inq.full_name}</strong>
                          <div style={{ fontSize: "12px", color: "#465a50", marginTop: "2px" }}>
                            {inq.contact_info || (isOr ? "ଫୋନ୍/ଇମେଲ୍ ଦିଆଯାଇନାହିଁ" : "No contact provided")}
                          </div>
                        </td>
                        <td>
                          <strong>
                            {isOr && inq.district_name_or
                              ? inq.district_name_or
                              : inq.district_name_en || (isOr ? "ଓଡ଼ିଶା (ସାଧାରଣ)" : "Odisha (General)")}
                          </strong>
                          <div style={{ fontSize: "11.8px", color: "#64776d", marginTop: "2px" }}>
                            {isOr ? inq.topic_label_or : inq.topic_label_en}
                          </div>
                        </td>
                        <td style={{ maxWidth: "360px" }}>
                          <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.5 }}>{inq.message}</div>
                          {inq.admin_notes && (
                            <div
                              style={{
                                marginTop: "6px",
                                padding: "6px 9px",
                                borderRadius: "8px",
                                background: "#f2f7f4",
                                border: "1px solid #d5e5dc",
                                fontSize: "12px",
                                color: "#154e38",
                              }}
                            >
                              <strong>{isOr ? "ପ୍ରଶାସନ ଟିପ୍ପଣୀ:" : "Admin Note:"}</strong> {inq.admin_notes}
                            </div>
                          )}
                        </td>
                        <td>
                          <StatusBadge status={inq.status} />
                          {inq.reviewed_by && (
                            <div style={{ fontSize: "11px", color: "#64776d", marginTop: "4px" }}>
                              {isOr ? "ଯାଞ୍ଚ:" : "By:"} {inq.reviewed_by}
                            </div>
                          )}
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                            <button
                              type="button"
                              className="ks-btn ks-btn-secondary ks-btn-sm"
                              onClick={() => openInquiryModal(inq)}
                            >
                              <Edit2 size={13} />
                              <span>{isOr ? "ପରିଚାଳନା" : "Review"}</span>
                            </button>
                            {inq.status !== "RESOLVED" && (
                              <button
                                type="button"
                                className="ks-btn ks-btn-primary ks-btn-sm"
                                onClick={() => handleQuickResolve(inq)}
                              >
                                <CheckCircle2 size={13} />
                                <span>{isOr ? "ସମାଧାନ" : "Resolve"}</span>
                              </button>
                            )}
                            <button
                              type="button"
                              className="ks-btn ks-btn-danger ks-btn-sm"
                              onClick={() => handleDeleteInquiry(inq)}
                              title={t("app.delete")}
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "users" && (
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>Registered Platform Accounts ({users.length})</h3>
          </div>
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th>Username</th>
                  <th>Full Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Last Login</th>
                  <th>{t("app.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.user_id}>
                    <td><strong>{u.username}</strong></td>
                    <td>{u.full_name} {u.full_name_or ? `(${u.full_name_or})` : ""}</td>
                    <td>{u.email}</td>
                    <td><RoleBadge role={u.role_name} /></td>
                    <td><StatusBadge status={u.is_active ? "ACTIVE" : "INACTIVE"} /></td>
                    <td>{u.last_login_at ? u.last_login_at.slice(0, 16).replace("T", " ") : "—"}</td>
                    <td>
                      <div style={{ display: "flex", gap: "6px" }}>
                        <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => openEditUser(u)}>
                          <Edit2 size={13} />
                        </button>
                        <button
                          type="button"
                          className="ks-btn ks-btn-secondary ks-btn-sm"
                          onClick={() => handleToggleActive(u)}
                        >
                          {u.is_active ? t("admin.deactivate") : t("admin.activate")}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "models" && (
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("admin.tabModels")}</h3>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            {(sysStatus?.models || []).map((m) => (
              <div
                key={m.model_key}
                style={{
                  padding: "16px",
                  border: "1px solid #e2e8f0",
                  borderRadius: "10px",
                  background: "#f8fafc",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
                  <div>
                    <h4 style={{ fontSize: "15.5px" }}>{m.model_name}</h4>
                    <span style={{ fontSize: "12.5px", color: "#475569" }}>
                      {m.algorithm} • Version {m.version} • Dataset: {m.dataset_name}
                    </span>
                  </div>
                  <StatusBadge status={m.status} />
                </div>

                <div className="ks-kv-list" style={{ marginTop: "12px" }}>
                  <div className="ks-kv-item">
                    <span>Trained Samples</span>
                    <strong>{(m.trained_samples || 0).toLocaleString()}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>Model Artifact Size</span>
                    <strong>{m.model_size_mb ? `${m.model_size_mb} MB` : "—"}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>Artifact Verified on Disk</span>
                    <strong>{m.artifact_exists ? "YES" : "PENDING"}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>Last Trained</span>
                    <strong>{m.trained_at ? m.trained_at.slice(0, 16).replace("T", " ") : "—"}</strong>
                  </div>
                </div>
                <p style={{ marginTop: "8px", fontSize: "12px", color: "#64748b" }}>{m.limitations}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "system" && sysStatus && (
        <div className="ks-grid-2">
          <div className="ks-card">
            <div className="ks-card-header"><h3>Database & Spatial Infrastructure</h3></div>
            <div className="ks-kv-list">
              <div className="ks-kv-item">
                <span>Database Engine</span>
                <strong>{sysStatus.database?.engine || "MongoDB Atlas"} ({sysStatus.database?.version})</strong>
              </div>
              <div className="ks-kv-item">
                <span>Active Database</span>
                <strong>{sysStatus.database?.schema}</strong>
              </div>
              <div className="ks-kv-item">
                <span>GIS Shapefile</span>
                <strong>{sysStatus.gis?.shapefile_present ? "Verified Present" : "Missing"}</strong>
              </div>
              <div className="ks-kv-item">
                <span>Coordinate System</span>
                <strong>{sysStatus.gis?.target_crs}</strong>
              </div>
            </div>
          </div>

          <div className="ks-card">
            <div className="ks-card-header"><h3>RBAC Role Definitions</h3></div>
            <div className="ks-table-wrap">
              <table className="ks-table">
                <thead>
                  <tr>
                    <th>Role</th>
                    <th>Users</th>
                    <th>Scope</th>
                  </tr>
                </thead>
                <tbody>
                  {roles.map((r) => (
                    <tr key={r.role_id}>
                      <td><RoleBadge role={r.role_name} /></td>
                      <td>{r.user_count}</td>
                      <td>{r.description}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "logs" && (
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("admin.tabLogs")} ({logs.length})</h3>
          </div>
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Timestamp</th>
                  <th>User</th>
                  <th>Action</th>
                  <th>Module</th>
                  <th>Entity</th>
                  <th>IP</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((lg) => (
                  <tr key={lg.log_id}>
                    <td>{lg.log_id}</td>
                    <td>{lg.created_at?.slice(0, 19).replace("T", " ")}</td>
                    <td><strong>{lg.username_snapshot}</strong></td>
                    <td>{lg.action_type}</td>
                    <td>{lg.module_name}</td>
                    <td>{lg.entity_type ? `${lg.entity_type}:${lg.entity_id || ""}` : "—"}</td>
                    <td>{lg.ip_address}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Review / Update Farmer Inquiry Modal */}
      <Modal
        open={Boolean(activeInquiry)}
        title={
          activeInquiry
            ? `${isOr ? "କୃଷକ ଅନୁରୋଧ ପରିଚାଳନା" : "Review Farmer Inquiry"} — ${activeInquiry.reference_code}`
            : ""
        }
        onClose={() => setActiveInquiry(null)}
      >
        {activeInquiry && (
          <form onSubmit={handleUpdateInquiry} style={{ display: "flex", flexDirection: "column", gap: "13px" }}>
            <div className="ks-kv-list">
              <div className="ks-kv-item">
                <span>{isOr ? "କୃଷକଙ୍କ ନାମ" : "Farmer Name"}</span>
                <strong>{activeInquiry.full_name}</strong>
              </div>
              <div className="ks-kv-item">
                <span>{isOr ? "ଯୋଗାଯୋଗ" : "Contact"}</span>
                <strong>{activeInquiry.contact_info || "—"}</strong>
              </div>
              <div className="ks-kv-item">
                <span>{t("app.district")}</span>
                <strong>
                  {isOr && activeInquiry.district_name_or
                    ? activeInquiry.district_name_or
                    : activeInquiry.district_name_en || "Odisha"}
                </strong>
              </div>
              <div className="ks-kv-item">
                <span>{isOr ? "ବିଷୟ" : "Topic"}</span>
                <strong>{isOr ? activeInquiry.topic_label_or : activeInquiry.topic_label_en}</strong>
              </div>
            </div>

            <div
              style={{
                padding: "12px 14px",
                borderRadius: "10px",
                background: "#f7f9f6",
                border: "1px solid #dce4de",
                fontSize: "13.5px",
                color: "#102019",
                whiteSpace: "pre-wrap",
                lineHeight: 1.6,
              }}
            >
              {activeInquiry.message}
            </div>

            <div className="ks-field">
              <label>{t("app.status")}</label>
              <select value={inqEditStatus} onChange={(e) => setInqEditStatus(e.target.value)}>
                <option value="OPEN">OPEN</option>
                <option value="IN_PROGRESS">IN_PROGRESS</option>
                <option value="RESOLVED">RESOLVED</option>
              </select>
            </div>

            <div className="ks-field">
              <label>{isOr ? "ଅଧିକାରୀ / ପ୍ରଶାସନ ଟିପ୍ପଣୀ" : "Official Action / Resolution Notes"}</label>
              <textarea
                rows={3}
                value={inqEditNotes}
                onChange={(e) => setInqEditNotes(e.target.value)}
                placeholder={
                  isOr
                    ? "କୃଷକଙ୍କୁ ଦିଆଯାଇଥିବା ପରାମର୍ଶ ବା କାର୍ଯ୍ୟାନୁଷ୍ଠାନ ଲେଖନ୍ତୁ..."
                    : "Record follow-up actions, officer assignment, or resolution notes..."
                }
              />
            </div>

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "4px" }}>
              <button type="button" className="ks-btn ks-btn-secondary" onClick={() => setActiveInquiry(null)}>
                {t("app.cancel")}
              </button>
              <button type="submit" className="ks-btn ks-btn-primary" disabled={savingInq}>
                {savingInq ? "..." : t("app.save")}
              </button>
            </div>
          </form>
        )}
      </Modal>

      <Modal
        open={modalOpen}
        title={editUser ? "Edit User Account" : t("admin.createUser")}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSaveUser} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {!editUser && (
            <div className="ks-field">
              <label>Username</label>
              <input
                type="text"
                value={userForm.username}
                onChange={(e) => setUserForm({ ...userForm, username: e.target.value })}
                required
              />
            </div>
          )}

          <div className="ks-form-grid">
            <div className="ks-field">
              <label>Full Name (English)</label>
              <input
                type="text"
                value={userForm.full_name}
                onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })}
                required
              />
            </div>
            <div className="ks-field">
              <label>Full Name (Odia)</label>
              <input
                type="text"
                value={userForm.full_name_or}
                onChange={(e) => setUserForm({ ...userForm, full_name_or: e.target.value })}
              />
            </div>
          </div>

          <div className="ks-form-grid">
            <div className="ks-field">
              <label>Email</label>
              <input
                type="email"
                value={userForm.email}
                onChange={(e) => setUserForm({ ...userForm, email: e.target.value })}
                required
              />
            </div>
            <div className="ks-field">
              <label>Role</label>
              <select
                value={userForm.role_id}
                onChange={(e) => setUserForm({ ...userForm, role_id: Number(e.target.value) })}
              >
                {roles.map((r) => (
                  <option key={r.role_id} value={r.role_id}>{r.role_name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="ks-field">
            <label>Assigned District (Optional)</label>
            <select
              value={userForm.district_id}
              onChange={(e) => setUserForm({ ...userForm, district_id: e.target.value })}
            >
              <option value="">Statewide</option>
              {districts.map((d) => (
                <option key={d.district_id} value={d.district_id}>{d.district_name_en}</option>
              ))}
            </select>
          </div>

          <PasswordInput
            id="admin-user-pw"
            label={editUser ? "Reset Password (leave blank to keep unchanged)" : "Initial Password (min 8 chars)"}
            value={userForm.password}
            onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
            autoComplete="new-password"
            required={!editUser}
          />

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "6px" }}>
            <button type="button" className="ks-btn ks-btn-secondary" onClick={() => setModalOpen(false)}>
              {t("app.cancel")}
            </button>
            <button type="submit" className="ks-btn ks-btn-primary">{t("app.save")}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
