import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import enTranslation from "./locales/en/translation.json";
import orTranslation from "./locales/or/translation.json";

const savedLang = localStorage.getItem("krushi_lang") || "or";
document.documentElement.lang = savedLang;

i18n.use(initReactI18next).init({
  resources: {
    or: { translation: orTranslation },
    en: { translation: enTranslation },
  },
  lng: savedLang,
  fallbackLng: "en",
  interpolation: {
    escapeValue: false,
  },
});

export function setAppLanguage(lang) {
  const normalized = lang === "en" ? "en" : "or";
  i18n.changeLanguage(normalized);
  localStorage.setItem("krushi_lang", normalized);
  document.documentElement.lang = normalized;
}

export default i18n;
