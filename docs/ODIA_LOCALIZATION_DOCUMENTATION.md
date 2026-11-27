# Odia Localization (`i18n`) Documentation — Krushi Samruddhi Odisha AI

## 1. Internationalization Architecture
Complete bilingual localization is implemented using **`i18next`** and **`react-i18next`**:
```text
PROJECT/frontend/src/i18n/
├── index.js
└── locales/
    ├── or/
    │   └── translation.json    # Odia (Primary Default Language)
    └── en/
        └── translation.json    # English (Secondary Language)
```

## 2. Language Persistence & Default Behavior
- **Default Language:** Odia (`or`) is initialized by default (`savedLang = localStorage.getItem("krushi_lang") || "or"`).
- **Persistence:** Switching between `ଓଡ଼ିଆ` and `EN` in the Topbar, Login screen, or User Profile updates `i18next`, writes `krushi_lang` to `localStorage`, updates `<html lang="or|en">`, and persists user preference in MySQL `users.preferred_language`.

## 3. Odia Font & Unicode Engineering
- **Typography:** `index.html` loads Google Fonts **`Noto Sans Oriya`** (`400, 500, 600, 700, 800`) paired with `Plus Jakarta Sans` and `Inter`.
- **Backend & Database:** Flask configures `app.json.ensure_ascii = False` so Odia strings transmit as native UTF-8 rather than `\u0b...` escape sequences, and MySQL 8.0 uses `CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci` across all 17 tables.
- **Automated Key-Parity Verification:** `tests/test_complete_system.py::test_odia_and_english_i18n_translation_parity` flattens both JSON catalogs and asserts 100% key parity (`set(en_keys) == set(or_keys)`) with zero empty strings.
