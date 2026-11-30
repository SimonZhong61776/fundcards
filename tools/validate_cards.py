# -*- coding: utf-8 -*-
"""Validate card JSON files produced by content agents.

Usage:
  python tools/validate_cards.py data/subject1/core.json [more files...]

Reports schema errors, style violations, duplicate/similar cards, and chapter/type stats.
Exit code 1 if any ERROR found.
"""
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

S1_CHAPTERS = [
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
]
S2_CHAPTERS = [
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
]
VALID_TYPES = {"concept", "number", "process"}
BANNED_FRONT = [
    "正确的是", "错误的是", "不正确的是", "说法正确", "说法错误",
    "以下哪", "下列哪", "哪一项", "哪项", "A.", "B.", "C.", "D.",
    "关于", "下列说法", "以下说法",
]
REQUIRED = ["chapter", "type", "front", "back", "src"]


def norm(s: str) -> str:
    return re.sub(r"[\s，。、；：？！“”‘’（）()《》\[\]【】\-—~·,.;:?!/'\"]", "", s or "")


def validate(path: Path):
    errors, warnings = [], []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return [f"JSON 解析失败: {e}"], [], {}
    if not isinstance(data, dict) or "cards" not in data:
        return ["顶层必须是 {meta, cards} 对象"], [], {}
    cards = data.get("cards")
    if not isinstance(cards, list) or not cards:
        return ["cards 必须是非空数组"], [], {}

    subject = (data.get("meta") or {}).get("subject", "")
    chapters = S1_CHAPTERS if "科目一" in subject or subject == "s1" else S2_CHAPTERS
    if not chapters:
        warnings.append("meta.subject 缺失，无法校验章节名")
    seen_front = {}
    types, chs = Counter(), Counter()
    for i, c in enumerate(cards):
        tag = f"#{i + 1}"
        if not isinstance(c, dict):
            errors.append(f"{tag} 不是对象")
            continue
        for k in REQUIRED:
            if not str(c.get(k, "") or "").strip():
                errors.append(f"{tag} 缺字段 {k}")
        ch = str(c.get("chapter", "")).strip()
        if chapters and ch not in chapters:
            errors.append(f"{tag} chapter 不在规范清单: {ch!r}")
        tp = str(c.get("type", "")).strip()
        if tp not in VALID_TYPES:
            errors.append(f"{tag} type 非法: {tp!r}")
        else:
            types[tp] += 1
        chs[ch] += 1
        front = str(c.get("front", "")).strip()
        back = str(c.get("back", "")).strip()
        if not front.endswith("？"):
            errors.append(f"{tag} front 未以「？」结尾: {front[:30]}")
        if len(front) < 8 or len(front) > 90:
            warnings.append(f"{tag} front 长度异常({len(front)}): {front[:30]}")
        if len(back) < 2:
            errors.append(f"{tag} back 过短")
        if len(back) > 320:
            warnings.append(f"{tag} back 过长({len(back)}): {front[:24]}")
        for bad in BANNED_FRONT:
            if bad in front:
                # 「关于」只在特定句式下警告，避免误报"基金管理人的..."等
                if bad == "关于" and re.search(r"关于.{2,12}的(说法|表述|描述|内容|规定)", front):
                    errors.append(f"{tag} front 疑似多选题式表述: {front[:40]}")
                elif bad != "关于":
                    errors.append(f"{tag} front 含禁用表述「{bad}」: {front[:40]}")
                break
        nf = norm(front)
        if nf in seen_front:
            errors.append(f"{tag} 与其他卡题干重复: {front[:40]}")
        else:
            seen_front[nf] = i

    # similar pairs (same-ish question)
    normed = [(i, norm(str(c.get("front", "")))) for i, c in enumerate(cards)]
    reported = set()
    for i in range(len(normed)):
        for j in range(i + 1, len(normed)):
            a, b = normed[i][1], normed[j][1]
            if abs(len(a) - len(b)) > 8 or min(len(a), len(b)) < 6:
                continue
            r = difflib.SequenceMatcher(None, a, b).ratio()
            if r >= 0.86:
                key = (i, j)
                if key in reported:
                    continue
                reported.add(key)
                warnings.append(
                    f"疑似重复题: #{i + 1}「{cards[i]['front'][:30]}」 ≈ #{j + 1}「{cards[j]['front'][:30]}」 相似度 {r:.2f}"
                )
            if len(reported) >= 25:
                break
        if len(reported) >= 25:
            break

    stats = {"count": len(cards), "types": dict(types), "chapters": dict(chs), "subject": subject}
    return errors, warnings, stats


def main():
    paths = [Path(p) for p in sys.argv[1:]]
    if not paths:
        print("usage: python tools/validate_cards.py <card.json> [...]")
        sys.exit(2)
    bad = 0
    all_stats = {}
    for p in paths:
        errors, warnings, stats = validate(p)
        print(f"\n=== {p} ===")
        print(f"卡片数: {stats.get('count')}  类型: {stats.get('types')}  科目: {stats.get('subject')}")
        print("章节分布:")
        for ch, n in sorted(stats.get("chapters", {}).items()):
            print(f"  {ch:<36} {n:>3}")
        for w in warnings[:20]:
            print(f"  [warn] {w}")
        if len(warnings) > 20:
            print(f"  ... 另有 {len(warnings) - 20} 条 warning")
        for e in errors:
            print(f"  [ERROR] {e}")
        if errors:
            bad += 1
        all_stats[str(p)] = stats
    print("\nRESULT:", "FAIL" if bad else "OK")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
