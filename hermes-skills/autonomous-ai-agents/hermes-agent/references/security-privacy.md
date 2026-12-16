# Security & Privacy Toggles

Common "why is Hermes doing X to my output / tool calls / commands?" toggles — and the exact commands to change them. Most of these need a fresh session (`/reset` in chat, or start a new `hermes` invocation) because they're read once at startup.

### Secret redaction in tool output

Secret redaction is **on by default** — tool output (terminal stdout, `read_file`, web content, subagent summaries, etc.) is scanned for strings that look like API keys, tokens, and secrets before it enters the conversation context and logs. Leave it enabled for normal use:

```bash
hermes config set security.redact_secrets true       # keep enabled globally
```

**Restart required.** `security.redact_secrets` is snapshotted at import time — toggling it mid-session (e.g. via `export HERMES_REDACT_SECRETS=false` from a tool call) will NOT take effect for the running process. Tell the user to change it in config from a terminal, then start a new session. This is deliberate — it prevents an LLM from flipping the toggle on itself mid-task.

Disable only when you deliberately need raw credential-like strings for debugging or redactor development:
```bash
hermes config set security.redact_secrets false
```

### PII redaction in gateway messages

Separate from secret redaction. When enabled, the gateway hashes user IDs and strips phone numbers from the session context before it reaches the model:

```bash
hermes config set privacy.redact_pii true    # enable
hermes config set privacy.redact_pii false   # disable (default)
```

### Command approval prompts

By default (`approvals.mode: smart`), Hermes asks an auxiliary LLM to assess shell commands flagged as destructive (`rm -rf`, `git reset --hard`, etc.). The modes are:

- `smart` — auto-approve a low-risk command once, deny high-risk commands, and prompt when uncertain (default)
- `manual` — always prompt
- `off` — skip all approval prompts (equivalent to `--yolo`)

```bash
hermes config set approvals.mode smart       # recommended middle ground
hermes config set approvals.mode off         # bypass everything (not recommended)
```

Per-invocation bypass without changing config:
- `hermes --yolo …`
- `export HERMES_YOLO_MODE=1`

Note: YOLO / `approvals.mode: off` does NOT turn off secret redaction. They are independent.

### "Reset permissions" / "make Hermes ask again"

The user usually means: wipe the accumulated "Always allow" state — NOT yolo
mode, and NOT a per-edit diff prompt (which doesn't exist; file writes never
go through the approval prompt, only shell commands do). Two stores hold it:

1. Shell-command allowlist: `hermes config set command_allowlist '[]'`
2. Shell-hook consent (only if present): `rm -f ~/.hermes/shell-hooks-allowlist.json`

Then sanity-check `hermes config get approvals.mode` (should not be `off`)
and confirm `--yolo` isn't baked into their launch alias or systemd unit.

### Shell hooks allowlist

Some shell-hook integrations require explicit allowlisting before they fire. Managed via `~/.hermes/shell-hooks-allowlist.json` — prompted interactively the first time a hook wants to run.

### Disabling the web/browser/image-gen tools

To keep the model away from network or media tools entirely, open `hermes tools` and toggle per-platform. Takes effect on next session (`/reset`). See `references/configuration.md` for the toolset list.

### Answering "what credentials do I have configured?" (value-safe inventory)

When the user asks what keys are set, or whether two tools share the same key, the deliverable is a
**map, not the secrets**. Hard rules:

- Report **name + purpose + source file/env var name + set/empty** only. Never a value, and never a
  partial one: no length, no prefix/suffix, no masked middle, no hash, no reversible fingerprint.
- Never compare two secrets by printing them side by side. Compare sha256 **in memory** and emit
  `same=True/False`.
- Never let a value *or its length* reach a scratch file, summary, or log. A script that prints
  `len=32` has leaked just as surely as one that prints the tail, and the file outlives the turn.

Run `scripts/secret_audit.py` (this skill) instead of writing one-off probes — three passes were
spent here re-deriving the same scan. It reports names / line numbers / set-state for `~/.hermes/.env`,
secret-looking `config.yaml` keys, and `auth.json` credential pools, and `--same <ENV_NAME>` prints
identity booleans against the process env, macOS `launchctl getenv`, and literal assignments in shell
rc files and tool configs:

```bash
python3 ~/.hermes/skills/autonomous-ai-agents/hermes-agent/scripts/secret_audit.py --same DEEPSEEK_API_KEY
```

Three things that keep tripping the answer up:

- **Empty `api_key` in `config.yaml` is normal, not a misconfiguration** — aux features sitting at
  `provider: auto` inherit the main model's credential. Say "inherited", not "missing".
- **`source=manual` in `auth.json`** means the value lives in the credential pool, not in `.env`.
  Report it as configured, with its location — not as unset.
- **`.env` is plaintext on disk.** Whenever a key is reported, add the rotation note: `security.redact_secrets`
  protects tool output and logs, not the file itself.

