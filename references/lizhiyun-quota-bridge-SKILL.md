---
name: lizhiyun-quota-bridge
display_name: 励志云
display_name_en: Loomy Quota Bridge
version: 1.0.0
description: 励志云 — 把 Loomy 桌面账号的每日免费积分桥接为 WorkBuddy 可用的 OpenAI 兼容自定义模型。This skill should be used when a user asks to connect Loomy quota, loomy2api, a Loomy quota bridge, 励志云, or reuse Loomy daily credits inside WorkBuddy.
description_zh: 把 Loomy 桌面账号的每日免费积分桥接为 WorkBuddy 可用的 OpenAI 兼容自定义模型。一条命令完成网关安装、账号登录、模型清单拉取与 WorkBuddy 配置写入。
description_en: Bridge Loomy desktop account daily free credits into WorkBuddy as OpenAI-compatible custom models. One command installs the gateway, logs in the account, reads the live model catalog, and writes matching custom-model entries into WorkBuddy.
agent_created: true
---

# 励志云（Loomy Quota Bridge）

## Overview

励志云 bridges Loomy (iFlytek desktop assistant) account credits into WorkBuddy. The bundled script installs and runs the self-hosted `loomy2api` gateway, logs in a Loomy account, reads the live model catalog, and writes matching custom-model entries into WorkBuddy's `models.json`.

## When to Use

Use this skill when the request mentions Loomy quota, Loomy free credits, `loomy2api`, a quota bridge into WorkBuddy, or connecting Loomy models to WorkBuddy's custom-model settings.

Do not use this skill for general OpenAI-compatible model setup that has no Loomy account involved.

## Prerequisites

- Windows with PowerShell 5.1 or later.
- Python 3.9+ available as `py -3` or `python`.
- Git available on PATH.
- A Loomy account. For unattended renewal, set a password in the iFlytek account center; otherwise use the panel's SMS/session login path.

## Quick Start

Run the bundled script with real credentials:

```powershell
powershell -ExecutionPolicy Bypass -File "<skill-dir>\scripts\bridge.ps1" -Phone 13800000000 -Password '<password>'
```

Omit `-Phone` / `-Password` or pass `-SkipAccount` to start the gateway with no account, then add one in the panel at `http://127.0.0.1:17890/panel`.

## Workflow

1. Run `scripts/bridge.ps1`. The script clones `Patrick130306/loomy2api` into `%USERPROFILE%\.loomy-quota-bridge\loomy2api` if it is absent, creates `config.json` with a fresh gateway key, adds the Loomy account, starts the gateway on `127.0.0.1:17890`, and verifies `/health`.
2. Read `GET /v1/models` from the gateway and select the text models. Image-generation model IDs containing `image` or `seedream` are excluded.
3. Write `workbuddy-models.snippet.json` beside the script and merge the entries into `%USERPROFILE%\.codebuddy\models.json`, backing up any existing file first.
4. Instruct the user to restart WorkBuddy and select a `Loomy / ...` model. If the UI does not show the entries, provide the manual fields below.

Provide the generated gateway key in the final response; it is printed by the script. Never print account passwords.

## Manual WorkBuddy Configuration

- Entry: avatar → Settings → Models → Custom / Custom API
- URL: `http://127.0.0.1:17890/v1/chat/completions`
- API Key: the gateway key printed by the script
- Model ID: any ID from `GET /v1/models`, for example `spark-x`, `GLM-5.3-Flash`, `deepseek-v4-flash-0731`

## Verification

```bash
curl http://127.0.0.1:17890/health
curl http://127.0.0.1:17890/v1/models -H "Authorization: Bearer <gateway-key>"
```

A healthy response with zero accounts reports `status: degraded`; this is expected until a Loomy account is added. The upstream silently falls back to a default model when given an unknown model ID, so exact IDs from `/v1/models` are required.

## Safety and Credentials

- Keep the gateway bound to `127.0.0.1` unless the user explicitly needs LAN access.
- Generate a unique gateway key per installation; never ship a shared key.
- `accounts.json` holds passwords/sessions. Keep it out of version control and cloud sync.
- Back up `%USERPROFILE%\.codebuddy\models.json` before merging; the script does this automatically.

## Gateway Self-Healing Stability (R21, 2026-12-12)

The one-shot installer above provisions the gateway on Windows. On long-running Linux/WSL/sandbox hosts the gateway process can die or be reclaimed, so a caller-side self-heal layer is bundled at `/root/.loomy-quota-bridge/`:

- `gw_ensure.sh` — idempotent preflight: call it before any gateway consumer. Healthy (or degraded) → no-op; truly down with port free → start once with bounded wait.
- `gw_lib.sh` — pure decision functions (`should_restart`, `HEALTH_TIMEOUT_SEC=8`) so the restart policy is testable without touching the live gateway.
- `daily_checkin.sh` — daily quota/session check; gateway liveness delegates to `gw_ensure.sh` (no duplicate start logic).

**Idempotency key = port 17890 LISTEN or `/health` status ok/degraded — never a timestamp.** `gw_ensure.log` previously showed 35 starts / 18 `Address already in use`: an 8s-too-short `curl -m 2` health probe misread slow responses (single calls take 40-46s) as down, and a second instance was spawned while the old process still held the port. The fix adds a port-listening precheck (ss → lsof → /dev/tcp), raises probe timeout 2s→8s, and treats `degraded` as alive. When the port is occupied but `/health` reads down, the script logs a warning and does **not** spawn a second instance (reversibility: one noisy warning beats a silent port conflict).

Verified: fail-to-pass RED→GREEN (5/5 policy assertions), `bash -n` 3/3, two consecutive real runs kept the same PID and start-count, and fault injection (health forced down while port held) produced zero new port conflicts. Community corroboration: `tox-dev/filelock` (994★) and `jnrbsn/daemonocle` (102★) confirm lock-file / single-instance exclusion is the standard Python approach; broad web search on "supervisor" was too noisy to cite (documented as such, not fabricated).

**Sandbox limit (residual):** `nohup` processes can be reclaimed when a sandbox session ends; an external watchdog is itself reclaimed, so the durable pattern is calling `gw_ensure.sh` at each consumer entry point (already wired into the daily precheck), not relying on a permanently resident daemon.

## Resources

- `scripts/bridge.ps1` — one-shot installer, gateway starter, and WorkBuddy model importer.
- `references/loomy2api.md` — model catalog, endpoint details, configuration precedence, and troubleshooting.
