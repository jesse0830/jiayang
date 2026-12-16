#!/usr/bin/env python3
"""「由此可以推出」型逻辑题的穷举复核脚本。

判定口径：设 S = 满足全部前提/条件的方案集合。
    选项 f 必然为真  <=>  forall s in S: f(s) 为真
    S 内找到一个 f 为假的方案  =>  该项可被推翻（不是答案）
    S 为空  =>  前提自相矛盾 —— 条件翻译一定写错了，回头查，不要交付

布尔题（形式逻辑：假言、连锁、真假话）用 entailed()。
比例/数值题（份额、人数、区间约束）用 grid_check()。
两者都返回 (结果, 反例)：结果是 True / False / None，反例是 dict 便于写进解析。

直接跑本文件会执行 __main__ 的自检（结果应全部符合注释）。
"""

import itertools
from fractions import Fraction


def entailed(var_names, premises, option):
    """枚举 2^n 个赋值，返回 (option 是否在所有模型下为真, 反例)。"""
    models = []
    for values in itertools.product((False, True), repeat=len(var_names)):
        m = dict(zip(var_names, values))
        if all(p(m) for p in premises):
            models.append(m)
    if not models:
        return None, None
    for m in models:
        if not option(m):
            return False, m
    return True, None


def grid_check(parts, steps, premises, option):
    """比例/数值题：每部分取 0/steps, 1/steps, ..., 1，只留总和为 1 的组合。

    parts: 变量名列表；steps: 网格步数（12 表示以 1/12 为粒度，需能被常见分母整除）。
    premises / option 收到 dict[name] -> Fraction。
    """
    grid = [[Fraction(k, steps) for k in range(steps + 1)] for _ in parts]
    models = []
    for combo in itertools.product(*grid):
        if sum(combo) != 1:
            continue
        m = dict(zip(parts, combo))
        if all(p(m) for p in premises):
            models.append(m)
    if not models:
        return None, None
    for m in models:
        if not option(m):
            return False, m
    return True, None


if __name__ == "__main__":
    # 例 1：「只有通过初试，才能参加复试」= 复试 -> 初试
    V = ["init", "retest"]
    pre = [lambda m: (not m["retest"]) or m["init"]]
    print("例1 A 初试->复试 (应为 False):",
          entailed(V, pre, lambda m: (not m["init"]) or m["retest"]))
    print("例1 C 复试->初试 (应为 True):",
          entailed(V, pre, lambda m: (not m["retest"]) or m["init"]))

    # 例 2：连锁 甲->乙, 乙->丙, 非丙
    V = ["jia", "yi", "bing"]
    pre = [
        lambda m: (not m["jia"]) or m["yi"],
        lambda m: (not m["yi"]) or m["bing"],
        lambda m: not m["bing"],
    ]
    print("例2 甲 (应为 False):", entailed(V, pre, lambda m: m["jia"]))
    print("例2 非甲 (应为 True):", entailed(V, pre, lambda m: not m["jia"]))

    # 例 3：比例题骨架（五方向占比 + 硬约束 + 假言），条件是按题图转述的编码，非原题原文。
    # 要点：硬约束 bond >= 1/6 与「stock < 1/3 -> bond = 0」相撞 => stock >= 1/3。
    parts = ["gold", "stock", "bond", "fund", "fx"]
    pre = [
        lambda m: m["bond"] >= Fraction(1, 6),                                        # (4) 硬约束
        lambda m: m["gold"] <= Fraction(1, 2) or (m["fund"] == 0 and m["fx"] == 0),    # (1)
        lambda m: m["stock"] >= Fraction(1, 3) or (m["fx"] == 0 and m["bond"] == 0),  # (2)
        lambda m: m["fx"] >= Fraction(1, 4) or (m["stock"] == 0 and m["bond"] == 0),  # (3)
    ]
    print("例3 股票>=1/4 (应为 True):",
          grid_check(parts, 12, pre, lambda m: m["stock"] >= Fraction(1, 4)))
