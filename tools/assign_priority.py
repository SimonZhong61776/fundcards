# -*- coding: utf-8 -*-
"""Assign exam-priority tiers to every card: 1=重点/必考(红) 2=次重点(黄) 0=普通.

Heuristic = 材料高频标识 + 题型 + 数字/期限/公式关键词 + 章节权重, then rank within
each subject (red = top 28%, yellow = next 38%). Manual overrides supported via
data/merged/priority_override.json  {"s1-0123": 1, ...}

Writes priority back into data/merged/cards.json and data/merged/priority_report.tsv
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARDS = ROOT / "data" / "merged" / "cards.json"
REPORT = ROOT / "data" / "merged" / "priority_report.tsv"
OVERRIDE_FILES = [
    ROOT / "data" / "merged" / "priority_override_s1.json",
    ROOT / "data" / "merged" / "priority_override_s2.json",
    ROOT / "data" / "merged" / "priority_override.json",
]

HIGH_YIELD_SRC = ("高频数字", "高频", "必考")
SRC_WEIGHT = [
    ("核心考点", 5),
    ("高频数字", 5),
    ("速记手册", 4),
    ("数字总结", 4),
]
NUM_UNIT = re.compile(
    r"\d+(?:\.\d+)?\s*(?:%|％|年|个月|日|天|个工作日|工作日|人|万元|亿元|元|倍|次|小时|分钟|个?月)"
)
FORMULA_HINT = re.compile(r"=|公式|计算")
KEYWORD_SCORES = [
    ("列举", 1), ("包括哪些", 1), ("哪几类", 1), ("哪几种", 1), ("哪些", 1),
    ("原则", 1), ("职责", 1), ("功能", 1), ("分类", 1), ("条件", 1),
    ("要素", 1), ("目标", 1), ("作用", 1), ("要求", 1), ("区别", 1),
    ("不得超过", 1), ("不得低于", 1), ("不少于", 1), ("上限", 1), ("下限", 1),
    ("公式", 1), ("计算", 1), ("定义", 0),
]
LOW_CHAPTER_HINT = ("行业文化建设",)
MID_CHAPTER_HINT = ("职业道德", "合规管理", "反洗钱")
CHAPTER_WEIGHT = {
    "第五章 基金活动的法规要求": 2,
    "第四章 基金市场参与主体及其从业人员的法规要求": 1,
    "第二章 基金概述": 1,
    "第三章 基金法律法规体系和监管体系": 1,
    "第二章 基金的类型": 1,
    "第十三章 基金的募集、交易与登记": 1,
    "第十七章 基金的信息披露": 1,
    "第五章 固定收益投资": 1,
    "第三章 投资管理基础": 1,
}


def score_card(c):
    s = 0
    text = c["front"] + c["back"] + c.get("explain", "")
    src = c.get("src", "")
    for key, w in SRC_WEIGHT:
        if key in src:
            s += w
            break
    kw = sum(w for k, w in KEYWORD_SCORES if k in text)
    s += min(kw, 4)
    if NUM_UNIT.search(c["back"]):
        s += 1
    if FORMULA_HINT.search(c["back"]):
        s += 1
    s += CHAPTER_WEIGHT.get(c["chapter"], 0)
    if any(h in c["chapter"] for h in LOW_CHAPTER_HINT):
        s -= 3
    if any(h in c["chapter"] for h in MID_CHAPTER_HINT):
        s -= 1
    return s


def main():
    cards = json.loads(CARDS.read_text(encoding="utf-8"))
    overrides = {}
    for f in OVERRIDE_FILES:
        if f.exists():
            overrides.update(json.loads(f.read_text(encoding="utf-8")))
    print(f"人工复核覆盖: {len(overrides)} 张")

    by_subject = {}
    for c in cards:
        c["_score"] = score_card(c)
        by_subject.setdefault(c["subject"], []).append(c)

    for subj, group in by_subject.items():
        group.sort(key=lambda c: c["_score"], reverse=True)
        n = len(group)
        red_n = round(n * 0.28)
        yellow_n = round(n * 0.38)
        for i, c in enumerate(group):
            if i < red_n:
                c["priority"] = 1
            elif i < red_n + yellow_n:
                c["priority"] = 2
            else:
                c["priority"] = 0
    for c in cards:
        if c["id"] in overrides:
            c["priority"] = int(overrides[c["id"]])
        if "priority" not in c:
            c["priority"] = 0

    for c in cards:
        c.pop("_score", None)
    cards.sort(key=lambda c: (c["subject"], c["id"]))
    CARDS.write_text(json.dumps(cards, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    rows = ["id\tsubject\tpriority\tchapter\ttype\tfront\tsrc"]
    for c in cards:
        rows.append(
            f"{c['id']}\t{c['subject']}\t{c['priority']}\t{c['chapter']}\t{c['type']}\t{c['front']}\t{c['src']}"
        )
    REPORT.write_text("\n".join(rows), encoding="utf-8")

    for subj in ("s1", "s2"):
        sub = [c for c in cards if c["subject"] == subj]
        dist = {p: sum(1 for c in sub if c["priority"] == p) for p in (1, 2, 0)}
        print(f"{subj}: total={len(sub)}  重点={dist[1]}  次重点={dist[2]}  普通={dist[0]}")
    print(f"-> {CARDS}")
    print(f"-> {REPORT}")


if __name__ == "__main__":
    main()
