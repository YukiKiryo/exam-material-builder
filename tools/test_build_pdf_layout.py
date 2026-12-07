#!/usr/bin/env python3
"""build_pdf.py の改行（文節）と解答群の枠の自己テスト．python3 tools/test_build_pdf_layout.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "exam-material-builder", "skills",
                                "exam-material-builder", "scripts"))
import build_pdf as bp  # noqa: E402

font, _ = bp.register_font()
s = bp.Styles(font, 12)
text = "四角形ABCDの四つの内角はいずれも180°より小さいものとする．以下では，内角の大きさを考えることにする．" * 3
p = bp.P(bp.esc(text), s.body, 200)
lines = p.blPara.lines
texts = ["".join(ln[1]) if isinstance(ln, tuple) else "".join(w.text for w in ln.words) for ln in lines]
plain = "".join(texts)
bounds = bp._phrase_bounds(plain)
if bounds is None:
    print("SKIP: budoux がない")
else:
    pos = 0
    for t in texts[:-1]:
        pos += len(t)
        assert pos in bounds, f"文節の途中で改行：{plain[pos - 5:pos]}|{plain[pos:pos + 5]}"
    print("OK 改行は文節の切れ目", len(lines), "行")

for n, cols in ((4, 1), (5, 2), (10, 2)):
    fl = bp.block_flowables({"type": "choices", "title": "［ア］の解答群",
                             "items": [f"{'⓪①②③④⑤⑥⑦⑧⑨'[i]}　選択肢{i}" for i in range(n)]}, s, font, ".")
    outer = fl[0]._cellvalues[1][0]  # 見出しと枠を1つにまとめた表の2段目が枠
    assert len(outer._colWidths) == cols, (n, outer._colWidths)
    assert any(c[0] == "BOX" for c in outer._linecmds), n
print("OK 解答群：4つまで1列，5つ以上で2列，枠あり")

# 全角の空白や太字の見出しがある段落でも，行頭に「．」が来ず，改行が末尾に重ならない
m = bp.P(f'<font name="{font}"><b>(1)</b>　</font>' + bp.esc("　基準との差の合計は (＋6)＋(−3)＝3．平均は 10÷5＝2 なので，70＋2＝72（点）．採点の目安：基準との差の平均を求めている（2点），答え（2点）．"), s.indent, 420)
mt = ["".join(ln[1]) if isinstance(ln, tuple) else "".join(w.text for w in ln.words) for ln in m.blPara.lines]
assert all(t and t[0] not in "．，" for t in mt), mt
assert not m.text.endswith("<br/>"), m.text[-30:]
print("OK 全角の空白を含む段落", len(mt), "行")

# 1文字の大文字は斜体（角の大きさ・面積など），2文字以上の点の名前と ∠A・△A の A は立体
import mathrender  # noqa: E402
assert mathrender.latex_to_typst(r"\sin P") == "sin P"
assert "upright" not in mathrender.latex_to_typst(r"A+C=B+D")
assert mathrender.latex_to_typst(r"\angle A") == '∠ upright("A")'
assert mathrender.latex_to_typst(r"\triangle ABC") == '△ upright("ABC")'
assert mathrender.latex_to_typst(r"AB=5").startswith('upright("AB")')
print("OK 大文字の立体と斜体")

# 英語の長文：題名・本文・表・語注を1つの枠に入れ，表は枠の内側の幅に収まる
pb = {"type": "passage", "title": "Green Street Market", "text": "The market opens every Saturday.\n\nAll stalls sell local food.",
      "blocks": [{"type": "table", "rows": [["Day", "Time"], ["Sat", "9:00-13:00"]]},
                 {"type": "note", "text": "stall：屋台"}]}
box = bp.block_flowables(pb, s, font, ".")[0]
assert any(c[0] == "BOX" for c in box._linecmds) and len(box._cellvalues) == 6, len(box._cellvalues)
inner_w = box._colWidths[0] - s.size * 1.6
assert sum(box._cellvalues[3][0]._colWidths) <= inner_w, "表が枠からはみ出す"
assert box._cellvalues[0][0].style.fontName == bp.LATIN_FONT, "英語の題名は欧文書体"
try:
    bp.block_flowables({"type": "passage", "blocks": [{"type": "question", "text": "x"}]}, s, font, ".")
    raise AssertionError("設問は枠に入れられない")
except ValueError:
    pass
print("OK 英語の本文全体を1つの枠で囲む")

# 解答・配点表：解説と同じ大きさで収まらなければ，表の文字だけを小さくして1ページに収める
secs = [{"heading": f"第{i}問", "blocks": [{"type": "answer", "number": f"({j})", "answer_no": str(j), "correct": "2",
                                         "points": 3, "text": "解説"} for j in range(1, 17)]} for i in range(1, 5)]
sd = {"title": "採点表", "score_table": True, "sections": secs}
fl, one, ts = bp.score_table_flowables(sd, s, font, with_cover=True)
assert one and bp.SCORE_MIN_SIZE <= ts < s.size and bp.height_of(fl) <= bp.FRAME_H, (one, ts)
small = {"title": "採点表", "score_table": True, "sections": secs[:1]}
assert bp.score_table_flowables(small, s, font)[1:] == (True, s.size), "収まる表は解説と同じ大きさ"
print("OK 解答・配点表は1ページ．表の文字", ts, "pt")

# 選択問題：必答＋配点の大きい選択問題を optional_count だけ足した点が満点．設問の列は number がなければ出さない
od = {"title": "選択", "score_table": True, "total_points": 10, "optional_count": 1, "sections": [
    {"heading": "第1問", "blocks": [{"type": "answer", "answer_no": "ア", "correct": "1", "points": 4, "text": "x"}]},
    {"heading": "第2問", "optional": True, "blocks": [{"type": "answer", "answer_no": "ア", "correct": "2", "points": 6, "text": "x", "mark": "＊"}]},
    {"heading": "第3問", "optional": True, "blocks": [{"type": "answer", "answer_no": "ア", "correct": "3", "points": 6, "text": "x"}]}]}
assert bp.check_score_doc(od) == 10
ofl, _, _ = bp.score_table_flowables(od, s, font)
tbl = ofl[1]
assert len(tbl._colWidths) == 5, "設問の列がない"
cells = [x for r in tbl._cellvalues for c in r for x in (c if isinstance(c, tuple) else [c])]
assert any("6＊" in getattr(x, "text", "") for x in cells), "配点の記号"
assert "第2問，第3問のうちから1問選択" in ofl[-1].text, ofl[-1].text
print("OK 選択問題と独自の注記")

# 選択肢の指標：正答と誤答を分けて本文との重なりを測り，CEFR-J で難しい語を数える
import difficulty_stats as ds  # noqa: E402
sec = {"blocks": [{"type": "passage", "text": "The library opens at nine and closes early on Sunday."},
                  {"type": "question", "number": "問1", "text": "When does the library close early?",
                   "choices": ["① On Sunday", "② On Monday afternoon", "③ Never", "④ Every evening"]}]}
ans = {"blocks": [{"type": "answer", "number": "問1", "correct": "①", "text": "x"}]}
m, _ = ds.metrics("en", ds.parse_problem_section(sec, ans))
assert m["正答と本文の重なり（%）"] == 100.0 and m["誤答と本文の重なり（%）"] < 100.0, m
assert ds.en_level("went") == 1 and ds.en_level("sustainability") is None
assert "正答と本文の重なり（%）" not in ds.metrics("en", ds.parse_problem_section(sec))[0], "解答なしでは測らない"
mm, _ = ds.metrics("math", ds.parse_problem_section({"blocks": [{"type": "choices", "items": ["⓪ $x^2$", "① 正の値", "② 1"]}]}))
assert mm["解答群1つあたりの選択肢の数"] == 3 and round(mm["式や数値だけの選択肢の割合（%）"]) == 67, mm
print("OK 選択肢の指標")

# B4（順番どおり）：白紙の面を挟まず，同じ紙のおもてとうらにかかる大問だけ片面印刷をすすめる
import subprocess, tempfile, json as _json  # noqa: E402
long = "これは長い本文のテストです．" * 60
script = os.path.join(os.path.dirname(bp.__file__), "build_pdf.py")
for paras, flip in (((1, 7, 1), [2]), ((2, 1), [])):
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "t.json")
        _json.dump({"title": "B4", "sections": [{"heading": f"大問{i + 1}", "blocks": [{"type": "text", "text": long}] * n}
                                               for i, n in enumerate(paras)]}, open(src, "w"), ensure_ascii=False)
        r = _json.loads(subprocess.run([sys.executable, script, src, os.path.join(d, "t.pdf"), "--layout", "b4-2up"],
                                       capture_output=True, text=True).stdout)
        assert r["flip_sections"] == flip and r["duplex_ok"] == (not flip) and "inserted_blank_faces" not in r, r
print("OK B4は白紙を挟まず，めくるときは片面印刷をすすめる")
# 正答と本文の重なりは値が大きいほど易しいので，easier で範囲を上にずらす
import subprocess, tempfile, json as _json  # noqa: E402
_prof = {"subject": "en", "metrics": {"正答と本文の重なり（%）": {"kind": "difficulty", "min": 50, "max": 50},
                                      "誤答と本文の重なり（%）": {"kind": "difficulty", "min": 50, "max": 50}}}
with tempfile.TemporaryDirectory() as d:
    pf, qf, af = (os.path.join(d, x) for x in ("p.json", "q.json", "a.json"))
    _json.dump(_prof, open(pf, "w"), ensure_ascii=False)
    _json.dump({"sections": [sec]}, open(qf, "w"), ensure_ascii=False)
    _json.dump({"sections": [ans]}, open(af, "w"), ensure_ascii=False)
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(bp.__file__), "difficulty_stats.py"), "compare",
                          "--profile", pf, qf, "--answers", af, "--target", "easier"], capture_output=True, text=True)
    rng = {r["metric"]: r["range"] for r in _json.loads(out.stdout)["sections"][0]["metrics"]}
    assert rng["正答と本文の重なり（%）"][0] > 45 and rng["誤答と本文の重なり（%）"][1] < 55, rng
print("OK 正答の重なりは易しくするとき上にずらす")
