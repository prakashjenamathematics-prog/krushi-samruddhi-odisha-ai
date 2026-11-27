import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import api from "../services/api";
import { setAppLanguage } from "../i18n";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const { i18n } = useTranslation();

  // Authentication state
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [apiOnline, setApiOnline] = useState(true);

  // Global Administrative / Village Context (shared across Explorer, GIS, Weather, AI, and SATHI)
  const [districts, setDistricts] = useState([]);
  const [blocks, setBlocks] = useState([]);
  const [gps, setGps] = useState([]);
  const [villages, setVillages] = useState([]);
  const [loadingCascade, setLoadingCascade] = useState({
    districts: false,
    blocks: false,
    gps: false,
    villages: false,
  });

  const [selectedDistrictId, setSelectedDistrictId] = useState("");
  const [selectedBlockId, setSelectedBlockId] = useState("");
  const [selectedGpId, setSelectedGpId] = useState("");
  const [selectedVillage, setSelectedVillage] = useState(null);
  const loadingDistrictsRef = useRef(false);

  // Toast notification state
  const [toast, setToast] = useState(null);

  const notify = useCallback((message, type = "info") => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => {
      setToast((prev) => (prev ? null : null));
    }, 4200);
  }, []);

  const refreshProfile = useCallback(async () => {
    const token = localStorage.getItem("krushi_token") || sessionStorage.getItem("krushi_token");
    if (!token) {
      setUser(null);
      setAuthLoading(false);
      return;
    }
    try {
      const resp = await api.get("/auth/profile");
      if (resp.data?.status === "success") {
        const u = resp.data.data;
        setUser(u);
        if (u.preferred_language && !localStorage.getItem("krushi_lang_manual")) {
          setAppLanguage(u.preferred_language);
        }
      }
    } catch {
      setUser(null);
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const ensureDistricts = useCallback(async (force = false) => {
    if (loadingDistrictsRef.current) return false;
    loadingDistrictsRef.current = true;
    setLoadingCascade((prev) => ({ ...prev, districts: true }));
    try {
      const [hResp, dResp] = await Promise.all([
        api.get("/health").catch(() => ({ data: null })),
        api.get("/districts"),
      ]);
      if (hResp.data?.status === "healthy") {
        setApiOnline(true);
      }
      if (dResp.data?.status === "success" && Array.isArray(dResp.data.data)) {
        setDistricts(dResp.data.data);
        setApiOnline(true);
        return dResp.data.data.length > 0;
      }
      if (force) setApiOnline(false);
      return false;
    } catch {
      setApiOnline(false);
      return false;
    } finally {
      loadingDistrictsRef.current = false;
      setLoadingCascade((prev) => ({ ...prev, districts: false }));
    }
  }, []);

  // Auto-load & self-heal districts if backend was restarting during initial page load
  useEffect(() => {
    if (districts.length > 0) return;
    let active = true;
    let timerId = null;

    const attemptLoad = async (attempt = 0) => {
      if (!active) return;
      const ok = await ensureDistricts();
      if (!ok && active) {
        const delayMs = attempt < 3 ? 1500 : 4000;
        timerId = setTimeout(() => attemptLoad(attempt + 1), delayMs);
      }
    };

    attemptLoad(0);

    const onWindowRecover = () => {
      if (active) ensureDistricts();
    };
    window.addEventListener("focus", onWindowRecover);
    window.addEventListener("online", onWindowRecover);

    return () => {
      active = false;
      if (timerId) clearTimeout(timerId);
      window.removeEventListener("focus", onWindowRecover);
      window.removeEventListener("online", onWindowRecover);
    };
  }, [districts.length, ensureDistricts]);

  const selectDistrict = useCallback(async (did) => {
    const val = did ? String(did) : "";
    setSelectedDistrictId(val);
    setSelectedBlockId("");
    setSelectedGpId("");
    setSelectedVillage(null);
    setBlocks([]);
    setGps([]);
    setVillages([]);
    if (!val) return;
    setLoadingCascade((prev) => ({ ...prev, blocks: true }));
    try {
      let resp;
      try {
        resp = await api.get(`/blocks/district/${val}`);
      } catch {
        await new Promise((r) => setTimeout(r, 600));
        resp = await api.get(`/blocks/district/${val}`);
      }
      setBlocks(resp.data?.data || []);
    } catch {
      setBlocks([]);
    } finally {
      setLoadingCascade((prev) => ({ ...prev, blocks: false }));
    }
  }, []);

  const selectBlock = useCallback(async (bid) => {
    const val = bid ? String(bid) : "";
    setSelectedBlockId(val);
    setSelectedGpId("");
    setSelectedVillage(null);
    setGps([]);
    setVillages([]);
    if (!val) return;
    setLoadingCascade((prev) => ({ ...prev, gps: true }));
    try {
      let resp;
      try {
        resp = await api.get(`/gps/block/${val}`);
      } catch {
        await new Promise((r) => setTimeout(r, 600));
        resp = await api.get(`/gps/block/${val}`);
      }
      setGps(resp.data?.data || []);
    } catch {
      setGps([]);
    } finally {
      setLoadingCascade((prev) => ({ ...prev, gps: false }));
    }
  }, []);

  const selectGP = useCallback(async (gid) => {
    const val = gid ? String(gid) : "";
    setSelectedGpId(val);
    setSelectedVillage(null);
    setVillages([]);
    if (!val) return;
    setLoadingCascade((prev) => ({ ...prev, villages: true }));
    try {
      let resp;
      try {
        resp = await api.get(`/villages/gp/${val}`);
      } catch {
        await new Promise((r) => setTimeout(r, 600));
        resp = await api.get(`/villages/gp/${val}`);
      }
      const vList = resp.data?.data || [];
      setVillages(vList);
      if (vList.length > 0) {
        setSelectedVillage(vList[0]);
      }
    } catch {
      setVillages([]);
    } finally {
      setLoadingCascade((prev) => ({ ...prev, villages: false }));
    }
  }, []);

  const selectVillageFromMap = useCallback(async (v) => {
    if (!v) return;
    setSelectedVillage(v);
    const did = v.district_id ? String(v.district_id) : "";
    const bid = v.block_id ? String(v.block_id) : "";
    const gid = v.gp_id ? String(v.gp_id) : "";
    if (did) setSelectedDistrictId(did);
    if (bid) setSelectedBlockId(bid);
    if (gid) setSelectedGpId(gid);
    try {
      const [bRes, gRes, vRes] = await Promise.all([
        did ? api.get(`/blocks/district/${did}`).catch(() => ({ data: null })) : Promise.resolve({ data: null }),
        bid ? api.get(`/gps/block/${bid}`).catch(() => ({ data: null })) : Promise.resolve({ data: null }),
        gid ? api.get(`/villages/gp/${gid}`).catch(() => ({ data: null })) : Promise.resolve({ data: null }),
      ]);
      if (bRes.data?.data) setBlocks(bRes.data.data);
      if (gRes.data?.data) setGps(gRes.data.data);
      if (vRes.data?.data) setVillages(vRes.data.data);
    } catch {
      // ignore cascade sync failure; village is already selected
    }
  }, []);

  const login = async (username, password, remember = true) => {
    const resp = await api.post("/auth/login", { username, password });
    if (resp.data?.status === "success") {
      const { token, user: u } = resp.data;
      if (remember) {
        localStorage.setItem("krushi_token", token);
      } else {
        sessionStorage.setItem("krushi_token", token);
      }
      setUser(u);
      if (u.preferred_language) {
        setAppLanguage(u.preferred_language);
      }
      return u;
    }
    throw new Error(resp.data?.message || "Login failed");
  };

  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } catch {
      // ignore network error on logout
    }
    localStorage.removeItem("krushi_token");
    sessionStorage.removeItem("krushi_token");
    setUser(null);
  };

  const switchLanguage = (lang) => {
    localStorage.setItem("krushi_lang_manual", "1");
    setAppLanguage(lang);
  };

  const selectedDistrictObj = districts.find((d) => String(d.district_id) === String(selectedDistrictId)) || null;

  return (
    <AppContext.Provider
      value={{
        user,
        authLoading,
        apiOnline,
        login,
        logout,
        refreshProfile,
        language: i18n.language || "or",
        switchLanguage,
        districts,
        setDistricts,
        ensureDistricts,
        loadingCascade,
        blocks,
        gps,
        villages,
        selectedDistrictId,
        selectedDistrictObj,
        selectedBlockId,
        selectedGpId,
        selectedVillage,
        setSelectedVillage,
        selectVillageFromMap,
        selectDistrict,
        selectBlock,
        selectGP,
        toast,
        notify,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
