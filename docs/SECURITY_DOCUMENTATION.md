# Security Documentation — Krushi Samruddhi Odisha AI

## 1. Authentication & Password Storage
- **Hashing Algorithm:** `bcrypt` with 12 salt rounds (`services/security.py::hash_password`), plus backward-compatible PBKDF2 verification (`werkzeug.security.check_password_hash`). Plaintext passwords are never stored or logged.
- **Session Tokens:** Stateless `HS256` JSON Web Tokens (`PyJWT`) signed with `JWT_SECRET_KEY` and configurable expiry (`JWT_EXPIRES_HOURS = 24`).
- **UI Password Controls:** Every password field (`LoginPage`, `ProfilePage`, `AdministrationPage`) uses the reusable `PasswordInput` component featuring an accessible Show/Hide eye toggle.

## 2. Role-Based Authorization (RBAC) & Anti-Escalation
- **Four Enforced Roles:** `Administrator`, `Agricultural Officer`, `Researcher`, and `Farmer`.
- **Backend Enforcement:** `@auth_required` (`401 Unauthorized` when missing/expired) and `@roles_required(...)` (`403 Forbidden` when role lacks privilege).
- **Self-Role Escalation Prevention:** `PUT /api/auth/profile` explicitly rejects any payload containing `role`, `role_id`, or `role_name` with `HTTP 403` and writes `BLOCKED_ROLE_ESCALATION_ATTEMPT` to `user_activity_logs`.
- **Self-Lockout Prevention:** `PATCH /api/admin/users/<id>/status` prevents an Administrator from deactivating their own active session.

## 3. SQL Injection & Input Validation Protection
- **100% Parameterized Queries:** Every SQL statement across all 12 blueprints uses SQLAlchemy `text()` bound parameters (`:vid`, `:did`, `:q`) or PyMySQL parameterized tuples (`%s`). Zero string-interpolated user values touch SQL.
- **Strict Input Bounds:** Numeric bounds are validated on cultivated area (`0.01–500,000 ha`), soil moisture (`0–100%`), rainfall (`0–600 mm`), temperature (`5–52 °C`), and LGD/Census digit strings.

## 4. Secure File Upload Validation
`validate_uploaded_image()` enforces 4 layers of defense on `POST /api/predict/disease`:
1. Whitelisted extensions only (`.jpg`, `.jpeg`, `.png`, `.webp`) — executable scripts (`.exe`, `.php`, `.py`, `.svg`) are rejected immediately (`HTTP 400`).
2. Payload size cap (`MAX_CONTENT_LENGTH = 10 MB`, `HTTP 413`).
3. Cryptographic/structural image header verification via Pillow `Image.open(BytesIO).verify()` before decoding pixels.
4. Resolution bounds (`32x32` minimum to `8000x8000` maximum) to prevent decompression-bomb DoS attacks.

## 5. API Hardening, CORS, Rate Limiting & Secrets Hygiene
- **Sliding-Window Rate Limiting:** `@rate_limit` protects `/api/auth/login`, `/api/auth/forgot-password`, `/api/predict/yield`, `/api/recommendations/agriculture`, `/api/predict/disease`, and `/api/sathi/chat` (`HTTP 429`).
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **Error Sanitization:** Raw Python exceptions (`str(error)`) are stripped from client responses so table names and stack traces never leak.
- **Environment Hygiene:** `.env` is excluded via `.gitignore`; `.env.example` contains only safe placeholder keys.
