#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Value-safe credential inventory for a Hermes install.

Prints WHERE secrets come from -- never WHAT they are. Output is restricted to
names, file/line locations, SET/EMPTY/ENV-REF state, and same=True/False
identity booleans. It deliberately emits no value, no length, no prefix/suffix,
no hash, and no masked middle: a scratch file holding any of those outlives the
turn that wrote it, and reading it back later is the leak.

Usage:
    python3 secret_audit.py                       # inventory only
    python3 secret_audit.py --same DEEPSEEK_API_KEY   # + who else provides that name

Exit code is always 0; read the text.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HOME = os.path.expanduser("~")
HERMES = os.environ.get("HERMES_HOME") or os.path.join(HOME, ".hermes")

SECRETISH = re.compile(r"(api_?key|token|secret|passw|credential|private_?key|pat$)", re.I)
NONSECRET = re.compile(r"(url|endpoint|path|dir|timeout|model|ttl|expir|enabled|mode|header|prefix)", re.I)
ASSIGN = r"(?:export\s+)?{name}\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s;#]+))"


def sha(v):
    return hashlib.sha256(v.strip().encode()).hexdigest()


def state(v):
    return "SET" if v and v.strip() else "EMPTY"


def read_text(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def audit_env(out):
    p = os.path.join(HERMES, ".env")
    txt = read_text(p)
    out.append("== %s ==" % p)
    if txt is None:
        out.append("   (not found)")
        return {}
    vals = {}
    for i, ln in enumerate(txt.splitlines(), 1):
        s = ln.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k = k.strip()
        if k.startswith("export "):
            k = k[7:].strip()
        v = v.strip().strip('"').strip("'")
        vals[k] = v
        out.append("   L%-4d %-30s %s" % (i, k, state(v)))
    return vals


def audit_config(out):
    p = os.path.join(HERMES, "config.yaml")
    txt = read_text(p)
    out.append("\n== %s (secret-looking keys only) ==" % p)
    if txt is None:
        out.append("   (not found)")
        return
    hits = 0
    for i, ln in enumerate(txt.splitlines(), 1):
        m = re.match(r"^\s*([A-Za-z0-9_.\-]+):\s*(.*)$", ln)
        if not m:
            continue
        k, v = m.group(1), m.group(2)
        if not SECRETISH.search(k) or NONSECRET.search(k):
            continue
        v = re.sub(r"\s+#.*$", "", v).strip().strip('"').strip("'")
        if v in ("", "null", "~"):
            st = "EMPTY"
        elif v.startswith("$"):
            st = "ENV-REF"
        else:
            st = "SET"
        out.append("   L%-4d %-30s %s" % (i, k, st))
        hits += 1
    if not hits:
        out.append("   (no secret-looking keys)")
    out.append("   note: EMPTY api_key is normal where provider: auto inherits the main model")


def audit_auth(out):
    p = os.path.join(HERMES, "auth.json")
    out.append("\n== %s (credential pools, names only) ==" % p)
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        out.append("   (not found / unreadable)")
        return
    pools = data.get("credential_pool")
    if not isinstance(pools, dict) or not pools:
        out.append("   (no credential_pool)")
        return
    for prov, entries in pools.items():
        if not isinstance(entries, list):
            continue
        for n, e in enumerate(entries):
            if not isinstance(e, dict):
                continue
            fields = [f for f in ("access_token", "refresh_token", "api_key", "id_token")
                      if state(str(e.get(f) or "")) == "SET"]
            out.append("   %s[%d] label=%s auth_type=%s source=%s base_url=%s has=%s" % (
                prov, n, e.get("label", "-"), e.get("auth_type", "-"), e.get("source", "-"),
                e.get("base_url", "-"), ",".join(fields) or "none"))
    out.append("   note: source=manual means the value lives here, not in .env")


def same(name, env_vals, out):
    baseline = os.path.join(HERMES, ".env")
    out.append("\n== identity check: %s vs %s ==" % (name, baseline))
    ref = env_vals.get(name)
    if not ref or not ref.strip():
        out.append("   baseline MISSING/EMPTY in .env -- cannot compare")
        return
    h = sha(ref)

    codex_toml = os.path.join(HOME, ".codex", "config.toml")
    txt = read_text(codex_toml)
    if txt:
        for i, ln in enumerate(txt.splitlines(), 1):
            m = re.search(r"env_key\s*=\s*[\"']([\w]+)[\"']", ln)
            if m:
                out.append("   codex config.toml:L%d expects env_key=%s" % (i, m.group(1)))

    def report(src, val, literal=True):
        if val is None:
            out.append("   %-42s absent" % src)
        elif not val.strip():
            out.append("   %-42s EMPTY" % src)
        elif literal and re.search(r"[\$`]", val):
            out.append("   %-42s expression reference (not compared)" % src)
        else:
            out.append("   %-42s same=%s" % (src, sha(val) == h))

    report("process env", os.environ.get(name))

    if sys.platform == "darwin":
        try:
            got = subprocess.run(["launchctl", "getenv", name], capture_output=True,
                                 text=True, timeout=5)
            report("launchctl getenv (GUI-launched apps)",
                   got.stdout if got.returncode == 0 else None)
        except (OSError, subprocess.SubprocessError):
            out.append("   %-42s unavailable" % "launchctl getenv (GUI-launched apps)")

    files = [os.path.join(HOME, f) for f in (
        ".zshrc", ".zprofile", ".bash_profile", ".bashrc", ".profile")]
    files.append(os.path.join(HOME, ".codex", "set-deepseek-env.sh"))
    pat = re.compile(ASSIGN.format(name=re.escape(name)))
    for f in files:
        t = read_text(f)
        if t is None:
            continue
        for i, ln in enumerate(t.splitlines(), 1):
            if ln.strip().startswith("#"):
                continue
            m = pat.search(ln)
            if m:
                val = next((g for g in m.groups() if g is not None), "")
                report("%s:L%d" % (os.path.basename(f), i), val)

    out.append("   reminder: launchctl values are a snapshot -- re-run the injector or restart
"
               "   the GUI app after rotating the key, or it keeps using the revoked one")


def main():
    out = ["# value-safe credential inventory (no values, no lengths, no hashes)"]
    env_vals = audit_env(out)
    audit_config(out)
    audit_auth(out)
    if "--same" in sys.argv:
        i = sys.argv.index("--same")
        if i + 1 < len(sys.argv):
            same(sys.argv[i + 1], env_vals, out)
        else:
            out.append("\n--same needs an env var name")
    print("\n".join(out))


if __name__ == "__main__":
    main()
