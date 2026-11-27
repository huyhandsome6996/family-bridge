# PR #32 Architecture Audit (`f01_identity` Login Security & `origin/main` Divergence)

- **Auditor**: `@a1-architect`
- **Branch / Base**: `agents/pr32-20261127/a1-architect` starting at PR #32 (`fe2a9142e5`), parent `e1dcabf956`
- **Target Base**: `origin/main` (`c66b2e91d3`)
- **Scope**: Read-only git/code inspection of PR #32, `e1dcabf956..origin/main` divergence on `f01_identity` / `f15_privacy` / `f16_classroom` / `backend`, end-to-end `POST /api/v1/auth/session` error path, and merge cleanliness.

---

## 1. Git Divergence & Clean Merge Verification

- **PR #32 ancestry**: `fe2a9142e5^` equals `e1dcabf956`, which is already an ancestor of `origin/main` (`c66b2e91d3`). `fe2a9142e5` itself is the only unmerged commit in `origin/main..fe2a9142e5`, changing 3 files (+203/-2): `docs/handover/f01-login-connections/login-audit-2026-10-14.md`, `packages/family_bridge_features/f01_identity/services/zalo_provider.py`, and `packages/family_bridge_features/f01_identity/tests/test_login_audit.py`.
- **Clean merge**: `git merge-tree --write-tree HEAD origin/main` exits `0` (resulting tree `f12db511942b091a90d3e941193d7f374d14bb9d`) with zero text conflicts; the net delta over `origin/main` is exclusively PR #32's 3 files.
- **Why PR #32 is still needed on `origin/main`**: `origin/main` (`packages/family_bridge_features/f01_identity/services/zalo_provider.py:104-105`) still carries commit `64ab311`'s free-text leak:
  `raise NotAuthenticated({"reason": f"provider_rejected [code {code}: {z_msg}]"})`.

### All 6 commits in `e1dcabf956..origin/main` touching `packages/family_bridge_features/f01_identity/`

| Commit | Files touched in `f01_identity` | Summary & architectural impact on PR #32 |
| --- | --- | --- |
| `65ea5ac` | `api.py` | `ConnectionRevokeView` calls `f15_privacy.services.revocation.revoke_connection_with_privacy` with `ImportError` fallback so grants & ledger events revoke atomically. Does not touch login. |
| `e581d3b` (merge) | 18 files | Merged F15 (`f4def4c`) with F01/PR #29 (`f8fc6a4`); `zalo_provider.py` kept `64ab311`'s raw message leak. |
| `aeae321` | `api.py`, `services/identity.py`, `tests/test_audit_round2.py` | `ConnectionRevokeView` switches to `apps.is_installed("family_bridge_features.f15_privacy")`. `record_consent` becomes `@transaction.atomic` with `select_for_update()` and monotonic `recorded_at` tie-break (`identity.py:218-237`); `A02ConsentEffectivenessTests._record` fixes Windows clock-tie (`test_audit_round2.py:58-69`), resolving the single failure noted in `login-audit-2026-10-14.md:71`. |
| `db60c20` | `models.py`, `migrations/0003_connection_admin_provenance.py` | F16 admin-provisioned connections: nullable `Connection.invite` + `source`, `source_admin`, `source_batch`. |
| `8fbfe01` (merge) | `api.py`, `services/identity.py`, `tests/test_audit_round2.py` | Integrated `aeae3212` into `main` `a64f653`. |
| `73bf129` | `api.py` | Wrapped `ConnectionListView.get` in `try/except Exception` returning `200 {"results": [], "next_cursor": None}` with `logger.warning(...)`. Unrelated to login. |

### `FB_ZALO_LOGIN_ENABLED` Dormancy, `f16_classroom`, `f15_privacy`, and `backend/core/wiring.py`

- **Dormancy middleware**: Commit `80af5c9` added `FB_ZALO_LOGIN_ENABLED` (`backend/config/settings.py:99-101`, default `True`, env tokens `{"1","true","yes","on"}`) and `FBZaloDormancyMiddleware` (`packages/family_bridge_core/middleware.py:26-42`, mounted at `backend/config/settings.py:133`). When `FB_ZALO_LOGIN_ENABLED` is false, `POST /api/v1/auth/session` returns `503 {"error": {"code": "module_unavailable", "details": {"reason": "zalo_login_disabled"}}}` with `Cache-Control: no-store` before touching `f01_identity/api.py`.
- **Harness difference**: `tests/feature-lab/harness/settings.py:109-112` does **not** mount `FBZaloDormancyMiddleware`, so feature-lab HTTP calls always hit `AuthSessionView` directly, while `f16_classroom/tests/test_zalo_gate.py:31-101` covers middleware unit tests via `RequestFactory` and skips mounted HTTP tests when not using `backend/config/settings.py`.
- **Cross-feature coupling**:
  - `f16_classroom`: `services/capabilities.py:16-19` exposes `login_methods.zalo` as `bool(FB_ZALO_LOGIN_ENABLED) and bool(ZALO_APP_ID) and bool(ZALO_APP_SECRET)` (fail closed); `migrations/0003_seed_pilot_accounts.py:18` depends on `("f01_identity", "0003_connection_admin_provenance")`; `ClassLoginService` / `accounts.py` reuse `f01_identity` `Session`, `SessionService`, `ConsentRecord`, `Connection`, and `InviteService` without modifying `ZaloPlatformVerifier`.
  - `f15_privacy`: `deletion_hooks.py:125-175` deletes connections/invites/claims only and leaves `Session`, `ProviderIdentity`, and `ConsentRecord` intact; `revocation.py` revokes grants alongside F01 `Connection` unlink.
  - `backend/core/wiring.py:264-352`: wires `InviteService` as `ConnectionReader` for `f03`, `f05`, `f07`, `f08`, `f10`, `f11`; does not alter `AuthSessionView` or `ZaloPlatformVerifier`.

---

## 2. End-to-End Login HTTP Error Path Trace (`POST /api/v1/auth/session`)

1. **Dormancy gate (`packages/family_bridge_core/middleware.py:32-42`)** *(backend settings only)*: if `not FB_ZALO_LOGIN_ENABLED`, returns `503 module_unavailable` (`reason: zalo_login_disabled`) + `Cache-Control: no-store`.
2. **DRF View (`packages/family_bridge_features/f01_identity/api.py:106-140`)**:
   - `AuthSessionView` sets `authentication_classes = []`, `permission_classes = []` (inherits `AnonRateThrottle` `60/min` under `backend/config/settings.py:210,217`).
   - `_json_body(request)` (`api.py:42-53`): rejects empty body, `>64 KiB` body, invalid UTF-8/JSON, and non-`dict` JSON with `InputInvalid` (400), never echoing body contents.
   - `reject_unknown_fields(payload, allowed={"access_token"})` (`api.py:113`, `packages/family_bridge_core/validation.py:106-111`): echoes unknown key names only (`fields[:20]`), never values.
   - `access_token` type guard (`api.py:119-121`): non-`str` raises `InputInvalid({"field": "access_token", "reason": "must_be_string"})`.
3. **Service (`packages/family_bridge_features/f01_identity/services/identity.py:50-92`)**:
   - Length (`8..2048`) and header-safe charset `^[A-Za-z0-9._~+/=-]+$` (`identity.py:47,68-73`) raise `InputInvalid({"field": "access_token", "reason": "malformed"})` before any HTTP call.
   - Calls `self.verifier.verify(access_token=access_token)` outside any DB transaction (`identity.py:74-78`).
   - Checks `provider == "zalo"`, `str(identity.app_id) == self.app_id` (`wrong_app_id`, 400), and `user.is_active` (`user_disabled`, 401).
4. **Zalo Provider (`packages/family_bridge_features/f01_identity/services/zalo_provider.py:65-211`)**:
   - Missing credentials (`zalo_provider.py:92-93`) -> `TemporarilyUnavailable({"reason": "provider_not_configured"})` (503).
   - `_default_http_get` (`zalo_provider.py:172-208`): enforces allowlisted `https` hosts (`graph.zalo.me`, `oauth.zalo.me`), `_AllowlistedRedirectHandler` (`zalo_provider.py:65-72`), `timeout=10`, reads up to `16 KiB` (`MAX_RESPONSE_BYTES`). Non-200 non-`HTTPError` -> 503 `provider_unreachable`. `HTTPError` reads up to `16 KiB`: returns `body` only when valid UTF-8 JSON `dict` with truthy `payload.get("error")`, else 503 `provider_unreachable`.
   - `_fetch_token_info` (`zalo_provider.py:131-170`): maps `HTTPError` (injected doubles), `URLError`, `socket.timeout`, `TimeoutError`, `OSError` -> `TemporarilyUnavailable({"reason": "provider_unreachable"})` (503); JSON decode error or non-`dict` -> `InputInvalid({"reason": "provider_response_malformed"})` (400).
   - `verify()` (`zalo_provider.py:95-128`): maps `"-216"` -> `InputInvalid("wrong_app_id")` (400), `{"-100","-102","-212","-213","452"}` -> `NotAuthenticated("token_invalid_or_expired")` (401), all other truthy `error` -> `NotAuthenticated({"reason": "provider_rejected"})` adding `provider_code` only if `re.fullmatch(r"-?[0-9]{1,8}", code)` (ASCII `[0-9]`). Validates `id` is non-`bool` `(str, int)`, non-empty, no whitespace, `<=128` chars.
5. **Exception Handlers (`backend/core/exceptions.py:16-25` vs `packages/family_bridge_core/drf.py:42-81`)**:
   - Both render `FamilyBridgeError.to_payload()` (`{"error": {"code": ..., "details": ...}}`); neither serializes `exc.message` or `exc.__cause__` (`from exc`), and `errors.py:79-89` strips `FORBIDDEN_DETAIL_KEYS` and caps strings at 200 chars.
   - `backend/core/exceptions.py:18-24` adds `Cache-Control: no-store`; `drf.py` does not.
   - Note: `packages/family_bridge_shared/src/login-error.js:10-36` (shimmed at `zalo-mini-app/src/core/login-error.js:4`) already accepts `details.reason == "provider_rejected"` with structured `details.provider_code` matching `/^-?\d{1,8}$/`.

---

## 3. Verified Gaps & Hardening Findings for Round 1 Fix

| ID | Severity | Location | Verified Issue & Architectural Impact | Recommended Minimal Fix |
| --- | --- | --- | --- | --- |
| **A1-01** | Medium | `zalo_provider.py:95-111`, `zalo_provider.py:206` | **`error: "0"` / `"-0"` truthiness bug**: `if error_code:` and `payload.get("error")` treat string `"0"` (and `"-0"`) as truthy errors, and `re.fullmatch(r"-?[0-9]{1,8}", code)` emits `401 provider_rejected` with `provider_code: "0"` (verified in Python 3.15.2), whereas int `0` is treated as non-error. Note `test_login_audit.py:77-81` explicitly pins `error is True` -> `NotAuthenticated({"reason": "provider_rejected"})` without `provider_code`. | Keep `error is True` returning `provider_rejected` (no `provider_code`), and handle `"0"` / `"-0"` explicitly: treat `"0"` consistently with `0` (in `_default_http_get:206`, HTTP 4xx/5xx with `error` in `{0, "0", "-0"}` should stay `503 provider_unreachable`; in `verify()`, `"0"`/`"-0"` should never emit `provider_code: "0"` and either proceed to `id` validation or reject cleanly per contract). |
| **A1-02** | High | `zalo_provider.py:138-163`, `186-190` | **`http.client.HTTPException` escapes as 500**: Verified in Python 3.15.2 that `http.client.HTTPException`, `IncompleteRead`, and `BadStatusLine` are **not** subclasses of `OSError` (`issubclass(..., OSError) == False`). If `opener.open()` or `response.read()` raises `IncompleteRead` or `BadStatusLine`, `_fetch_token_info` lets it escape unhandled -> HTTP 500 (and logs partial upstream bytes in `django.request`) instead of `503 TemporarilyUnavailable("provider_unreachable")`. | Catch `http.client.HTTPException` in `_fetch_token_info` alongside `(urllib.error.URLError, socket.timeout, TimeoutError, OSError)`. |
| **A1-03** | Low/Medium | `zalo_provider.py:165,190,196`, `test_zalo_provider_transport.py:80-85` | **Decode-before-slice & untested `_default_http_get` `HTTPError` JSON branch**: `_fetch_token_info` runs `raw.decode("utf-8")[:MAX_RESPONSE_BYTES]`, decoding unbounded `raw` before slicing; `_default_http_get` reads `MAX_RESPONSE_BYTES` and silently truncates exact-boundary payloads, and maps 4xx/5xx invalid/oversized JSON to 503 while 200 invalid JSON maps to 400. Additionally, `test_zalo_provider_transport.py` only mocks `HTTPError` through an injected double (`fp=None`), leaving `_default_http_get`'s `HTTPError` JSON-body redaction path (`lines 191-208`) untested. | Bound `raw` in bytes (`len(raw) > MAX_RESPONSE_BYTES` -> `provider_response_malformed`, or `read(MAX_RESPONSE_BYTES + 1)`), keep programming errors unmasked, and add `_default_http_get` `HTTPError` tests (HTML body -> 503, JSON `{"error": -501, "message": "CANARY"}` -> 401 redacted, `{"error": "0"}`, `fp=None` -> 503). |
| **A1-04** | Medium | `zalo_provider.py:86`, `api.py:123`, `identity.py:54,81` | **`ZALO_APP_ID` whitespace-stripping asymmetry**: `ZaloPlatformVerifier.__init__` strips `app_id` (`str(app_id).strip()`), while `api.py:123` passes raw `ZALO_APP_ID` to `SessionService.__init__` (`self.app_id = str(app_id)`). If `ZALO_APP_ID` in env has trailing whitespace/newline (the issue addressed by commit `64ab311`), Zalo verification passes and `identity.py:81` rejects with `400 wrong_app_id`. | Strip `self.app_id = str(app_id).strip()` in `SessionService.__init__` (and/or `_get_verifier` / `AuthSessionView`). |
| **A1-05** | Low | `zalo_provider.py:122-126`, `identity.py:114` | **`provider_subject` C0 control-char gap**: `any(ch.isspace() for ch in subject_text)` rejects whitespace (`\r`, `\n`, `\t`), not C0 control characters such as `\x00` (`"\x00".isspace()` is `False`). Also note `username=f"zalo_{self.app_id}_{identity.provider_subject}"[:150]` (`identity.py:114`) truncates if `len(app_id) + len(provider_subject) > 144`. | Reject C0/DEL control characters (`ord(ch) < 32 or ord(ch) == 127`) in `subject_text` (`provider_response_malformed`). |
| **A1-06** | Low | `test_login_audit.py:21,84`, `api.py:126-139` | **Dormancy test resilience & `Cache-Control: no-store` on 200 session token**: `LoginAuditTests` and `LoginLiveHTTPAuditTests` do not set `FB_ZALO_LOGIN_ENABLED=True` in `@override_settings`, so running them under `backend/config/settings.py` when env has `FB_ZALO_LOGIN_ENABLED=false` will hit `FBZaloDormancyMiddleware` (503). Separately, `AuthSessionView.post` 200 OK returns raw Bearer `token` without `Cache-Control: no-store` (error responses get `no-store` from `core/exceptions.py`). | Add `FB_ZALO_LOGIN_ENABLED=True` to `test_login_audit.py` `@override_settings` + add dormancy coexistence verification; consider `headers={"Cache-Control": "no-store"}` on `AuthSessionView` 200 response if aligned with API contract. |

---

## 4. Baseline Checks Observed in `wt-a1` (Pre-Merge `fe2a9142e5`)

- **Command**: `tests/feature-lab/manage.py test family_bridge_features.f01_identity.tests.test_login_audit family_bridge_features.f01_identity.tests.test_zalo_provider_transport -v 2` with `DJANGO_SETTINGS_MODULE=harness.settings`, `DJANGO_ENV=test`, `FB_FEATURES=f01_identity,f15_privacy,admin_core` in `.venv-fb-trial` (Python `3.15.2`, SQLite `:memory:`).
- **Result**: `Ran 18 tests in 14.805s — OK` (18 PASS, 0 FAIL, 0 SKIP; synthetic Zalo HTTP transport; `LoginLiveHTTPAuditTests` ran real TCP loopback).
- **Not run here**: full 17-app suite post-merge (`@a2-builder` / `@a4-qa` will run post-merge), GitHub Actions Python 3.12, MySQL 8.4 / TiDB, Render deploy, and real Zalo Mini App SDK login.
