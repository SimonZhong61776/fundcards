# -*- coding: utf-8 -*-
"""把模拟卷题库合并进刷题题库（quiz.json），并按知识点去重。"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
QUIZ = ROOT / "data" / "merged" / "quiz.json"
MOCK = ROOT / "data" / "merged" / "mock.json"
REPORT = ROOT / "data" / "merged" / "merge_report.txt"


def norm(s):
    s = str(s or "")
    s = re.sub(r"[\s\u3000]", "", s)
    s = re.sub(r"[。！？?；;，,、：:（）()【】《》“”\"'…\.\-—=×÷]", "", s)
    return s.lower()


def containment(a, b):
    sa = norm(a)
    sb = norm(b)
    if not sa:
        return 0.0
    # 字符二元组包含度
    ba = set(sa[i:i + 2] for i in range(len(sa) - 1))
    bb = set(sb[i:i + 2] for i in range(len(sb) - 1))
    if not ba:
        return 0.0
    return len(ba & bb) / len(ba)


S2_KWS = ("收益率", "公式", "债券", "期货", "期权", "互换", "对冲", "风险调整", "夏普", "特雷诺",
          "詹森", "CAPM", "久期", "凸性", "估值", "财务", "净资产", "净利润", "利润", "周转",
          "权益乘数", "利率", "回购", "市场", "指数", "衍生品", "货币市场", "银行间", "远期",
          "贴现", "息票", "到期", "信用利差", "标准差", "方差", "贝塔", "β", "VaR", "有效市场",
          "均值方差", "马科维茨", "跟踪误差", "跟踪偏离", "业绩归因", "相对收益", "超额收益",
          "资产", "负债", "所有者权益", "现金流", "存货", "应收账款", "市盈率", "市净率",
          "市销率", "市现率", "企业价值倍数", "GIPS", "时间加权", "持有区间", "道琼斯", "沪深300")


def subject_of(q):
    text = q.get("stem", "") + " " + str(q.get("explain", ""))
    if any(k in text for k in S2_KWS):
        return "s2"
    return "s1"


def correct_texts(q):
    if q.get("type") == "multi":
        return [q["options"][i] for i in q.get("answers", []) if 0 <= i < len(q["options"])]
    a = q.get("answers") or [0]
    i = a[0] if 0 <= a[0] < len(q["options"]) else 0
    return [q["options"][i]]


def is_duplicate(mock_q, quiz_items):
    mc = [norm(x) for x in correct_texts(mock_q)]
    ms = norm(mock_q.get("stem", ""))
    for q in quiz_items:
        qc = [norm(x) for x in correct_texts(q)]
        qs = norm(q.get("stem", ""))
        # 正确答案高度重合
        for a in mc:
            for b in qc:
                if a == b:
                    return True
                if len(a) >= 8 and len(b) >= 8 and (containment(a, b) >= 0.85 or containment(b, a) >= 0.85):
                    return True
                if len(a) >= 4 and len(b) >= 4 and (a in b or b in a) and min(len(a), len(b)) >= 0.7 * max(len(a), len(b)):
                    return True
        # 题干高度重合（通用题干不参与判定，避免误杀）
        if ms and qs and ms not in ("下列说法正确的是", "下列公式正确的是") and (containment(ms, qs) >= 0.9 or containment(qs, ms) >= 0.9):
            return True
    return False


# 需要强制收录的新题（短答案可能被去重规则误杀）
FORCE_ADD_QIDS = {"mock-1051", "mock-1052"}

def main():
    quiz = json.loads(QUIZ.read_text(encoding="utf-8"))
    mock = json.loads(MOCK.read_text(encoding="utf-8"))
    # 已收录的 mock qid 清单（以 822 版为准），保持题库稳定，仅刷新内容
    include_qids = set()
    include_items = []
    backup_path = ROOT / "_backup" / "quiz_20261124_822.json"
    try:
        old_all = json.loads(backup_path.read_text(encoding="utf-8"))
        include_items = [q for q in old_all if str(q["qid"]).startswith("mock-")]
        include_qids = {q["qid"] for q in include_items}
    except Exception:
        include_items = [q for q in quiz if str(q["qid"]).startswith("mock-")]
        include_qids = {q["qid"] for q in include_items}
    # 先剥离旧的合并自模拟卷的条目（qid 以 mock- 开头），以便用最新 mock 刷新
    card_quiz = [q for q in quiz if not str(q["qid"]).startswith("mock-")]
    quiz = list(card_quiz)
    existing_qids = {q["qid"] for q in quiz}
    added = 0
    skipped = 0
    skip_samples = []
    for mq in mock:
        if mq["qid"] in existing_qids:
            skipped += 1
            continue
        # 已收录/强制收录的 mock 直接刷新内容；新出现的 mock 与卡片题库/已收录 mock 去重后加入
        if mq["qid"] not in include_qids and mq["qid"] not in FORCE_ADD_QIDS and (is_duplicate(mq, card_quiz) or is_duplicate(mq, include_items)):
            skipped += 1
            if len(skip_samples) < 60:
                skip_samples.append((mq["qid"], mq.get("noteNo"), mq.get("stem", "")[:50]))
            continue
        quiz.append({
            "qid": mq["qid"],
            "cardId": None,
            "subject": subject_of(mq),
            "chapter": "错题知识点汇总",
            "type": mq["type"],
            "stem": mq["stem"],
            "options": mq["options"],
            "answers": mq["answers"],
            "explain": mq.get("explain", ""),
            "src": mq.get("src", ""),
        })
        added += 1
    QUIZ.write_text(json.dumps(quiz, ensure_ascii=False, indent=0), encoding="utf-8")
    lines = [
        "cards quiz=%d  mock=%d  added=%d  dup_skipped=%d  total=%d" % (
            len(quiz) - added, len(mock), added, skipped, len(quiz)),
        "single=%d multi=%d" % (
            sum(1 for q in quiz if q["type"] == "single"), sum(1 for q in quiz if q["type"] == "multi")),
        "",
    ]
    for qid, note, stem in skip_samples:
        lines.append("SKIP %s #%s | %s" % (qid, note, stem))
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:2]))
    print("report:", REPORT)


if __name__ == "__main__":
    main()
