# -*- coding: utf-8 -*-
"""Merge the 4 card JSON files, run global de-dup, assign stable ids.

Outputs:
  data/merged/cards.json                final array (consumed by build_html.py)
  data/merged/report.txt                stats / warnings
  data/merged/duplicate_candidates.tsv  near-duplicate pairs for manual review
  data/merged/removed.json             cards auto-removed as exact duplicates
"""
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "merged"
OUT.mkdir(parents=True, exist_ok=True)

INPUTS = [
    ("s1", "科目一", ROOT / "data" / "subject1" / "core.json"),
    ("s1", "科目一", ROOT / "data" / "subject1" / "num.json"),
    ("s2", "科目二", ROOT / "data" / "subject2" / "core.json"),
    ("s2", "科目二", ROOT / "data" / "subject2" / "num.json"),
]

CANON = {
    "s1": [
        "第一章 金融市场与资产管理",
        "第二章 基金概述",
        "第三章 基金法律法规体系和监管体系",
        "第四章 基金市场参与主体及其从业人员的法规要求",
        "第五章 基金活动的法规要求",
        "第六章 基金管理人的合规管理、风险管理和内部控制",
        "第七章 基金职业道德规范",
        "第八章 基金行业文化建设",
        "数字考点专项",
        "速记手册专项",
    ],
    "s2": [
        "第一章 证券投资基金概述",
        "第二章 基金的类型",
        "第三章 投资管理基础",
        "第四章 权益投资",
        "第五章 固定收益投资",
        "第六章 衍生工具",
        "第七章 另类投资",
        "第八章 投资管理流程",
        "第九章 投资组合管理",
        "第十章 投资交易管理",
        "第十一章 投资风险管理",
        "第十二章 基金的业绩评价",
        "第十三章 基金的募集、交易与登记",
        "第十四章 基金的投资交易与结算",
        "第十五章 基金的估值、费用与会计核算",
        "第十六章 基金的利润分配与税收",
        "第十七章 基金的信息披露",
        "第十八章 基金销售基础知识",
        "数字考点专项",
        "速记手册专项",
    ],
}
TYPE_ORDER = {"concept": 0, "number": 1, "process": 2}
PUNCT = r"[\s，。、；：？！“”‘’（）()《》\[\]【】\-—~·,.;:?!/'\"％%]"

# 人工复核 duplicate_candidates.tsv 后确认的重复卡（保留另一张），按题干精确匹配删除
MANUAL_REMOVE = {
    "私募基金管理人应在每个会计年度结束后的多长时间内，向基金业协会报送经会计师事务所审计的年度财务报告？",
    "基金产品或者服务的风险等级至少应划分为几个等级、分别是什么？",
    "基础设施基金应当将多少比例以上的合并后基金年度可供分配金额以现金形式分配给投资者？",
    "债券回购作为一种短期融资工具，在各国市场中的最长期限一般不超过多久？",
    "基金募集失败，基金管理人应在多长时间内返还投资人已交纳的款项？",
    "定期开放式债券基金在开放期内和封闭期的杠杆率上限分别是多少？",
    # 债券到期期限：S3 高频数字的四档划分与教材/数字总结的三分类冲突（短<1年、中1~10年、长>10年），
    # 以教材口径的三分类为准，四档拆题删除，改由下方 MANUAL_ADD 的一张三分类卡覆盖。
    "按到期期限划分，短期债券的到期期限为多久？",
    "按到期期限划分，中期债券的到期期限一般为多久？",
    "按到期期限划分，长期债券的到期期限一般为多久？",
    "按到期期限划分，超长期债券的到期期限为多久？",
}
# 人工确认需要合并/修正的卡片：题干 -> 新答案（防止两份资料各写一半）
MANUAL_EDIT = {
    "开放式债券基金和封闭式债券基金的杠杆率上限分别是多少？": "开放式债券基金为140%，封闭式债券基金为200%；定期开放式债券基金在开放期内为140%、封闭期内为200%。"
}
# 人工补卡（跨文件冲突/漏卡时由 Lead 裁决后补入）
MANUAL_ADD = [
    {
        "subject": "s2",
        "chapter": "第五章 固定收益投资",
        "type": "number",
        "front": "按偿还期限分类，债券分为哪几类？各类债券的偿还期限范围是多少？",
        "back": "短期债券：偿还期在1年以下；中期债券：偿还期一般为1~10年；长期债券：偿还期一般为10年以上。",
        "explain": "注意：另一份《高频数字考点》按四档划分（1年以下/1~5年/5~10年/10年以上），考试以教材三分类为准。",
        "src": "《数字总结》P1 第9条",
        "topic": "债券分类",
    },
]


def norm(s: str) -> str:
    return re.sub(PUNCT, "", s or "")


def bigrams(s: str) -> set:
    s = norm(s)
    return {s[i : i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


def dice(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def main():
    warnings, errors = [], []
    cards = []
    for subj, subj_label, path in INPUTS:
        if not path.exists():
            errors.append(f"缺少输入文件 {path}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{path} JSON 解析失败: {e}")
            continue
        raw = data.get("cards") or []
        print(f"{path.name}: {len(raw)} cards")
        for i, c in enumerate(raw):
            front = str(c.get("front", "")).strip()
            back = str(c.get("back", "")).strip()
            if not front or not back:
                errors.append(f"{path.name} #{i + 1} front/back 为空，已跳过")
                continue
            chapter = str(c.get("chapter", "")).strip()
            if chapter not in CANON[subj]:
                warnings.append(f"{path.name} #{i + 1} 非规范章节「{chapter}」: {front[:30]}")
            cards.append(
                {
                    "subject": subj,
                    "subjectLabel": subj_label,
                    "chapter": chapter if chapter in CANON[subj] else "数字考点专项",
                    "type": str(c.get("type", "concept")).strip() or "concept",
                    "front": front,
                    "back": back,
                    "explain": str(c.get("explain", "") or "").strip(),
                    "src": str(c.get("src", "") or "").strip(),
                    "topic": str(c.get("topic", "") or "").strip(),
                    "origin": f"{path.stem}:{i + 1}",
                }
            )
    if errors:
        print("\n".join(errors))
        sys.exit(1)

    # ---- de-dup 1: exact same normalized front ----
    removed = []
    kept = []
    seen = {}
    for c in cards:
        key = norm(c["front"])
        if key in seen:
            removed.append({"reason": "题干完全重复", "kept": seen[key]["origin"], **c})
            continue
        seen[key] = c
        kept.append(c)
    cards = kept

    # ---- de-dup 2: same normalized back + similar front ----
    kept = []
    by_back = {}
    for c in cards:
        bk = norm(c["back"])
        hit = None
        if len(bk) >= 6:
            for prev in by_back.get(bk, []):
                if SequenceMatcher(None, norm(prev["front"]), norm(c["front"])).ratio() >= 0.5:
                    hit = prev
                    break
        if hit:
            removed.append({"reason": "答案相同且题干相近", "kept": hit["origin"], **c})
            continue
        by_back.setdefault(bk, []).append(c)
        kept.append(c)
    cards = kept

    # ---- manual review fixes ----
    manual_removed = 0
    fixed = []
    for c in cards:
        if c["front"] in MANUAL_REMOVE:
            manual_removed += 1
            continue
        if c["front"] in MANUAL_EDIT:
            c["back"] = MANUAL_EDIT[c["front"]]
        fixed.append(c)
    cards = fixed
    if manual_removed:
        print(f"人工去重删除: {manual_removed} 张")
    for m in MANUAL_ADD:
        card = dict(m)
        card["origin"] = "manual"
        cards.append(card)
    if MANUAL_ADD:
        print(f"人工补卡: {len(MANUAL_ADD)} 张")

    # ---- report groups sharing the same answer (possible missed duplicates) ----
    same_back = {}
    for c in cards:
        bk = norm(c["back"])
        if len(bk) >= 6:
            same_back.setdefault(bk, []).append(c)
    same_back_groups = [g for g in same_back.values() if len(g) > 1]

    # ---- near-duplicate candidates for manual review ----
    cand = []
    for i in range(len(cards)):
        for j in range(i + 1, len(cards)):
            a, b = cards[i], cards[j]
            if a["subject"] != b["subject"]:
                continue
            fa, fb = norm(a["front"]), norm(b["front"])
            if min(len(fa), len(fb)) < 6 or abs(len(fa) - len(fb)) > 10:
                continue
            fr = SequenceMatcher(None, fa, fb).ratio()
            br = SequenceMatcher(None, norm(a["back"]), norm(b["back"])).ratio()
            di = dice(bigrams(a["front"]), bigrams(b["front"]))
            score = max(fr, di)
            if fr >= 0.82 or (di >= 0.75 and br >= 0.55):
                cand.append((score, i, j))
    cand.sort(reverse=True)
    with (OUT / "duplicate_candidates.tsv").open("w", encoding="utf-8") as f:
        f.write("score\tA_front\tA_back\tB_front\tB_back\n")
        for score, i, j in cand[:120]:
            a, b = cards[i], cards[j]
            f.write(
                f"{score:.2f}\t{a['front']}\t{a['back']}\t{b['front']}\t{b['back']}\n"
            )

    # ---- sort + assign ids ----
    def sort_key(c):
        return (
            c["subject"],
            CANON[c["subject"]].index(c["chapter"]),
            TYPE_ORDER.get(c["type"], 9),
            c["front"],
        )

    cards.sort(key=sort_key)
    counters = Counter()
    for c in cards:
        counters[c["subject"]] += 1
        c["id"] = f"{c['subject']}-{counters[c['subject']]:04d}"
        c.pop("origin", None)
        c.pop("subjectLabel", None)
    final = [
        {
            "id": c["id"],
            "subject": c["subject"],
            "chapter": c["chapter"],
            "type": c["type"],
            "front": c["front"],
            "back": c["back"],
            "explain": c["explain"],
            "src": c["src"],
            "topic": c["topic"],
        }
        for c in cards
    ]

    (OUT / "cards.json").write_text(
        json.dumps(final, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    (OUT / "removed.json").write_text(json.dumps(removed, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- report ----
    lines = []
    lines.append(f"总卡片数: {len(final)}")
    for subj, label in (("s1", "科目一"), ("s2", "科目二")):
        sub = [c for c in final if c["subject"] == subj]
        lines.append(f"\n== {label}: {len(sub)} 张")
        lines.append("  类型: " + str(dict(Counter(c["type"] for c in sub))))
        for ch, n in Counter(c["chapter"] for c in sub).most_common():
            lines.append(f"    {ch}: {n}")
    lines.append(f"\n自动去重删除: {len(removed)} 张")
    lines.append(f"人工去重删除: {manual_removed} 张")
    lines.append(f"相似题待人工复核: {len(cand)} 对（见 duplicate_candidates.tsv）")
    lines.append(f"答案完全相同组: {len(same_back_groups)} 组（需人工确认是否同义重复）")
    for g in same_back_groups[:15]:
        lines.append("  组: " + " || ".join(c["front"][:26] for c in g))
    if warnings:
        lines.append(f"\nWARN: {len(warnings)} 条")
        lines.extend("  " + w for w in warnings[:40])
    report = "\n".join(lines)
    (OUT / "report.txt").write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"\n-> {OUT / 'cards.json'}")


if __name__ == "__main__":
    main()
