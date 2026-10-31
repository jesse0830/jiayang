#!/usr/bin/env python3
"""软件工厂排产负荷核算 + 缺口/释放汇总（表头驱动，不写死列序号）。

用法：
  PYTHONPATH= /usr/bin/python3 load_calc.py --role DE \
      --schedule W44=/tmp/w44.txt W43=/tmp/w43.txt \
      --roster /tmp/roster.txt --json /tmp/load.json

输入：每行以 "|" 分隔的文本快照，首行表头（可为多行表头，逐关键字独立定位）。
输出：stdout 报告 + 可选 JSON。报告较长时一定要 --json 落盘再 read_file 读回。
"""
import argparse
import json
import re
import sys
from collections import defaultdict

HOURS_PER_WEEK = 5.0  # 5 人天/周 = 100%

NOISE = {"", "——", "—", "-", "－", "无", "暂无", "待定", "？？", "？", "暂缺", "新人", "数据开发", "/", "/"}
WEIGHT_RE = re.compile(r"[（(]\s*(\d+(?:\.\d+)?)\s*[）)]")
TAIL_RE = re.compile(r"[\s\-－—_]*\d+(?:\.\d+)?\s*$")
SPLIT_RE = re.compile(r"[、,，/;；\n]+")

ROLE_KEYS = {
    "DE": ["de", "配置开发"],
    "AE": ["ae", "应用"],
    "IE": ["ie", "实施"],
    "TL": ["tl"],
    "DATA": ["数据"],
}
WORK_KEYS = ["工作量", "人天"]
GAP_KEYS = ["纪要", "备注", "说明"]
RELEASE_WORDS = ["撤出", "释放", "结束", "收尾", "验收", "上线", "转出"]


def read_rows(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            parts = line.split("|")
            if parts and not parts[0].strip() and len(parts) > 1:
                parts = parts[1:]  # 快照常以 "|" 开头
            rows.append([p.strip() for p in parts])
    return rows


def norm(s):
    return re.sub(r"\s+", "", (s or "")).lower()


def find_col(rows, keys, header_scan=6):
    """逐关键字在前 N 行独立定位：先精确匹配，再包含匹配。返回 (idx, header_row)。"""
    for key in keys:
        for i, row in enumerate(rows[:header_scan]):
            cells = [norm(c) for c in row]
            if key in cells:
                return cells.index(key), i
    for key in keys:
        for i, row in enumerate(rows[:header_scan]):
            for j, c in enumerate(row):
                if key and key in norm(c):
                    return j, i
    return None, None


def parse_cell(cell, name_fix=None):
    """返回 [(姓名, 权重)]。剥掉括号权重、尾部数字、噪声词，并纠错人名。"""
    cell = (cell or "").strip()
    if not cell or cell in NOISE:
        return []
    m = WEIGHT_RE.search(cell)
    weight = float(m.group(1)) if m else 1.0
    if m:
        cell = cell.replace(m.group(0), "")
    out = []
    for part in SPLIT_RE.split(cell):
        p = part.strip().strip("（）()").strip()
        p = TAIL_RE.sub("", p).strip()
        if not p or p in NOISE:
            continue
        if name_fix and p in name_fix:
            p = name_fix[p]
        out.append((p, weight))
    return out


def load_name_fix(path):
    """可选：JSON {排产表写法: 花名册写法}。"""
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def roster_index(path):
    """花名册：返回 {姓名: {岗位, 基地, 状态}}。列位置按表头定位。"""
    if not path:
        return {}
    rows = read_rows(path)
    idx = {}
    cols = {}
    for k in ["姓名", "岗位", "基地", "驻地", "在职"]:
        cols[k], _ = find_col(rows, [k])
    for row in rows:
        def get(k):
            i = cols.get(k)
            return row[i] if i is not None and i < len(row) else ""
        name = get("姓名")
        if not name:
            continue
        idx[name] = {
            "岗位": get("岗位"),
            "基地": get("基地") or get("驻地"),
            "状态": get("在职"),
        }
    return idx


def analyse(path, role, name_fix=None):
    rows = read_rows(path)
    wcol, _ = find_col(rows, WORK_KEYS)
    rcol, _ = find_col(rows, ROLE_KEYS.get(role, [role.lower()]))
    if wcol is None or rcol is None:
        return {"error": f"未定位到列 workload={wcol} role={rcol}"}

    proj_col, _ = find_col(rows, ["项目"])
    task_col, _ = find_col(rows, ["任务"])
    gap_cols = [find_col(rows, [k])[0] for k in GAP_KEYS]
    gap_cols = [c for c in gap_cols if c is not None]

    per = defaultdict(float)
    proj = defaultdict(lambda: [0.0, set()])
    total = 0.0
    gaps, releases = [], []
    ntask = 0

    for row in rows:
        def get(i):
            return row[i] if i is not None and i < len(row) else ""
        people = parse_cell(get(rcol), name_fix)
        try:
            work = float(re.sub(r"[^0-9.]", "", get(wcol)) or 0)
        except ValueError:
            work = 0.0
        if not people and work <= 0:
            continue
        ntask += 1
        total += work
        wsum = sum(w for _, w in people) or 1.0
        for name, w in people:
            per[name] += work * w / wsum
        pname = get(proj_col) or "（未填项目）"
        proj[pname][0] += work
        for name, _ in people:
            proj[pname][1].add(name)

        text = " ".join(get(c) for c in gap_cols)
        if "缺" in text:
            gaps.append({
                "项目": pname, "任务": get(task_col),
                "工作量": work, "人数": len(people), "纪要": text.strip(),
            })
        elif any(k in text for k in RELEASE_WORDS):
            releases.append({
                "项目": pname, "任务": get(task_col),
                "人数": len(people), "纪要": text.strip(),
            })

    return {
        "role": role, "file": path, "tasks": ntask,
        "total_mandays": round(total, 2),
        "headcount": len(per),
        "avg": round(total / len(per), 2) if per else 0,
        "per_person": {k: round(v, 2) for k, v in sorted(per.items(), key=lambda x: -x[1])},
        "by_project": {k: {"mandays": round(v[0], 2), "headcount": len(v[1])}
                       for k, v in sorted(proj.items(), key=lambda x: -x[1][0])},
        "gaps": gaps, "releases": releases,
    }


def bucket(val):
    if val > HOURS_PER_WEEK + 1e-9:
        return "超载"
    if abs(val - HOURS_PER_WEEK) < 1e-9:
        return "满载"
    if val >= 4.0:
        return "90%"
    if val >= 3.0:
        return "60-80%"
    if val > 0:
        return "轻负荷"
    return "零负荷"


def report(res, roster):
    if "error" in res:
        print(f"[{res['file']}] 解析失败：{res['error']}")
        return
    print(f"=== {res['file']}  {res['role']} 线 ===")
    print(f"任务 {res['tasks']} 行 | 工作量 {res['total_mandays']} 人天 | 在册 {res['headcount']} 人 | 人均 {res['avg']}")
    groups = defaultdict(list)
    for name, v in res["per_person"].items():
        groups[bucket(v)].append(f"{name}{v}")
    for k in ["超载", "满载", "90%", "60-80%", "轻负荷", "零负荷"]:
        if groups[k]:
            print(f"  {k}({len(groups[k])}): {'、'.join(groups[k])}")
    print("  -- 产能集中度 --")
    for p, d in list(res["by_project"].items())[:10]:
        share = d["mandays"] / res["total_mandays"] * 100 if res["total_mandays"] else 0
        flag = "  <<超15%风险" if share > 15 else ""
        print(f"  {p}: {d['mandays']} 人天 / {d['headcount']} 人 / {share:.0f}%{flag}")
    if res["gaps"]:
        print(f"  -- 缺口 {len(res['gaps'])} 处（人数×周数×5=人天需求）--")
        for g in res["gaps"]:
            print(f"  [{g['项目']}] {g['任务']} | {g['纪要'][:60]}")
    if res["releases"]:
        print(f"  -- 释放/收尾线索 {len(res['releases'])} 条（核对具体日期）--")
        for g in res["releases"]:
            print(f"  [{g['项目']}] {g['纪要'][:60]}")
    missing = [n for n in res["per_person"] if n not in roster]
    if roster and missing:
        print(f"  !! 人名未在花名册匹配（建映射表）：{'、'.join(missing)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", default="DE")
    ap.add_argument("--schedule", nargs="+", required=True, help="W44=/path ...")
    ap.add_argument("--roster")
    ap.add_argument("--name-fix", help="JSON 映射 {排产表写法: 花名册写法}")
    ap.add_argument("--json", help="把结果写到这个路径")
    args = ap.parse_args()

    name_fix = load_name_fix(args.name_fix)
    roster = roster_index(args.roster)
    out = {}
    for item in args.schedule:
        label, _, path = item.partition("=")
        if not path:
            label, path = path or item, item
        res = analyse(path, args.role, name_fix)
        report(res, roster)
        out[label] = res
        print()
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        print(f"JSON -> {args.json}")


if __name__ == "__main__":
    main()
