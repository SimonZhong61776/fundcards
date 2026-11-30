# -*- coding: utf-8 -*-
"""Generate a multiple-choice question bank (single + multi) from the 573 flashcards.

Distractor quality rules:
- Single: distractors come from same subject, preferring same chapter, same answer
  category (time / people / money / ratio / org / statement), similar length, and
  cards whose stem shares keywords with the current stem (so options sound related
  to the question instead of obviously off-topic).
- Multi: wrong options are phrases of the same category as the correct components,
  picked from topically similar cards.
Deterministic (seeded); runtime shuffles question + option order.
"""
import json
import random
import re
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
CARDS = ROOT / "data" / "merged" / "cards.json"
OUT = ROOT / "data" / "merged" / "quiz.json"
REPORT = ROOT / "data" / "merged" / "quiz_report.txt"

# 刷题去重：这些卡片与另一张卡片考的是同一知识点，刷题题库只保留其中一张
# （学习页卡片全部保留，不影响学习和复习）
QUIZ_EXCLUDE_CARDS = set()  # 重复卡片已从 cards.json 删除，无需再临时排除

rng = random.Random(20261110)

ENUM_RE = re.compile(
    r"包括|有哪些|哪些|分为|分别是|哪几|哪几种|哪几类|哪些方面|哪些环节|哪些类型|哪些原则|"
    r"哪些内容|哪些要求|哪些情形|哪些条件|哪些措施|哪些作用|哪些职责|哪些阶段|哪些因素|"
    r"哪些步骤|哪些方式|哪些指标|哪些特征|哪些特点|哪些规定|哪些行为|哪些主体|哪些功能|"
    r"哪些类别|哪几项|哪两类|是哪几|由哪些|包含哪些|属于哪些"
)

STOP = set("的了和与及或在是为对将把被从到按以其之这那有何哪些什么一个可以应当以及或者并且不是"
           "基金公司管理投资证券投资者本题目中关于以下哪项说法正确错误")

TIME_RE = re.compile(r"(年|月|日|工作日|交易日|小时|天|季度|周|期)")
PEOPLE_RE = re.compile(r"(人|名|位)")
MONEY_RE = re.compile(r"(元|万元|亿元|万份|份额|份)")
RATIO_RE = re.compile(r"(%|比例|占比|分之|倍|成)")
ORG_RE = re.compile(r"(中国证监会|证监会|基金业协会|协会|交易所|登记结算|银行|公司|机构|部门|委员会|法院|政府)")


def norm(s: str) -> str:
    s = str(s or "")
    s = re.sub(r"（[^）]*）|\([^)]*\)", "", s)
    for p in "。；;，,、：:！？!? \t\n\u3000《》【】“”\"'…":
        s = s.replace(p, "")
    s = s.strip()
    for pre in ("不得低于", "不得高于", "不得超过", "不低于", "不高于", "不超过", "应当", "可以", "必须"):
        if s.startswith(pre):
            s = s[len(pre):]
    return s.lower()


def answer_category(text: str) -> str:
    t = str(text or "")
    if not t:
        return "statement"
    if RATIO_RE.search(t):
        return "ratio"
    if re.search(r"\d\s*(年|个月|月|日|工作日|交易日|小时|天|季度|周)", t) or (len(t) <= 24 and TIME_RE.search(t)):
        return "time"
    # 含有"人"但其实是金额的（万人、人员）先排除
    if PEOPLE_RE.search(t) and not re.search(r"(万元|亿元|元)", t):
        return "people"
    if MONEY_RE.search(t):
        return "money"
    if ORG_RE.search(t) and len(t) <= 30:
        return "org"
    return "statement"


def stem_category(stem: str, fallback: str) -> str:
    s = str(stem or "")
    if re.search(r"(多久|多长时间|期限|时限|几日内|几个工作日|何时|时间)", s):
        return "time"
    if re.search(r"(多少人|人数|几名|几人|人数上限|人数下限)", s):
        return "people"
    if re.search(r"(多少金额|金额|万元|亿元|不低于多少|上限是多少|下限是多少|多少份)", s):
        return "money"
    if re.search(r"(比例|占比|多少%|百分之|费率|几成|倍数)", s):
        return "ratio"
    if re.search(r"(哪个机构|哪家机构|主体|部门|由谁|由哪个)", s):
        return "org"
    return fallback


OPEN = "（(【["
CLOSE = "）)】]"


def bracket_balanced(p: str) -> bool:
    depth = 0
    for ch in str(p or ""):
        if ch in OPEN:
            depth += 1
        elif ch in CLOSE:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def split_top(s: str, seps: str):
    parts, cur, depth = [], "", 0
    for ch in str(s or ""):
        if ch in OPEN:
            depth += 1
        elif ch in CLOSE:
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts


def clean_comp(p: str):
    p = str(p or "").strip()
    p = re.sub(r"^[0-9]+[.、)）]\s*", "", p)
    p = p.strip(" ；;、，,。：:")
    if not bracket_balanced(p):
        return ""
    p = p.strip(" ；;、，,。：:")
    if len(p) < 2 or len(p) > 70:
        return ""
    return p


def expand_yiji(parts):
    """把“A以及B”这种最后一个分点再拆开（仅用于分点列表场景）"""
    out = []
    for p in parts:
        if "以及" in p and len(p) >= 6:
            sub = [clean_comp(x) for x in split_top(p, "以及")]
            sub = [x for x in sub if x]
            if len(sub) == 2 and all(3 <= len(x) <= 45 for x in sub):
                out.extend(sub)
                continue
        out.append(p)
    return out


def split_answer(back: str):
    back = str(back or "").strip()
    if len(re.findall(r"[①-⑩]", back)) >= 2:
        parts = [clean_comp(p) for p in re.split(r"[①-⑩]", back)]
        parts = expand_yiji([p for p in parts if p])
        return parts, "circled"
    if "；" in back or ";" in back:
        parts = [clean_comp(p) for p in split_top(back, "；;")]
        parts = [p for p in parts if p]
        if len(parts) >= 2:
            return expand_yiji(parts), "semicolon"
    if back.count("、") >= 2:
        parts = [clean_comp(p) for p in split_top(back, "、")]
        parts = [p for p in parts if p]
        if len(parts) >= 2 and all(len(p) <= 45 for p in parts):
            return expand_yiji(parts), "dunhao"
    parts = [clean_comp(p) for p in split_top(back, "以及")]
    parts = [p for p in parts if p]
    if len(parts) >= 2 and all(3 <= len(p) <= 45 for p in parts):
        return parts, "yiji"
    return [back], "plain"


def ngrams(text: str, n: int = 2):
    s = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", str(text or ""))
    s = "".join(ch for ch in s if ch not in STOP)
    return set(s[i:i + n] for i in range(max(0, len(s) - n + 1)))


def sim_score(a, b) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if not inter:
        return 0.0
    return inter / max(1, min(len(a), len(b)))


def numeric_values(text):
    vals = set()
    for m in re.finditer(r"(\d+)\s*/\s*(\d+)", str(text or "")):
        try:
            vals.add(round(int(m.group(1)) / int(m.group(2)), 4))
        except Exception:
            pass
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*%", str(text or "")):
        try:
            vals.add(round(float(m.group(1)) / 100, 4))
        except Exception:
            pass
    return vals


def equivalent_answer(a, b):
    va, vb = numeric_values(a), numeric_values(b)
    return len(va) == 1 and len(vb) == 1 and va == vb


def containment(part, whole):
    """part 的字符二元组有多大比例出现在 whole 中（用于识别同义/包含关系的选项）"""
    a = ngrams(part, 2)
    b = ngrams(whole, 2)
    if not a:
        return 0.0
    return len(a & b) / len(a)


def overlaps_correct(correct, other):
    """候选选项是否与正确答案高度重叠（包含答案的大部分内容）"""
    return containment(correct, other) >= 0.7 or containment(other, correct) >= 0.9


def multi_split_broken(comps, back):
    """判断多选分点拆分结果是否是句子碎片（如：不仅…而且…，如 A、B、C）。"""
    if len(comps) < 2:
        return True
    bad_tail = ("而且", "并且", "以及", "如", "例如", "其中", "包括", "即", "能迅速", "能充分")
    bad_head = ("而且", "并且", "以及", "如", "例如", "其中", "充分地", "迅速地", "包括", "即")
    for p in comps:
        q = str(p).strip()
        if q.endswith(bad_tail) or q.startswith(bad_head):
            return True
    s = str(back or "")
    # “，如……”属于句内举例，不是分点列表
    if "，如" in s and "；" not in s and not re.search(r"[①-⑩]", s):
        return True
    return False


def main():
    cards = json.loads(CARDS.read_text(encoding="utf-8"))
    by_subject = defaultdict(list)
    for c in cards:
        by_subject[c["subject"]].append(c)

    # precompute per-card features
    info = {}
    for c in cards:
        back = str(c["back"]).strip()
        comps, kind = split_answer(c["back"])
        info[c["id"]] = {
            "card": c,
            "back": back,
            "back_norm": norm(back),
            "cat": stem_category(c["front"], answer_category(back)),
            "ngrams": ngrams(c["front"] + " " + str(c.get("topic", ""))),
            "comps": comps,
            "kind": kind,
        }

    # 数值型干扰项：直接对正确答案里的数字做“换数字”改造，保证选项和本题高度相关
    MUT_PATTERNS = [
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(个工作日)"), [1, 2, 3, 5, 7, 10, 15, 20, 30]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(个交易日)"), [1, 2, 3, 5, 10, 15, 20, 30]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(个月)"), [1, 2, 3, 4, 6, 9, 12, 18, 24, 36, 60]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(年)"), [1, 2, 3, 5, 10, 15, 20, 30]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(日)"), [1, 2, 3, 5, 7, 10, 15, 20, 30, 60, 90, 180]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(天)"), [1, 2, 3, 5, 7, 10, 15, 20, 30, 60, 90, 180]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(小时)"), [1, 2, 6, 12, 24, 48, 72]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)\s*[%％]"), [5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 80, 90, 100, 140, 200, 0.5, 0.8, 1, 1.5, 2]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(万元)"), [100, 300, 500, 1000, 2000, 3000, 5000, 10000, 50000, 200000, 1000000]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(亿元)"), [1, 2, 5, 10, 20, 50, 100, 200, 500]),
        (re.compile(r"(?<![~～\-—])(\d+(?:\.\d+)?)(元)"), [1, 2, 5, 10, 100]),
        (re.compile(r"(?<![~～\-—])(\d+)(人)"), [2, 3, 8, 10, 15, 20, 50, 100, 200, 300, 500, 1000, 2000, 4000]),
    ]

    def mutate_numeric(text, count):
        t = str(text)
        # 分数型答案（如“1/2”）：换分子/分母，生成 1/3、2/3、3/4 等
        mfrac = re.search(r"(\d+)\s*/\s*(\d+)", t)
        if mfrac:
            try:
                base_val = int(mfrac.group(1)) / int(mfrac.group(2))
            except Exception:
                base_val = None
            fracs = ["1/3", "2/3", "1/4", "3/4", "1/5", "2/5", "3/5", "4/5", "1/8", "3/8", "5/8", "7/8"]
            out = []
            for v in fracs:
                a, b = v.split("/")
                try:
                    if base_val is not None and int(a) / int(b) == base_val:
                        continue
                except Exception:
                    continue
                cand = t[:mfrac.start()] + v + t[mfrac.end():]
                if cand not in out:
                    out.append(cand)
                if len(out) >= count:
                    return out
            if out:
                return out
        for rx, values in MUT_PATTERNS:
            m = rx.search(t)
            if not m:
                continue
            base = m.group(1)
            vals = [v for v in values if str(v) != base]
            rng.shuffle(vals)
            out = []
            for v in vals:
                cand = t[:m.start(1)] + str(v) + t[m.end(1):]
                if cand != t and cand not in out:
                    out.append(cand)
                if len(out) >= count:
                    break
            return out
        return []

    def candidates_for(card, multi):
        me = info[card["id"]]
        subject = card["subject"]
        want_cat = me["cat"] if not multi else None
        out = []
        for other in by_subject[subject]:
            if other["id"] == card["id"]:
                continue
            oi = info[other["id"]]
            chapter_match = 1 if other["chapter"] == card["chapter"] else 0
            sim = sim_score(me["ngrams"], oi["ngrams"])
            length_ratio = min(len(me["back"]), len(oi["back"])) / max(1, max(len(me["back"]), len(oi["back"])))
            score = chapter_match * 8 + sim * 40 + length_ratio * 4
            if want_cat:
                score += 10 if oi["cat"] == want_cat else -6
            if str(other.get("src", "")).split("P")[0] == str(card.get("src", "")).split("P")[0]:
                score += 1.5
            out.append((score, other, oi, sim))
        out.sort(key=lambda x: -x[0])
        return out

    def pick_single_distractors(card, count):
        me = info[card["id"]]
        correct_norm = me["back_norm"]
        chosen, seen = [], set()
        # 1) 数值型：优先对正确答案换数字，选项一定和本题同类型、同场景
        if me["cat"] in ("time", "money", "ratio", "people"):
            for cand in mutate_numeric(me["back"], count):
                n = norm(cand)
                if n and n != correct_norm and n not in seen and not equivalent_answer(me["back"], cand):
                    chosen.append(cand)
                    seen.add(n)
                if len(chosen) >= count:
                    return chosen
        # 2) 概念/主体/表述型：同章节 + 题干关键词相似 + 同类型
        similarity = [x for x in candidates_for(card, False) if x[3] >= 0.04]
        pool = similarity if len(similarity) >= count else candidates_for(card, False)
        for score, other, oi, sim in pool:
            if len(chosen) >= count:
                break
            cand = oi["back"]
            n = oi["back_norm"]
            if not n or n == correct_norm or n in seen:
                continue
            if n in correct_norm or correct_norm in n:
                continue
            if oi["cat"] != me["cat"]:
                continue
            if equivalent_answer(me["back"], cand):
                continue
            if overlaps_correct(me["back"], cand):
                continue
            chosen.append(cand)
            seen.add(n)
        return chosen[:count]

    def pick_multi_wrongs(card, count, correct_comps):
        me = info[card["id"]]
        correct_norms = [norm(x) for x in correct_comps]
        # 正确项的类型分布（多数派）
        cats = defaultdict(int)
        for x in correct_comps:
            cats[answer_category(x)] += 1
        # 短名词类（机构/时间/金额/比例）用同类型；表述类也用表述类
        major_cat = max(cats, key=cats.get) if cats else "statement"
        chosen, seen = [], set()
        # 1) 数值型多选：把某个正确项里的数字改掉，做成看似合理但不对的选项
        if major_cat in ("time", "money", "ratio", "people"):
            for comp in correct_comps:
                for cand in mutate_numeric(comp, 2):
                    cn = norm(cand)
                    if not cn or cn in seen:
                        continue
                    if any(cn == x for x in correct_norms):
                        continue
                    if any(cn in x or x in cn for x in correct_norms if len(x) >= 4):
                        continue
                    chosen.append(cand)
                    seen.add(cn)
                    if len(chosen) >= count:
                        return chosen[:count]
        # 2) 其他类型：同章节、题干相似、同类型短语，并优先长度接近正确项
        avg_len = sum(len(x) for x in correct_comps) / max(1, len(correct_comps))
        similarity = [x for x in candidates_for(card, True) if x[3] >= 0.04]
        comp_pool = []
        order = 0
        for score, other, oi, sim in (similarity if len(similarity) >= count else candidates_for(card, True)):
            for comp in oi["comps"]:
                cn = norm(comp)
                if not cn or cn in seen:
                    continue
                if any(cn == x for x in correct_norms):
                    continue
                if any(cn in x or x in cn for x in correct_norms if len(x) >= 4):
                    continue
                if any(overlaps_correct(x, comp) for x in correct_comps):
                    continue
                cat = answer_category(comp)
                if cat != major_cat:
                    continue
                if major_cat == "statement" and ("应当" in comp or "必须" in comp) and len(comp) > 30:
                    continue
                ld = abs(len(comp) - avg_len)
                if ld > max(10, avg_len * 1.5):
                    continue
                comp_pool.append((ld, order, comp, cn))
                order += 1
        comp_pool.sort(key=lambda x: (x[0], x[1]))
        for ld, _, comp, cn in comp_pool:
            if len(chosen) >= count:
                break
            if cn in seen:
                continue
            chosen.append(comp)
            seen.add(cn)
        # 长度过滤后不够时放宽，保证选项数
        if len(chosen) < count:
            for score, other, oi, sim in (similarity if len(similarity) >= count else candidates_for(card, True)):
                for comp in oi["comps"]:
                    if len(chosen) >= count:
                        break
                    cn = norm(comp)
                    if not cn or cn in seen:
                        continue
                    if any(cn == x for x in correct_norms):
                        continue
                    if any(cn in x or x in cn for x in correct_norms if len(x) >= 4):
                        continue
                    if any(overlaps_correct(x, comp) for x in correct_comps):
                        continue
                    if answer_category(comp) != major_cat:
                        continue
                    chosen.append(comp)
                    seen.add(cn)
        return chosen[:count]

    quiz, lines = [], []
    n_single = n_multi = 0
    opt_hist = defaultdict(int)
    ans_hist = defaultdict(int)
    cat_hist = defaultdict(int)
    for c in cards:
        if c["id"] in QUIZ_EXCLUDE_CARDS:
            continue
        me = info[c["id"]]
        comps, kind = me["comps"], me["kind"]
        is_multi = bool(ENUM_RE.search(str(c["front"]))) and kind != "plain" and 2 <= len(comps) <= 12
        if is_multi:
            comps = [p for p in comps if 2 <= len(p) <= 60]
            if len(comps) < 2:
                is_multi = False
        if is_multi and multi_split_broken(comps, str(c["back"])):
            is_multi = False
        if is_multi:
            # 多选：卡片上的分点全部作为正确项（做对即完整回忆清单）
            # 2-3 点 → 5 个选项；4 点 → 6 个选项；5 点 → 6 个选项；6 点以上 → 全部点 + 1 个干扰（最多 10 个选项）
            rng.shuffle(comps)
            correct = comps[:]
            if len(correct) <= 3:
                target = 5
            elif len(correct) <= 5:
                target = 6
            else:
                target = len(correct) + 1
            wrong = pick_multi_wrongs(c, max(1, target - len(correct)), correct)
            # 干扰项不够时放宽类型限制补足，保证选项数量
            if len(wrong) < target - len(correct):
                correct_norm = {norm(x) for x in correct}
                for score, other, oi, sim in candidates_for(c, True):
                    if len(wrong) >= target - len(correct):
                        break
                    for comp in oi["comps"]:
                        if len(wrong) >= target - len(correct):
                            break
                        cn = norm(comp)
                        if not cn or cn in correct_norm:
                            continue
                        if any(cn in x or x in cn for x in correct_norm if len(x) >= 4):
                            continue
                        if any(overlaps_correct(x, comp) for x in correct):
                            continue
                        if any(norm(w) == cn for w in wrong):
                            continue
                        if len(comp) < 3 or len(comp) > 60:
                            continue
                        wrong.append(comp)
            if len(wrong) < 1:
                is_multi = False
        if is_multi:
            correct_norms = {norm(x) for x in correct}
            wrong = [w for w in wrong if norm(w) and norm(w) not in correct_norms]
            options = correct + wrong
            ded, seen = [], set()
            for o in options:
                n = norm(o)
                if n and n not in seen:
                    ded.append(o)
                    seen.add(n)
            options = ded[:target]
            rng.shuffle(options)
            answers = [i for i, o in enumerate(options) if norm(o) in correct_norms]
            if len(answers) < 2 or len(options) < 4:
                is_multi = False
        if is_multi:
            quiz.append({
                "qid": "q" + c["id"], "cardId": c["id"], "subject": c["subject"],
                "chapter": c["chapter"], "type": "multi", "stem": c["front"],
                "options": options, "answers": answers, "explain": c.get("explain", ""),
                "src": c.get("src", ""), "priority": c.get("priority", 0),
            })
            n_multi += 1
            opt_hist[len(options)] += 1
            ans_hist[len(answers)] += 1
            cat_hist["multi"] += 1
            continue

        wrong = pick_single_distractors(c, 3)
        if len(wrong) < 3:
            # 放宽：不强制同类型，但优先同主题高分项
            for score, other, oi, sim in candidates_for(c, False):
                if len(wrong) >= 3:
                    break
                n = oi["back_norm"]
                if not n or n == me["back_norm"] or n in {norm(x) for x in wrong}:
                    continue
                if n in me["back_norm"] or me["back_norm"] in n:
                    continue
                if equivalent_answer(me["back"], oi["back"]):
                    continue
                if overlaps_correct(me["back"], oi["back"]):
                    continue
                wrong.append(oi["back"])
        if len(wrong) < 1:
            continue
        correct_text = me["back"]
        options = [correct_text] + wrong[:3]
        rng.shuffle(options)
        answers = [options.index(correct_text)]
        quiz.append({
            "qid": "q" + c["id"], "cardId": c["id"], "subject": c["subject"],
            "chapter": c["chapter"], "type": "single", "stem": c["front"],
            "options": options, "answers": answers, "explain": c.get("explain", ""),
            "src": c.get("src", ""), "priority": c.get("priority", 0),
        })
        n_single += 1
        opt_hist[len(options)] += 1
        ans_hist[len(answers)] += 1
        cat_hist[me["cat"]] += 1

    # 特例：个别干扰项在语义上可能被误认为正确（基金通用特点），替换成明确错误的表述
    QUIZ_OPTION_OVERRIDES = {
        "qs2-0097": {"集合理财、专业管理": "信息透明度相对较高"},
        "qs2-0057": {"购买力风险": "经营风险"},
        "qs1-0133": {"上独立董事签字同意，并由董事长签发": "应经2/3以上独立董事签字同意，并由董事长签发"},
        "qs1-0230": {"满180日不满180日：不低于0.5%": "满180日以上：不低于0.5%"},
    }
    for q in quiz:
        ov = QUIZ_OPTION_OVERRIDES.get(q["qid"])
        if not ov:
            continue
        for i, o in enumerate(q["options"]):
            if i in q["answers"] or o not in ov:
                continue
            repl = ov[o]
            if repl not in q["options"]:
                q["options"][i] = repl

    # 指定题目的选项（自动拆分不适合时使用）
    QUIZ_ITEM_OVERRIDES = {
        "qs1-0215": {
            "type": "single",
            "correct": "每半年。",
            "wrongs": ["每年。", "每季度。", "每月。"],
        },
        "qs2-0070": {
            "type": "single",
            "correct": "1年以内（含1年）。",
            "wrongs": [
                "3年以内（含3年）。",
                "18个月以内（含18个月）。",
                "397天以内（含397天）。",
            ],
        },
        "qs2-0112": {
            "type": "single",
            "correct": "不仅充分反映历史价格信息，而且能迅速、充分地反映当前所有与公司证券相关的公开信息，如盈利预测、红利发放、股票分拆、公司并购等公告信息。",
            "wrongs": [
                "仅充分反映历史价格与成交量信息，不能反映公开信息。",
                "充分反映历史价格信息、公开信息以及未公开的内幕信息。",
                "充分反映当前所有与公司证券相关的公开信息，但不反映历史价格信息。",
            ],
        },
        "qs1-0088": {
            "type": "single",
            "correct": "自离任之日起2个月内。",
            "wrongs": [
                "自离任之日起30个工作日内。",
                "自离任之日起3个月内。",
                "自离任之日起6个月内。",
            ],
        },
        "qs1-0104": {
            "type": "single",
            "correct": "自离任之日起2个月内形成离任审查报告，存档备查。",
            "wrongs": [
                "自离任之日起30个工作日内形成离任审查报告，报送中国证监会派出机构并存档。",
                "自离任之日起2个月内形成离任审查报告，报送中国证监会派出机构。",
                "自离任之日起6个月内形成离任审查报告，存档备查。",
            ],
        },
    }
    for q in quiz:
        ov = QUIZ_ITEM_OVERRIDES.get(q["qid"])
        if not ov:
            continue
        opts = [ov["correct"]] + list(ov["wrongs"])
        rng.shuffle(opts)
        q["type"] = ov.get("type", q["type"])
        q["options"] = opts
        q["answers"] = [i for i, o in enumerate(opts) if o == ov["correct"]]

    OUT.write_text(json.dumps(quiz, ensure_ascii=False, indent=0), encoding="utf-8")

    # 验收：多选卡片上的每个分点是否都进了正确项
    cov_total = cov_ok = 0
    uncovered = []
    for q in quiz:
        if q["type"] != "multi":
            continue
        cs = [p for p in info[q["cardId"]]["comps"] if 3 <= len(p) <= 60]
        if len(cs) > 5:
            continue
        cov_total += 1
        ans_norm = {norm(q["options"][i]) for i in q["answers"]}
        miss = [x for x in cs if norm(x) not in ans_norm]
        if miss:
            uncovered.append((q["qid"], miss[:2]))
        else:
            cov_ok += 1

    lines.append(f"quiz total={len(quiz)} single={n_single} multi={n_multi}")
    lines.append(f"option counts={dict(sorted(opt_hist.items()))}")
    lines.append(f"answer counts={dict(sorted(ans_hist.items()))}")
    lines.append(f"single answer categories={dict(sorted(cat_hist.items()))}")
    lines.append(f"multi full coverage={cov_ok}/{cov_total} uncovered={uncovered[:6]}")
    lines.append("")
    rng2 = random.Random(21)
    for q in rng2.sample(quiz, min(36, len(quiz))):
        lines.append(f"[{q['qid']}] {q['type']} | {q['stem']}")
        for i, o in enumerate(q["options"]):
            mark = "*" if i in q["answers"] else " "
            lines.append(f"   {mark}{chr(65 + i)}. {o}")
        lines.append(f"   explain: {q['explain'][:70]} | src: {q['src']}")
        lines.append("")
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:5]))
    print("report:", REPORT)


if __name__ == "__main__":
    main()



