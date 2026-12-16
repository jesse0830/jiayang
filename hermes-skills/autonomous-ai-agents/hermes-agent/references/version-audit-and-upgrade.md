# Version audit & upgrade — "does my client need an upgrade?"

Answers "需要升级吗" for Hermes itself (runtime + desktop app + source tree) and for the CLI/GUI tools around it (Codex CLI, ChatGPT.app, Obsidian, 飞书/WPS).

## Non-negotiables

- **Never state a version from memory.** Every number in the answer comes from a command in this session. If a probe returns nothing, report "未取到" and re-run it — do not fill the gap with a plausible guess.
- **Name the object before the verdict.** "Client" is ambiguous: runtime, desktop app, source tree, and an unrelated GUI app have four different upgrade paths. Audit each separately, one row per object.
- **A cached remote ref is not upstream truth.** `git log -1 origin/main` tells you when you last fetched, nothing about the real head. Only an API/release lookup counts.

## 1. Collect the local facts

Batch these into one short call, writing any long output to `/tmp` first (see Pitfalls).

```bash
hermes --version        # v0.22.0+119.g0e427d7 (2026.9.24) · upstream <sha> · local <sha> (+N carried commits)
cd "$HERMES_HOME/hermes-agent" && git log -1 --format='%h %ad %s' --date=iso origin/main
git rev-list --count HEAD..origin/main; git rev-list --count origin/main..HEAD; git status -sb | head -3
```

Parsing `hermes --version`: base released version · date · **upstream base commit** · **local sha** · `+N carried commits` = local commits not on upstream, which a rebase must preserve (plugin repins are the usual conflict site).

Desktop bundle (builds land **inside the repo**, not `/Applications` — never infer install path from `/Applications` or `mdfind`):

```bash
python3 -c "import plistlib,sys;d=plistlib.load(open(sys.argv[1],'rb'));print(d['CFBundleShortVersionString'], d.get('CFBundleVersion'))" \
  "$HERMES_HOME/hermes-agent/apps/desktop/release/mac-arm64/Hermes.app/Contents/Info.plist"
stat -f '%Sm %N' "$HERMES_HOME/hermes-agent/apps/desktop/release/mac-arm64/Hermes.app/Contents/MacOS/Hermes"
ps -Ao pid,command | grep "Hermes.app/Contents/MacOS" | grep -v grep   # what is actually running
```

The `.app` version legitimately lags the runtime (e.g. runtime 0.22.x, app 0.17.x built weeks earlier) — that is a **rebuild** problem, not a release problem. Say so explicitly.

CLI tools:

```bash
codex --version; ls -l "$(command -v codex)"      # .../lib/node_modules/@openai/codex → npm global
for a in ChatGPT Obsidian Lark wpsoffice; do defaults read "/Applications/$a.app/Contents/Info.plist" CFBundleShortVersionString 2>/dev/null | sed "s/^/$a /"; done
```

## 2. Get upstream truth — channel selection (China network)

Probe the channel before promising an upgrade; the answer often changes here:

| Channel | Result to expect |
|---|---|
| `https://github.com/...` direct | times out (`curl exit 28`) on a blocked network |
| `gitcode.com` mirror as `origin` | `git ls-remote` fails with `could not read Username` until credentials are configured — and cached refs frozen since the last fetch |
| `http://127.0.0.1:7897` (Clash) | only when the proxy is actually running; check `nc -z 127.0.0.1 7897` |
| `https://gh-proxy.com/https://api.github.com/...` | **works, read-only REST** — use for commits/compare/releases |
| `https://gh-proxy.com/https://github.com/....git` via `git ls-remote` | git smart-HTTP hangs; do not use for fetching code |

```bash
P=https://gh-proxy.com/https://api.github.com/repos/NousResearch/hermes-agent
curl -s "$P/commits/main" -o /tmp/up.json            # head sha + committer.date
curl -s "$P/compare/<local-base-sha>...main" -o /tmp/cmp.json   # status / ahead_by / behind_by — may 404 on a 20k-commit span
```

**Commits in a time window** (robust when `compare` is too large):

```bash
curl -sD /tmp/h.txt "$P/commits?sha=main&since=2026-01-01T00:00:00Z&per_page=1" -o /dev/null
# last page=N in the Link header ≈ total commits in that window
grep -o 'page=[0-9]*' /tmp/h.txt | tail -2
```

Cross-check the window against second windows (1 day / 7 days / 5 weeks): a repo this hot is ~200 commits/day, so "2 万提交 / 5 周" is coherent, not a parsing bug. Quote the window you measured and never present a commit count without it.

Other lookups that work through a plain (unproxied) connection:

- npm latest: `curl -s https://registry.npmmirror.com/@openai/codex | python3 -c "import sys,json;print(json.load(sys.stdin)['dist-tags']['latest'])"`
- any public release: `$P/releases/latest` → `tag_name` + `published_at` (e.g. `obsidianmd/obsidian-releases` for Obsidian)

Closed-source Chinese GUI apps (飞书, WPS) expose no public version API — state that and stop; do not invent a "latest".

## 3. Report shape

One table: 对象 | 当前版本(实取) | 目标版本(实取) | 判断. Then three buckets: 直接可升 / 卡网络 / 无需处理. Give the exact command per row, and state priority: CLI/npm upgrades first (no restart), Hermes runtime last (restarts the backend and forces a desktop rebuild).

## 4. Upgrade order and risks

1. **Codex CLI** — `npm i -g @openai/codex@latest` (npmmirror reachable, no proxy). Afterwards re-verify the custom provider still resolves (`references/deepseek-provider.md` in the `codex` skill) with a real file-editing run.
2. **Hermes runtime** — needs a GitHub channel that actually fetches: start the proxy or configure mirror credentials first. Then `git fetch upstream main` + `hermes update`/rebase, preserving the `+N carried commits`.
3. **Hermes desktop app** — rebuild from the same tree, never leave the old `.app` in place:
   ```bash
   cd "$HERMES_HOME/hermes-agent/apps/desktop" && npm ci && npm run build   # dev build
   npm run dist:mac                                                          # repackage the .app
   ```
4. **Warn before acting**: the runtime upgrade restarts backend/gateway — an in-progress desktop chat drops. Ask first; read-only audit needs no permission.

## Pitfalls

- **Long probes get compressed to "1 lines output".** Redirect each probe to a file (`> /tmp/x.txt 2>&1`) and read it back in ranges; keep merged batches short. A single call combining full-disk `mdfind`, npm metadata, and `brew outdated` hits the 150s timeout outright.
- **`grep '^Link:'`-terminated pipelines exit 1 when the header is absent.** Append `|| true` or evaluate each segment separately, otherwise a successful fetch looks like a failure.
- **`mdfind -name X.app` scans the whole disk** — scope with `-onlyin /Applications`, or skip it and read the known repo path directly.
- **Don't upgrade the desktop app independently of the runtime.** They share one source tree; rebuilding from a newer tree without the runtime gives a version-mismatched pair that fails in confusing ways.
