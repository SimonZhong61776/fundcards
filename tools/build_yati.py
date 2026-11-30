# -*- coding: utf-8 -*-
"""解析桌面《押题》6 套 docx，生成 data/merged/yati.json。"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
FOLDER = pathlib.Path(r"C:\Users\zhong\Desktop\押题")
OUT = ROOT / "data" / "merged" / "yati.json"

FILES = [
    ("科目一第一套试卷.docx", "s1", "押题卷（一）"),
    ("科目一第二套试卷.docx", "s1", "押题卷（二）"),
    ("科目一第三套试卷..docx", "s1", "押题卷（三）"),
    ("科目二第一套试卷.docx", "s2", "押题卷（一）"),
    ("科目二第二套试卷.docx", "s2", "押题卷（二）"),
    ("科目二第三套试卷..docx", "s2", "押题卷（三）"),
]

Q_RE = re.compile(r"^\s*(\d+)\s*[\.．、]\s*(.*)$")
Q_RE_ALT = re.compile(r"^(\d{1,3})(?=[\u4e00-\u9fa5][^\n]*(?:[(（]\s*[)）]|？|\?))\s*(.*)$")

OPT_RE = re.compile(r"^\s*([A-H])\s*[\.．、：:]?\s*(\S.*)$")
ANS_RE = re.compile(r"^(?:正确答案|【答案】|答案)\s*[：:]?\s*([A-H]+)\s*[。.]?$")
EXP_RE = re.compile(r"^(?:文本解析|【解析】|【【解析】】|解析)\s*[：:]?\s*(.*)$")
STRAG_OPT_RE = re.compile(r"^\s*[^\sA-H]\s+([A-H])\s*[\.．、：:]?\s*(\S.*)$")


def norm_stem(s):
    s = s.strip()
    s = re.sub(r"^[\(（]?(单选题|多选题)[^）)]*[\)）]?\s*", "", s)
    s = re.sub(r"【乐橙网】", "", s)
    return s.strip()


def parse_file(path, subject, title):
    import docx
    doc = docx.Document(str(path))
    paras = [p.text.strip() for p in doc.paragraphs]
    questions = []
    cur = None
    exp_on = False
    exp_lines = []
    for t in paras:
        if not t:
            continue
        mq = Q_RE.match(t)
        if not mq:
            mq = Q_RE_ALT.match(t)
        if mq:
            if cur:
                cur["explain"] = "\n".join(exp_lines).strip()
                questions.append(cur)
            cur = {"no": int(mq.group(1)), "stem": norm_stem(mq.group(2)), "options": [], "answer_letters": "", "explain": ""}
            exp_on = False
            exp_lines = []
            continue
        if cur is None:
            continue
        ma = ANS_RE.match(t)
        if ma:
            if not cur["answer_letters"]:
                cur["answer_letters"] = ma.group(1)
            exp_on = True
            continue
        me = EXP_RE.match(t)
        if me:
            exp_on = True
            if me.group(1):
                exp_lines.append(me.group(1))
            continue
        if exp_on:
            exp_lines.append(t)
            continue
        ml = re.match(r"^漏\s+(.+)$", t)
        if ml and not re.match(r"^[A-H](\s|[.．、：:]|$)", ml.group(1).strip()) and not cur["options"]:
            cur["options"].append(ml.group(1).strip())
            continue
        mo = OPT_RE.match(t)
        if not mo:
            # 兼容选项字母前混入杂字（如 "漏 A 协会..."）
            ms = STRAG_OPT_RE.match(t)
            if ms:
                tail = re.sub(r"(回答正确.*|你的答案[:：]\s*[A-H].*)$", "", ms.group(2)).strip()
                if tail:
                    cur["options"].append(tail)
                continue
        if mo:
            tail = mo.group(2).strip()
            tail = re.sub(r"(回答正确|回答错误|你的答案|正确答案|标准答案|未作答).*$", "", tail).strip()
            parts = re.split(r"\s+(?=[A-H]\s)", tail)
            for part in parts:
                if part:
                    cur["options"].append(part.strip())
        elif re.fullmatch(r"[A-H]", t) and not exp_on:
            # 选项字母单独成行
            cur["_pending_opt"] = t
        elif cur.get("_pending_opt"):
            tail = re.sub(r"(回答正确|回答错误|你的答案|正确答案|标准答案|未作答).*$", "", t).strip()
            cur["options"].append(tail)
            cur.pop("_pending_opt", None)
        elif cur["options"]:
            # 选项换行续行；若续行里混入下个选项字母则拆开
            parts = re.split(r"\s+(?=[A-H]\s)", t)
            if len(parts) > 1:
                cur["options"][-1] += parts[0]
                for part in parts[1:]:
                    cur["options"].append(re.sub(r"^[A-H]\s+", "", part).strip())
            else:
                tail = re.sub(r"(回答正确|回答错误|你的答案|正确答案|标准答案|未作答).*$", "", t).strip()
                if tail:
                    cur["options"][-1] += tail
        elif not cur["options"]:
            # 题干续行（数字题、Ⅰ/Ⅱ 型子项等）
            cur["stem"] = (cur["stem"] + " " + t).strip()
    if cur:
        cur["explain"] = "\n".join(exp_lines).strip()
        questions.append(cur)

    out = []
    for q in questions:
        letters = [c for c in q["answer_letters"] if "A" <= c <= "H"]
        answers = [ord(c) - 65 for c in letters if ord(c) - 65 < len(q["options"])]
        # 缺答案行时，从解析里推导（如“C选项正确/故本题选C”）
        if not answers:
            exp = q["explain"]
            m = re.search(r"([A-H])\s*选项正确", exp) or re.search(r"故本题选\s*([A-H])", exp) or re.search(r"选\s*([A-H])\s*选项", exp)
            if m:
                c = m.group(1)
                idx = ord(c) - 65
                if 0 <= idx < len(q["options"]):
                    answers = [idx]
        out.append({
            "no": q["no"],
            "stem": q["stem"],
            "options": q["options"],
            "answers": answers,
            "explain": q["explain"],
        })
    return out


# 原卷本身有缺陷、无法出成有效单选题的题目（选项重复/缺失）
SKIP_QIDS = {
    "s1-2-002": "选项 C 与 D 完全相同（原卷错误）",
    "s2-5-077": "选项 A 与 C 完全相同（原卷错误）",
}

def main():
    papers = []
    for fname, subject, title in FILES:
        path = FOLDER / fname
        qs = parse_file(path, subject, title)
        # qid 用卷序；跳过原卷坏题
        kept = []
        seq = 0
        for q in qs:
            seq += 1
            qid = "%s-%d-%03d" % (subject, len(papers) + 1, seq)
            if qid in SKIP_QIDS:
                print("  跳过", qid, SKIP_QIDS[qid])
                continue
            q["qid"] = qid
            kept.append(q)
        qs = kept
        papers.append({
            "id": "%s-%d" % (subject, len(papers) + 1),
            "title": title,
            "subject": subject,
            "questions": qs,
        })
        print(title, "questions:", len(qs), "no-answer:", sum(1 for q in qs if not q["answers"]), "opt<2:", sum(1 for q in qs if len(q["options"]) < 2))
    OUT.write_text(json.dumps({"papers": papers}, ensure_ascii=False, indent=0), encoding="utf-8")
    print("total papers:", len(papers), "total questions:", sum(len(p["questions"]) for p in papers))


if __name__ == "__main__":
    main()
