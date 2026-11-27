# PR #32 — A1 Architecture Audit

**Scope:** PR head `fe2a9142e513179844c266b2dbeb524292e396b2` vs `origin/main` `c66b2e91d35659699b56caa1a9e59ecf4e0aad1f`. Read-only source review; no live Zalo/production access.

## Findings

1. **Provider error redaction is present at the verifier boundary.** Provider free-text is not copied to error details; only `reason=provider_rejected` and an optional numeric code of 1–8 digits are retained. Invalid/expired and wrong-app errors are normalized. [`zalo_provider.py:95-111`]
2. **Transport exceptions are consistently mapped without swallowing programming defects.** `HTTPError`, `URLError`, timeout and raw `OSError` become `TemporarilyUnavailable(provider_unreachable)`; non-transport exceptions propagate. [`zalo_provider.py:132-163`]
3. **Login order is verify → resolve/provision identity → issue session.** The provider call precedes DB provisioning; tokens are checked for type/length/header-safe charset, and only the hash is persisted. [`identity.py:61-90`, `identity.py:93-147`]
4. **HTTP entry point is narrowly parsed.** `POST /api/v1/auth/session` accepts only `access_token`, rejects non-string credentials, calls the service, and returns the app token only on success. [`api.py:106-137`]
5. **Session authentication is bearer-only and checks the persisted live session.** [`auth.py:1-27`, `identity.py:150-161`]
6. **The audit tests cover the real HTTP view path using a synthetic provider, not real Zalo.** They assert rejected free text/canaries are absent and no identity/session is created; the LiveServerTestCase exercises loopback TCP login/relogin/logout. Transport tests cover wrapped and raw failures plus no-provisioning behavior. [`test_login_audit.py:15-59`, `test_login_audit.py:83-116`, `test_zalo_provider_transport.py:45-181`]

## Main compatibility / dormancy

- On `origin/main`, F16's flag is environment-backed and defaults **true**; allowed truthy strings are `1/true/yes/on`. [`backend/config/settings.py:91-101`]
- `FBZaloDormancyMiddleware` dynamically reads the setting and intercepts only POST to `/api/v1/auth/session`; when disabled it returns 503 `module_unavailable/zalo_login_disabled` with `Cache-Control: no-store`. [`packages/family_bridge_core/middleware.py:23-42`]
- Middleware documentation says the harness does not mount this middleware; production backend settings do. Therefore the gate's HTTP behavior is not established by the requested feature-lab run. The API view itself has no flag check (intentional boundary: keep F01 API unchanged).
- `backend/core/wiring.py` in main contains F01 service adapters but no direct `f16_classroom` reference. F16 is enabled as a feature app through settings' allowlist. Do not assume wiring.py itself implements the dormancy gate.
- The six F01-touching commits in the requested `e1dcabf956..origin/main` history slice are: `65ea5ac`, `e581d3b`, `aeae321`, `db60c20`, `8fbfe01`, `73bf129`. The broad history range is not a six-commit-only range; these are the six commits returned when path-limited to F01.

## Verification

- `git merge-tree --write-tree HEAD origin/main`: clean tree result `f12db511942b091a90d3e941193d7f374d14bb9d`; no conflict markers reported.
- Requested test command did **not** reach test discovery. `pytest` is absent. Django runner then failed importing harness settings because `FB_FEATURES` includes unknown label `f16_classroom` in this PR-head worktree. **0 tests executed; no PASS count.** The harness feature allowlist in this checkout predates F16; do not silently drop the requested label or claim a successful baseline.
- Not run: GitHub Actions/Python 3.12, MySQL/TiDB, physical Zalo SDK/device, live provider, production services.

## Advice to A2 / A3 / A4

- **A2:** Keep error payloads reason-only plus bounded numeric provider code; retain no-catch-all behavior and verify credentials never enter URL/log/response. Treat the exact requested feature-env failure as a harness/branch compatibility blocker, not a code test failure.
- **A3:** Review PR diff separately from main's later F16 wiring; clean merge-tree is not proof of semantic compatibility. Check whether later F16 middleware is mounted only in backend settings and test the disabled gate through a RequestFactory/backend-settings path.
- **A4:** Report the baseline as blocked before discovery (0 executed), not failed assertions or PASS. To unblock, reconcile the prescribed `FB_FEATURES` with the PR-head harness label list or run a separately identified main-tree test; do not mutate this audit's stated run conditions. Keep live Zalo and DB evidence marked NOT RUN.
