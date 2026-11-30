# -*- coding: utf-8 -*-
"""Inject merged cards into web/template.html -> final single-file HTML.

Outputs:
  基金从业三色卡片.html          (final deliverable, WeChat friendly)
  dist/index.html                (same bytes, for future server deploy)
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "web" / "template.html"
CARDS = ROOT / "data" / "merged" / "cards.json"
NOTES = ROOT / "data" / "merged" / "number_notes.json"
QUIZ = ROOT / "data" / "merged" / "quiz.json"
MOCK = ROOT / "data" / "merged" / "mock.json"
FORMULA = ROOT / "data" / "merged" / "formula.json"
YATI = ROOT / "data" / "merged" / "yati.json"
FINAL = ROOT / "基金从业三色卡片.html"
DIST = ROOT / "dist"

MARK_RE = re.compile(
    r'(<script id="card-data" type="application/json">)(.*?)(</script>)', re.S
)
NOTES_RE = re.compile(
    r'(<script id="number-notes" type="application/json">)(.*?)(</script>)', re.S
)
QUIZ_RE = re.compile(
    r'(<script id="quiz-data" type="application/json">)(.*?)(</script>)', re.S
)
MOCK_RE = re.compile(
    r'(<script id="mock-data" type="application/json">)(.*?)(</script>)', re.S
)
FORMULA_RE = re.compile(
    r'(<script id="formula-data" type="application/json">)(.*?)(</script>)', re.S
)
YATI_RE = re.compile(
    r'(<script id="yati-data" type="application/json">)(.*?)(</script>)', re.S
)
EXTERNAL = re.compile(
    r'(?:src|href)\s*=\s*["\']https?://|@import\s+url\(\s*["\']?https?://|fetch\(\s*["\']https?://',
    re.I,
)


def main():
    for p in (TEMPLATE, CARDS, NOTES, QUIZ, MOCK, FORMULA, YATI):
        if not p.exists():
            sys.exit(f"缺少文件: {p}")
    html = TEMPLATE.read_text(encoding="utf-8")
    cards = json.loads(CARDS.read_text(encoding="utf-8"))
    if not isinstance(cards, list) or not cards:
        sys.exit("cards.json 不是非空数组")
    notes = json.loads(NOTES.read_text(encoding="utf-8"))
    if not isinstance(notes, dict) or not isinstance(notes.get("groups"), list):
        sys.exit("number_notes.json 结构不正确")
    quiz = json.loads(QUIZ.read_text(encoding="utf-8"))
    if not isinstance(quiz, list) or not quiz:
        sys.exit("quiz.json 不是非空数组")
    mock = json.loads(MOCK.read_text(encoding="utf-8"))
    if not isinstance(mock, list) or not mock:
        sys.exit("mock.json 不是非空数组")
    formula = json.loads(FORMULA.read_text(encoding="utf-8"))
    if not isinstance(formula, list) or not formula:
        sys.exit("formula.json 不是非空数组")
    yati = json.loads(YATI.read_text(encoding="utf-8"))
    if not isinstance(yati, dict) or not isinstance(yati.get("papers"), list) or not yati["papers"]:
        sys.exit("yati.json 结构不正确")

    matches = MARK_RE.findall(html)
    if len(matches) != 1:
        sys.exit(f"模板中 card-data 占位 script 必须恰好 1 个，实际 {len(matches)} 个")
    payload = json.dumps(cards, ensure_ascii=False, separators=(",", ":"))
    # harden: keep '</script>' in card text from terminating the data script early
    payload = payload.replace("</", "<\\/")
    html = MARK_RE.sub(
        lambda m: m.group(1) + payload + m.group(3), html, count=1
    )

    notes_payload = json.dumps(notes, ensure_ascii=False, separators=(",", ":"))
    notes_payload = notes_payload.replace("</", "<\\/")
    notes_matches = NOTES_RE.findall(html)
    if len(notes_matches) == 1:
        html = NOTES_RE.sub(
            lambda m: m.group(1) + notes_payload + m.group(3), html, count=1
        )
    elif len(notes_matches) == 0:
        html = html.replace(
            "</body>",
            '<script id="number-notes" type="application/json">'
            + notes_payload
            + "</script>\n</body>",
            1,
        )
        print("[WARN] 模板缺少 #number-notes 占位，已注入到 </body> 前")
    else:
        sys.exit(f"模板中 number-notes 占位 script 必须 ≤1 个，实际 {len(notes_matches)} 个")

    quiz_payload = json.dumps(quiz, ensure_ascii=False, separators=(",", ":"))
    quiz_payload = quiz_payload.replace("</", "<\\/")
    quiz_matches = QUIZ_RE.findall(html)
    if len(quiz_matches) == 1:
        html = QUIZ_RE.sub(
            lambda m: m.group(1) + quiz_payload + m.group(3), html, count=1
        )
    elif len(quiz_matches) == 0:
        html = html.replace(
            "</body>",
            '<script id="quiz-data" type="application/json">'
            + quiz_payload
            + "</script>\n</body>",
            1,
        )
        print("[WARN] 模板缺少 #quiz-data 占位，已注入到 </body> 前")
    else:
        sys.exit(f"模板中 quiz-data 占位 script 必须 ≤1 个，实际 {len(quiz_matches)} 个")

    mock_payload = json.dumps(mock, ensure_ascii=False, separators=(",", ":"))
    mock_payload = mock_payload.replace("</", "<\\/")
    mock_matches = MOCK_RE.findall(html)
    if len(mock_matches) == 1:
        html = MOCK_RE.sub(
            lambda m: m.group(1) + mock_payload + m.group(3), html, count=1
        )
    elif len(mock_matches) == 0:
        html = html.replace(
            "</body>",
            '<script id="mock-data" type="application/json">'
            + mock_payload
            + "</script>\n</body>",
            1,
        )
        print("[WARN] 模板缺少 #mock-data 占位，已注入到 </body> 前")
    else:
        sys.exit(f"模板中 mock-data 占位 script 必须 ≤1 个，实际 {len(mock_matches)} 个")

    formula_payload = json.dumps(formula, ensure_ascii=False, separators=(",", ":"))
    formula_payload = formula_payload.replace("</", "<\\/")
    formula_matches = FORMULA_RE.findall(html)
    if len(formula_matches) == 1:
        html = FORMULA_RE.sub(
            lambda m: m.group(1) + formula_payload + m.group(3), html, count=1
        )
    elif len(formula_matches) == 0:
        html = html.replace(
            "</body>",
            '<script id="formula-data" type="application/json">'
            + formula_payload
            + "</script>\n</body>",
            1,
        )
        print("[WARN] 模板缺少 #formula-data 占位，已注入到 </body> 前")
    else:
        sys.exit(f"模板中 formula-data 占位 script 必须 ≤1 个，实际 {len(formula_matches)} 个")

    yati_payload = json.dumps(yati, ensure_ascii=False, separators=(",", ":"))
    yati_payload = yati_payload.replace("</", "<\\/")
    yati_matches = YATI_RE.findall(html)
    if len(yati_matches) == 1:
        html = YATI_RE.sub(
            lambda m: m.group(1) + yati_payload + m.group(3), html, count=1
        )
    elif len(yati_matches) == 0:
        html = html.replace(
            "</body>",
            '<script id="yati-data" type="application/json">'
            + yati_payload
            + "</script>\n</body>",
            1,
        )
        print("[WARN] 模板缺少 #yati-data 占位，已注入到 </body> 前")
    else:
        sys.exit(f"模板中 yati-data 占位 script 必须 ≤1 个，实际 {len(yati_matches)} 个")

    ext = EXTERNAL.findall(html)
    if ext:
        print(f"[WARN] 页面含外部资源引用 {len(ext)} 处: {ext[:5]}")

    FINAL.write_text(html, encoding="utf-8")
    DIST.mkdir(exist_ok=True)
    shutil.copyfile(FINAL, DIST / "index.html")

    size_kb = FINAL.stat().st_size / 1024
    print(f"卡片数: {len(cards)}")
    print(f"公式填空: {len(formula)} 题")
    print(f"押题: {len(yati[chr(112)+chr(97)+chr(112)+chr(101)+chr(114)+chr(115)])} 套 / {sum(len(x[chr(113)+chr(117)+chr(101)+chr(115)+chr(116)+chr(105)+chr(111)+chr(110)+chr(115)]) for x in yati[chr(112)+chr(97)+chr(112)+chr(101)+chr(114)+chr(115)])} 题")
    print(f"模拟卷: {len(mock)} 题（单选 {sum(1 for q in mock if q.get(chr(116)+chr(121)+chr(112)+chr(101)) == chr(115)+chr(105)+chr(110)+chr(103)+chr(108)+chr(101))} / 多选 {sum(1 for q in mock if q.get(chr(116)+chr(121)+chr(112)+chr(101)) == chr(109)+chr(117)+chr(108)+chr(116)+chr(105))}）")
    for subj, label in (("s1", "科目一"), ("s2", "科目二")):
        print(f"  {label}: {sum(1 for c in cards if c['subject'] == subj)}")
    print(f"数字备注组: {len(notes['groups'])}（{sum(len(g['items']) for g in notes['groups'])} 条）")
    print(f"选择题: {len(quiz)}（单选 {sum(1 for q in quiz if q['type']=='single')} / 多选 {sum(1 for q in quiz if q['type']=='multi')}）")
    print(f"最终文件: {FINAL.name}  {size_kb:.0f} KB")
    print(f"部署副本: {DIST / 'index.html'}")


if __name__ == "__main__":
    main()
