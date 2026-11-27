import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Plus, Edit2, Trash2, Search } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, LoadingState, Modal } from "../components/UI";

export default function AdminDataPage() {
  const { t } = useTranslation();
  const { user, districts, setDistricts, notify } = useApp();

  const canModify = user && ["Administrator", "Agricultural Officer"].includes(user.role_name);
  const canDelete = user && user.role_name === "Administrator";

  const [level, setLevel] = useState("villages");
  const [filterDistrict, setFilterDistrict] = useState("");
  const [filterBlock, setFilterBlock] = useState("");
  const [filterGp, setFilterGp] = useState("");
  const [blocksList, setBlocksList] = useState([]);
  const [gpsList, setGpsList] = useState([]);

  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [perPage, setPerPage] = useState(50);
  const [total, setTotal] = useState(0);
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editItem, setEditItem] = useState(null);
  const [form, setForm] = useState({});

  useEffect(() => {
    if (!filterDistrict) {
      setBlocksList([]);
      setFilterBlock("");
      return;
    }
    api.get(`/blocks/district/${filterDistrict}`).then((r) => setBlocksList(r.data?.data || []));
  }, [filterDistrict]);

  useEffect(() => {
    if (!filterBlock) {
      setGpsList([]);
      setFilterGp("");
      return;
    }
    api.get(`/gps/block/${filterBlock}`).then((r) => setGpsList(r.data?.data || []));
  }, [filterBlock]);

  const fetchData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      if (level === "districts") {
        const resp = await api.get(`/districts?q=${encodeURIComponent(query)}`);
        const d = resp.data?.data || [];
        setRows(d);
        setTotal(d.length);
      } else if (level === "blocks") {
        const resp = await api.get(`/blocks?district_id=${filterDistrict || ""}&q=${encodeURIComponent(query)}`);
        const d = resp.data?.data || [];
        setRows(d);
        setTotal(d.length);
      } else if (level === "gps") {
        const resp = await api.get(
          `/gram-panchayats?district_id=${filterDistrict || ""}&block_id=${filterBlock || ""}&q=${encodeURIComponent(query)}&page=${page}&per_page=${perPage}`
        );
        setRows(resp.data?.data || []);
        setTotal(resp.data?.total || 0);
      } else {
        const resp = await api.get(
          `/villages?district_id=${filterDistrict || ""}&block_id=${filterBlock || ""}&gp_id=${filterGp || ""}&q=${encodeURIComponent(query)}&page=${page}&per_page=${perPage}`
        );
        setRows(resp.data?.data || []);
        setTotal(resp.data?.total || 0);
      }
    } catch {
      setError("Failed to fetch administrative master records.");
    } finally {
      setLoading(false);
    }
  }, [level, filterDistrict, filterBlock, filterGp, query, page, perPage]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const openCreateModal = () => {
    setEditItem(null);
    setForm({
      district_id: filterDistrict || (districts[0]?.district_id ?? ""),
      block_id: filterBlock || (blocksList[0]?.block_id ?? ""),
      gp_id: filterGp || (gpsList[0]?.gp_id ?? ""),
      name_en: "",
      name_or: "",
      lgd_code: "",
      census_code: "",
      latitude: "",
      longitude: "",
    });
    setModalOpen(true);
  };

  const openEditModal = (row) => {
    setEditItem(row);
    setForm({
      district_id: row.district_id || filterDistrict || "",
      block_id: row.block_id || filterBlock || "",
      gp_id: row.gp_id || filterGp || "",
      name_en: row.district_name_en || row.block_name_en || row.gp_name_en || row.village_name_en || "",
      name_or: row.district_name_or || row.block_name_or || row.gp_name_or || row.village_name_or || "",
      lgd_code: row.lgd_district_code || row.lgd_block_code || row.lgd_gp_code || row.lgd_code || "",
      census_code: row.census_code || "",
      latitude: row.latitude ?? "",
      longitude: row.longitude ?? "",
    });
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      if (level === "districts") {
        const payload = {
          district_name_en: form.name_en,
          district_name_or: form.name_or,
          lgd_district_code: form.lgd_code,
          latitude: form.latitude,
          longitude: form.longitude,
        };
        if (editItem) await api.put(`/districts/${editItem.district_id}`, payload);
        else await api.post("/districts", payload);
        const dResp = await api.get("/districts");
        setDistricts(dResp.data?.data || []);
      } else if (level === "blocks") {
        const payload = {
          district_id: form.district_id,
          block_name_en: form.name_en,
          block_name_or: form.name_or,
          lgd_block_code: form.lgd_code,
        };
        if (editItem) await api.put(`/blocks/${editItem.block_id}`, payload);
        else await api.post("/blocks", payload);
      } else if (level === "gps") {
        const payload = {
          block_id: form.block_id,
          gp_name_en: form.name_en,
          gp_name_or: form.name_or,
          lgd_gp_code: form.lgd_code,
        };
        if (editItem) await api.put(`/gram-panchayats/${editItem.gp_id}`, payload);
        else await api.post("/gram-panchayats", payload);
      } else {
        const payload = {
          gp_id: form.gp_id,
          village_name_en: form.name_en,
          village_name_or: form.name_or,
          lgd_code: form.lgd_code,
          census_code: form.census_code,
          latitude: form.latitude,
          longitude: form.longitude,
        };
        if (editItem) await api.put(`/villages/${editItem.village_id}`, payload);
        else await api.post("/villages", payload);
      }
      setModalOpen(false);
      notify("Administrative record saved successfully.");
      fetchData();
    } catch (err) {
      setError(err.response?.data?.message || "Validation or constraint error while saving.");
    }
  };

  const handleDelete = async (row) => {
    if (!window.confirm("Confirm deletion? Child-record integrity constraints apply.")) return;
    try {
      if (level === "districts") await api.delete(`/districts/${row.district_id}`);
      else if (level === "blocks") await api.delete(`/blocks/${row.block_id}`);
      else if (level === "gps") await api.delete(`/gram-panchayats/${row.gp_id}`);
      else await api.delete(`/villages/${row.village_id}`);
      notify("Record deleted.");
      fetchData();
    } catch (err) {
      setError(err.response?.data?.message || "Cannot delete record with child dependencies.");
    }
  };

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("adminData.title")}</h2>
          <p>{t("adminData.subtitle")}</p>
        </div>
        {canModify && (
          <button type="button" className="ks-btn ks-btn-primary" onClick={openCreateModal}>
            <Plus size={16} />
            <span>{t("adminData.addRecord")}</span>
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-tabs">
        {[
          { k: "districts", label: `${t("app.district")} (30)` },
          { k: "blocks", label: t("app.block") },
          { k: "gps", label: t("app.gp") },
          { k: "villages", label: t("app.village") },
        ].map((tb) => (
          <button
            key={tb.k}
            type="button"
            className={`ks-tab ${level === tb.k ? "active" : ""}`}
            onClick={() => {
              setLevel(tb.k);
              setPage(1);
            }}
          >
            {tb.label}
          </button>
        ))}
      </div>

      <div className="ks-card">
        <div className="ks-form-grid" style={{ marginBottom: "16px" }}>
          {level !== "districts" && (
            <div className="ks-field">
              <label>{t("app.district")}</label>
              <select
                value={filterDistrict}
                onChange={(e) => {
                  setFilterDistrict(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">{t("app.allDistricts")}</option>
                {districts.map((d) => (
                  <option key={d.district_id} value={d.district_id}>
                    {d.district_name_en} — {d.district_name_or}
                  </option>
                ))}
              </select>
            </div>
          )}

          {(level === "gps" || level === "villages") && (
            <div className="ks-field">
              <label>{t("app.block")}</label>
              <select
                value={filterBlock}
                onChange={(e) => {
                  setFilterBlock(e.target.value);
                  setPage(1);
                }}
                disabled={!filterDistrict}
              >
                <option value="">{t("app.selectBlock")}</option>
                {blocksList.map((b) => (
                  <option key={b.block_id} value={b.block_id}>{b.block_name_en}</option>
                ))}
              </select>
            </div>
          )}

          {level === "villages" && (
            <div className="ks-field">
              <label>{t("app.gp")}</label>
              <select
                value={filterGp}
                onChange={(e) => {
                  setFilterGp(e.target.value);
                  setPage(1);
                }}
                disabled={!filterBlock}
              >
                <option value="">{t("app.selectGP")}</option>
                {gpsList.map((g) => (
                  <option key={g.gp_id} value={g.gp_id}>{g.gp_name_en}</option>
                ))}
              </select>
            </div>
          )}

          <div className="ks-field">
            <label>{t("app.search")}</label>
            <div style={{ position: "relative" }}>
              <input
                type="text"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
                placeholder={t("adminData.searchPlaceholder")}
              />
            </div>
          </div>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px", marginBottom: "10px", fontSize: "13px", color: "#64748b" }}>
          <span>{t("adminData.totalRecords")}: <strong>{total.toLocaleString()}</strong></span>
          {(level === "gps" || level === "villages") && (
            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
              <label style={{ fontSize: "12px" }}>Rows:</label>
              <select
                value={perPage}
                onChange={(e) => {
                  setPerPage(Number(e.target.value));
                  setPage(1);
                }}
                style={{ padding: "4px 8px", borderRadius: "6px", border: "1px solid #cbd5e1" }}
              >
                {[50, 100, 250, 500, 1000].map((n) => (
                  <option key={n} value={n}>{n} / page</option>
                ))}
              </select>
              <button
                type="button"
                className="ks-btn ks-btn-secondary ks-btn-sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
              >
                {t("adminData.prev")}
              </button>
              <span>
                {t("adminData.page")} {page} / {Math.max(1, Math.ceil(total / perPage)).toLocaleString()}
              </span>
              <button
                type="button"
                className="ks-btn ks-btn-secondary ks-btn-sm"
                disabled={page * perPage >= total}
                onClick={() => setPage((p) => p + 1)}
              >
                {t("adminData.next")}
              </button>
            </div>
          )}
        </div>

        {loading ? (
          <LoadingState />
        ) : rows.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>{t("app.englishName")}</th>
                  <th>{t("app.odiaName")}</th>
                  {level !== "districts" && <th>{t("app.district")}</th>}
                  {level === "villages" && <th>{t("app.gp")}</th>}
                  <th>{t("app.lgdCode")}</th>
                  {level === "villages" && <th>{t("app.censusCode")}</th>}
                  {canModify && <th>{t("app.actions")}</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const rowKey = r.village_id || r.gp_id || r.block_id || r.district_id;
                  const en = r.village_name_en || r.gp_name_en || r.block_name_en || r.district_name_en;
                  const orN = r.village_name_or || r.gp_name_or || r.block_name_or || r.district_name_or;
                  const lgd = r.lgd_code || r.lgd_gp_code || r.lgd_block_code || r.lgd_district_code || "—";
                  return (
                    <tr key={rowKey}>
                      <td>{rowKey}</td>
                      <td><strong>{en}</strong></td>
                      <td>{orN || "—"}</td>
                      {level !== "districts" && <td>{r.district_name_en || "—"}</td>}
                      {level === "villages" && <td>{r.gp_name_en || "—"}</td>}
                      <td>{lgd}</td>
                      {level === "villages" && <td>{r.census_code || "—"}</td>}
                      {canModify && (
                        <td>
                          <div style={{ display: "flex", gap: "6px" }}>
                            <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => openEditModal(r)}>
                              <Edit2 size={13} />
                            </button>
                            {canDelete && (
                              <button type="button" className="ks-btn ks-btn-danger ks-btn-sm" onClick={() => handleDelete(r)}>
                                <Trash2 size={13} />
                              </button>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        open={modalOpen}
        title={editItem ? t("adminData.editRecord") : t("adminData.addRecord")}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {level === "blocks" && (
            <div className="ks-field">
              <label>{t("app.district")}</label>
              <select
                value={form.district_id || ""}
                onChange={(e) => setForm({ ...form, district_id: e.target.value })}
                required
              >
                <option value="">{t("app.selectDistrict")}</option>
                {districts.map((d) => (
                  <option key={d.district_id} value={d.district_id}>{d.district_name_en}</option>
                ))}
              </select>
            </div>
          )}

          {level === "gps" && (
            <div className="ks-field">
              <label>Block ID</label>
              <input
                type="number"
                value={form.block_id || ""}
                onChange={(e) => setForm({ ...form, block_id: e.target.value })}
                required
              />
            </div>
          )}

          {level === "villages" && (
            <div className="ks-field">
              <label>Gram Panchayat ID</label>
              <input
                type="number"
                value={form.gp_id || ""}
                onChange={(e) => setForm({ ...form, gp_id: e.target.value })}
                required
              />
            </div>
          )}

          <div className="ks-field">
            <label>{t("app.englishName")}</label>
            <input
              type="text"
              value={form.name_en || ""}
              onChange={(e) => setForm({ ...form, name_en: e.target.value })}
              required
            />
          </div>

          <div className="ks-field">
            <label>{t("app.odiaName")}</label>
            <input
              type="text"
              value={form.name_or || ""}
              onChange={(e) => setForm({ ...form, name_or: e.target.value })}
            />
          </div>

          <div className="ks-form-grid">
            <div className="ks-field">
              <label>{t("app.lgdCode")} (Separate Identifier)</label>
              <input
                type="text"
                value={form.lgd_code || ""}
                onChange={(e) => setForm({ ...form, lgd_code: e.target.value })}
              />
            </div>
            {level === "villages" && (
              <div className="ks-field">
                <label>{t("app.censusCode")} (2011 Census)</label>
                <input
                  type="text"
                  value={form.census_code || ""}
                  onChange={(e) => setForm({ ...form, census_code: e.target.value })}
                />
              </div>
            )}
          </div>

          {(level === "districts" || level === "villages") && (
            <div className="ks-form-grid">
              <div className="ks-field">
                <label>Latitude (WGS84)</label>
                <input
                  type="number"
                  step="any"
                  value={form.latitude ?? ""}
                  onChange={(e) => setForm({ ...form, latitude: e.target.value })}
                />
              </div>
              <div className="ks-field">
                <label>Longitude (WGS84)</label>
                <input
                  type="number"
                  step="any"
                  value={form.longitude ?? ""}
                  onChange={(e) => setForm({ ...form, longitude: e.target.value })}
                />
              </div>
            </div>
          )}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "8px" }}>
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
