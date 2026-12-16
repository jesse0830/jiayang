#!/usr/bin/env python3
"""逐句溯源审计：核对 markdown 笔记里的英文引句是否真出自给定语料。

用法:
  PYTHONPATH= python3 quote_provenance_audit.py <note.md> <corpus_dir> \
      [--threshold 0.95] [--report report.txt]

语料约定: <corpus_dir>/*.txt，文件名前 4 位为年份（真题解析按年抽出的纯文本）。
笔记约定: 引句写成 `**12.** ★★ English sentence ...`，行内若出现 4 位年份即视为「标注年份」。
输出: report.txt 逐句 覆盖率 / 命中年份 / 判定；stdout 只留汇总行 `done <n> <flagged>`。

度量说明: 覆盖率 = matching blocks 里归属到原句的字符数 / len(原句)。
不要改成 SequenceMatcher.ratio() —— 窗口长于原句时多出的字符进分母，比值被系统性压低。
"""
import argparse
import difflib
import os
import re
import sys
import unicodedata

CJK = re.compile(r"[\u3000-\u9fff\uff00-\uffef]")
LINE = re.compile(r"^\*\*\s*(\d+)\s*\.\s*\*\*\s*(.+)$")


def norm(s):
    s = s.replace("\u00ad", "").replace("\u3000", " ")
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'),
                 ("\u201d", '"'), ("\u2014", "-"), ("\u2013", "-"),
                 ("\u2011", "-")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[^a-z0-9']", "", s.lower())


def load_corpus(path):
    corpus = {}
    for fn in sorted(os.listdir(path)):
        if not fn.endswith(".txt"):
            continue
        year = fn[:4]
        if not year.isdigit():
            continue
        with open(os.path.join(path, fn), encoding="utf-8", errors="ignore") as f:
            corpus[year] = norm(f.read())
    return corpus


def coverage(t, c):
    """原句字符被语料匹配上的比例；找不到锚点返回 0.0。"""
    for n in (10, 8, 6):
        if len(t) < n:
            continue
        i = c.find(t[:n])
        if i >= 0:
            win = c[max(0, i - 60): i + len(t) + 120]
            sm = difflib.SequenceMatcher(None, t, win, autojunk=False)
            return sum(b.size for b in sm.get_matching_blocks()) / len(t)
    return 0.0


def parse_notes(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = LINE.match(line.rstrip("\n"))
            if not m:
                continue
            num, rest = int(m.group(1)), m.group(2)
            rest = rest.lstrip("★").strip()
            cut = CJK.search(rest)
            sent = (rest[:cut.start()] if cut else rest).strip(" |·-")
            sent = re.sub(r"\s+", " ", sent)
            if not re.match(r"^[A-Za-z]", sent):
                continue
            years = re.findall(r"(20\d{2})", m.group(2))
            out.append((num, sent, years[0] if years else ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("note")
    ap.add_argument("corpus_dir")
    ap.add_argument("--threshold", type=float, default=0.95)
    ap.add_argument("--report", default="report.txt")
    a = ap.parse_args()

    corpus = load_corpus(a.corpus_dir)
    if not corpus:
        print("corpus empty:", a.corpus_dir)
        return 2

    rows, flagged, checked = [], [], 0
    for num, sent, declared in parse_notes(a.note):
        t = norm(sent)
        if len(t) < 20:
            continue
        checked += 1
        best_year, best_cov = "", 0.0
        for year, c in corpus.items():
            cov = coverage(t, c)
            if cov > best_cov:
                best_year, best_cov = year, cov
        ok = best_cov >= a.threshold
        year_ok = (not declared) or declared == best_year
        verdict = "OK" if (ok and year_ok) else "FLAG"
        rows.append("| %d | %.3f | %s | %s | %s |" % (
            num, best_cov, best_year or "-", declared or "-", verdict))
        if verdict == "FLAG":
            flagged.append((num, best_cov, best_year, declared, sent))

    lines = ["# 溯源审计", "",
             "| # | cover | 命中 | 标注 | 判定 |", "|---|---|---|---|---|"] + rows
    if flagged:
        lines += ["", "## FLAGGED"]
        for num, cov, year, declared, sent in flagged:
            lines.append("- #%d cover=%.3f 命中=%s 标注=%s :: %s"
                         % (num, cov, year or "-", declared or "-", sent))
    with open(a.report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("corpus years:", ",".join(sorted(corpus)))
    print("done %d %d" % (checked, len(flagged)))
    for num, cov, year, declared, sent in flagged[:20]:
        print("FLAG #%d cover=%.3f hit=%s declared=%s"
              % (num, cov, year or "-", declared or "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
