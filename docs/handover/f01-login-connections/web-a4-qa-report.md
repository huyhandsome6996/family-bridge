# F01 Login Connections — Web QA Report (A4, Round 1)

## Scope and baseline

- Worktree: `wt-a4`; branch: `agents/pr32-web/a4-qa`.
- A2 branch merged by fast-forward; resulting A2 commit `683c339d09769e52e5e016e69c9a6f499f1561c4`. Original PR commit `fe2a9142e5` retained; no rebase.
- A3 PoC inspected read-only from its remote branch. No other agent worktree was edited.

## Acceptance matrix

| ID | Check | Result | Notes |
|---|---|---|---|
| QA-01 | Required brief and A1/A2/A3 reports read | PASS | All four requested board inputs read first. |
| QA-02 | A2 merge, original PR ancestry preserved | PASS | Fast-forward merge; `fe2a9142e5` remains in history. |
| QA-03 | A3 adversarial PoC inspected read-only | PASS | Reviewed `test_a3_adversarial.py` via remote branch ref. |
| QA-04 | Exact prescribed 17-app test suite | PASS | 816 discovered; **798 passed, 18 skipped**; runner `OK (skipped=18)`, exit 0. |
| QA-05 | Django system check | PASS | No issues (0 silenced). |
| QA-06 | `git diff --check` | PASS | Exit 0. |
| QA-07 | A3 F-01 malformed provider error acceptance | **BLOCKING / OPEN before Round 2 fix** | Explicit empty/whitespace `error` plus an identity is accepted in the A3 synthetic PoC. Do not treat green suite as disposition of this finding. |
| QA-08 | GitHub Actions / Python 3.12 | NOT RUN | No CI run performed. |
| QA-09 | MySQL 8.4 / TiDB | NOT RUN | No MySQL/TiDB backend exercised. |
| QA-10 | Four MySQL race tests called out by A3 | SKIPPED / NOT VERIFIED | `test_claim_race_same_code_two_candidates`; `test_double_confirm_single_connection`; `test_concurrent_first_login_single_identity_no_orphan`; `test_concurrent_relogin_of_existing_identity_same_user`. SQLite does not verify row-lock/concurrency semantics. Suite total is 18 skips; not all are asserted to be these four. |
| QA-11 | Physical Zalo SDK/device; live provider | NOT RUN | Synthetic/local only; no live provider access. |

## Exact local test evidence

Run from `C:\Users\PC\AgentWorkstation\workspace\fb-chatgpt-pr32\wt-a4\tests\feature-lab` with interpreter `C:\Users\PC\AgentWorkstation\workspace\.venv-fb-trial\Scripts\python.exe` and these environment values:

```powershell
$env:DJANGO_SETTINGS_MODULE='harness.settings'
$env:DJANGO_ENV='test'
$env:FB_FEATURES='f01_identity,f15_privacy,f05_inbox,f03_cards,f04_ai,f06_drafts,f07_mood,f08_journal,f10_signal,f11_supporters,f13_help,f12_appointments,f09_activities,f02_program,f14_surveys,admin_core,f16_classroom'
```

Exact command:

```powershell
& 'C:\Users\PC\AgentWorkstation\workspace\.venv-fb-trial\Scripts\python.exe' manage.py test harness labgrants family_bridge_features.f01_identity family_bridge_features.f15_privacy family_bridge_features.f05_inbox family_bridge_features.f03_cards family_bridge_features.f04_ai family_bridge_features.f06_drafts family_bridge_features.f07_mood family_bridge_features.f08_journal family_bridge_features.f10_signal family_bridge_features.f11_supporters family_bridge_features.f13_help family_bridge_features.f12_appointments family_bridge_features.f09_activities family_bridge_features.f02_program family_bridge_features.f14_surveys family_bridge_features.admin_core family_bridge_features.f16_classroom -v 1
```

Captured result: `Ran 816 tests in 23.537s`; `OK (skipped=18)`; `Found 816 test(s)`; Django system check clean; exit code 0. Counts: **798 passed / 18 skipped**. `git diff --check` exit code 0.

## QA disposition

Local 17-app suite is green with 18 skips, but this is not a full release sign-off. A3's F-01 remains **BLOCKING / OPEN** until the Round 2 implementation rejects explicit malformed/empty error fields and a regression test proves the behavior. CI Python 3.12, MySQL 8.4/TiDB (including the four race tests), and physical/live Zalo verification remain unrun.
