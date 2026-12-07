#!/usr/bin/env python3
"""教材JSONからPDFを組版する（A4に1ページずつ，またはB4横に2面ずつ）．

使い方:
    python build_pdf.py 教材.json 出力.pdf [--layout a4|b4-2up|b4-booklet] [--font フォント.ttf]
                        [--min-size 12] [--max-size 16]

判型（--layout．JSONの "layout" でも指定できる．コマンドの指定が優先）:
  * a4（既定）  ：A4縦に1ページずつ．
  * b4-2up    ：B4横（JIS，364×257mm）の用紙にB5縦（182×257mm）のページを左右2面ずつ，
                 順番どおりに並べる（1枚目に1・2ページ，2枚目に3・4ページ…）．ページ数が奇数のときは
                 最後の右面を白紙にする．1面に収まらない大問は，2面なら同じ側の左右（見開き）に置き，
                 3面以上なら紙のおもての左から始めて各紙のうらを白紙にする（両面印刷しても
                 めくらずに解ける．結果的に片面印刷と同じになる）．挟んだ白紙の面には「白紙」と書く．
  * b4-booklet ：b4-2upと同じ用紙・面で，中とじ冊子の順（面付け）に並べる．両面印刷（短辺とじ）して
                 重ね，二つ折りにすると1ページ目から順に読める冊子になる．ページ数が4の倍数でないときは
                 最後に白紙を足す．

大問の並べ方（JSONの "page_break"．A4のみ）:
  * "section"（既定）：大問ごとに改ページし，1つの大問を1ページに収める（文字の大きさは自動）．
  * "none"         ：大問を続けて詰めて並べる（演習プリント向け）．大問が途中でページをまたぐ
                     ときは，その大問の前で改ページする．改ページしても1ページに収まらない大問だけは
                     ページをまたぐが，その場合も設問（問題文・選択肢・解答欄）の途中では切らない．
                     文字の大きさは --size，JSONの "font_size"，どちらもなければ 12pt．

ページの基本ルール（両面印刷でページをめくりながら解かせない）:
  * 1つの大問は1ページ（B4では1面）の中に収め，両面印刷しても問題の途中でページをめくらずに解けるようにする．
  * 収めるために文字を読みにくい大きさまで小さくしない（最小は --min-size，既定12pt）．
  * それでも収まらない大問は，a4ではページをまたがせ，結果の "duplex_ok" を false にして片面印刷をすすめる．
    b4-2upでは白紙の面を挟んで，両面印刷のままめくらずに解けるようにする．

レイアウトの約束:
  * 大問（sections の1要素）ごとに改ページし，1つの大問を1ページ（B4冊子では1面）に収める．
  * 文字の大きさは全ページ共通．すべての大問が1ページに収まる最大の大きさを自動で選ぶ．
  * a4では，最小の大きさでも1ページに収まらない大問は複数ページにまたがらせて警告を出す．
  * b4-booklet（中とじ）では並びが崩れるため，収まらない大問があるとPDFを作らずにエラーで止まる．

JSONの書式は references/json-format.md を参照．
必要なライブラリ: reportlab（ChatGPT・Claude・Geminiのコード実行環境には標準で入っている）．
数式（$…$）を組むには typst（pip install typst）．なければ数式を簡易表示にして組む（mathrender.py）．
"""
import argparse
import glob
import json
import os
import re
import sys

from reportlab.lib import colors, textsplit
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, FrameBreak, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)
from reportlab.platypus import paragraph as rl_paragraph

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures  # noqa: E402  図（figure ブロック）を描く
import mathrender  # noqa: E402  数式（$…$）・解答の枠（［ア］）をTypstで組む

# ---- 禁則処理：行頭に来てはいけない文字を追加（全角の，．？！なども含める） ----
_EXTRA_CANNOT_START = "，．、。？！：；）〉》」』】〕］｝〟’”ー～…‥・"
textsplit.ALL_CANNOT_START = textsplit.ALL_CANNOT_START + "".join(
    c for c in _EXTRA_CANNOT_START if c not in textsplit.ALL_CANNOT_START)


class _CannotStart(str):
    """行頭禁則の文字の集合．数式などの画像（文字が空）は禁則にしない（右の余白へはみ出さないように）．"""
    def __contains__(self, x):
        return bool(x) and str.__contains__(self, x)


rl_paragraph.ALL_CANNOT_START = _CannotStart(textsplit.ALL_CANNOT_START)
# 画像（数式など）で行が折り返されるとき，ReportLabが空の文字に ord() を使って止まるのを防ぐ
rl_paragraph.ord = lambda c: 0x3000 if not c else ord(c)

# 判型ごとの「1ページ（1面）」の大きさと余白．configure_layout() で切り替える
LAYOUTS = {
    "a4": dict(page=(210 * mm, 297 * mm), margin_x=18 * mm, margin_top=16 * mm,
               margin_bottom=16 * mm, footer=6 * mm),
    # B4横に並べるB5縦の1面（JIS B5：182×257mm）
    "b4-2up": dict(page=(182 * mm, 257 * mm), margin_x=14 * mm, margin_top=13 * mm,
                   margin_bottom=13 * mm, footer=5 * mm),
    "b4-booklet": dict(page=(182 * mm, 257 * mm), margin_x=14 * mm, margin_top=13 * mm,
                       margin_bottom=13 * mm, footer=5 * mm),
}
SHEET_B4_LANDSCAPE = (364 * mm, 257 * mm)  # JIS B4 横


def configure_layout(name):
    """1ページ（1面）の大きさと余白を設定する．"""
    global LAYOUT, PAGE_W, PAGE_H, MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM, FOOTER_SPACE
    global FRAME_W, FRAME_H, FRAME_INNER_W
    if name not in LAYOUTS:
        sys.exit(f"[error] 未対応の判型：{name}（a4，b4-2up，b4-booklet のどれか）")
    L = LAYOUTS[name]
    LAYOUT = name
    PAGE_W, PAGE_H = L["page"]
    MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM, FOOTER_SPACE = (
        L["margin_x"], L["margin_top"], L["margin_bottom"], L["footer"])
    FRAME_W = PAGE_W - 2 * MARGIN_X
    # フレームは上下左右に6ptの内余白を持つ
    FRAME_H = PAGE_H - MARGIN_TOP - MARGIN_BOTTOM - FOOTER_SPACE - 12
    FRAME_INNER_W = FRAME_W - 12


configure_layout("a4")

FONT_CANDIDATES = [
    # TrueType形式（.ttf）の日本語フォント．CFF形式の .otf はReportLabで使えない
    "/usr/share/fonts/opentype/ipaexfont-gothic/ipaexg.ttf",
    "/usr/share/fonts/truetype/ipaexfont-gothic/ipaexg.ttf",
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/truetype/takao-gothic/TakaoGothic.ttf",
    "C:/Windows/Fonts/YuGothM.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
]


def register_font(path=None):
    """日本語フォントを登録してフォント名を返す．見つからなければ内蔵のCIDフォントを使う．"""
    candidates = [path] if path else []
    candidates += FONT_CANDIDATES
    candidates += sorted(glob.glob("/usr/share/fonts/**/ipaex*.ttf", recursive=True))
    for p in candidates:
        if p and os.path.exists(p):
            try:
                if p.lower().endswith(".ttc"):
                    pdfmetrics.registerFont(TTFont("JP", p, subfontIndex=0))
                else:
                    pdfmetrics.registerFont(TTFont("JP", p))
                return "JP", p
            except Exception as e:  # CFF形式などは読めない
                print(f"[info] フォントを読み込めなかったので次を試す: {p} ({e})", file=sys.stderr)
    # フォントファイル不要の内蔵CIDフォント（埋め込みなし．多くのPDFビューアで表示可能）
    pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))
    print("[warn] 日本語TrueTypeフォントが見つからないため内蔵CIDフォントを使用する（フォント非埋め込み）．",
          file=sys.stderr)
    return "HeiseiKakuGo-W5", "builtin-cid"


LATIN_FONT = "Times-Roman"  # ReportLab内蔵．英文用のプロポーショナル書体（フォントファイル不要）


CJK_RE = re.compile(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]+")
JP_FONT = None  # 日本語フォントの名前（main で入れる）．欧文の段落に混じった日本語に使う


def is_mostly_latin(text):
    """英文かどうか．英文は欧文書体と単語単位の改行で組む．
    英文の本文に記号の「ア」などが少し入るだけ（英字の2%以下）なら英文として扱う（日本語の部分だけ日本語フォントにする）．"""
    letters = re.findall(r"[A-Za-z]", text)
    cjk = "".join(CJK_RE.findall(text))
    return len(letters) > 0 and len(cjk) <= len(letters) * 0.02


def _jp_runs(markup):
    """欧文の段落の中の日本語の部分を日本語フォントにする（タグの中は変えない）．"""
    if not JP_FONT:
        return markup
    parts = re.split(r"(<[^>]*>)", markup)
    return "".join(x if x.startswith("<") else CJK_RE.sub(lambda m: f'<font name="{JP_FONT}">{m.group(0)}</font>', x)
                   for x in parts)


MATH = None          # mathrender.Renderer（main で作る）．None なら数式を簡易表示にする
MATH_SIZE = 12.0     # 数式の画像を合わせる文字の大きさ（Styles を作るたびに本文の大きさにする）
BLANK_BOX = True     # ［ア］を枠付きにする（JSONの "blank_box": false で止める）
FONT_CHARS = None    # 本文フォントにある文字の集合（ない文字はTypstで組む）
MATH_ERRORS = []
_MATH_RE = re.compile(r"(?<!\\)\$(.+?)(?<!\\)\$", re.S)


def _img_tag(res, scale=1.0):
    path, w, h, d = res
    k = MATH_SIZE * scale / mathrender.REF_PT
    return (f'<img src="{path}" width="{w * k:.2f}" height="{h * k:.2f}" '
            f'valign="{-d * k:.2f}"/>')


def _special(text):
    """数式・解答の枠・フォントにない文字を画像のタグに置き換えるための（目印入りの文字列，タグの一覧）．"""
    tags = []

    def keep(tag):
        tags.append(tag)
        return f"\x00{len(tags) - 1}\x00"

    def math(m):
        src = m.group(1)
        if MATH and MATH.available:
            try:
                return keep(_img_tag(MATH.math(src)))
            except mathrender.MathError as e:
                MATH_ERRORS.append(str(e))
        return mathrender.latex_to_plain(src)

    t = _MATH_RE.sub(math, str(text)).replace("\\$", "$")
    if MATH and MATH.available:
        if BLANK_BOX:
            t = mathrender.BLANK_RE.sub(lambda m: keep(_img_tag(MATH.blank(m.group(1)))), t)
        if FONT_CHARS is not None:
            # ⓪ がないフォントでは，①② なども同じ見た目にそろえるため丸数字をすべてTypstで組む
            circled = "⓪①②③④⑤⑥⑦⑧⑨⑩" if ord("⓪") not in FONT_CHARS else ""
            t = "".join(keep(_img_tag(MATH.char(c))) if (c in circled or (ord(c) > 127 and ord(c) not in FONT_CHARS
                                                                          and c not in "\x00\n")) else c for c in t)
    return t, tags


def esc(text):
    """ReportLabのマークアップ用にエスケープし，改行を<br/>に変える．**太字** と __下線__ に対応する．
    $…$ の数式，［ア］の解答の枠，フォントにない文字は，Typstで組んだ画像にする．"""
    t, tags = _special(text)
    t = (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"__(.+?)__", r"<u>\1</u>", t)
    t = t.replace("\n", "<br/>")
    return re.sub("\x00(\\d+)\x00", lambda m: tags[int(m.group(1))], t)


def _plain_to_markup_pos(markup, plain_idx, plain=None):
    """ReportLabのマークアップ文字列で，plain_idx番目の表示文字が始まる位置を返す．
    plain（組んだ行の文字をつないだもの）を渡すと，ReportLabが落とした空白（段落の頭の「　」など）を飛ばして合わせる．"""
    i, n = 0, 0
    while i < len(markup):
        if markup[i] == "<":
            i = markup.index(">", i) + 1
            continue
        end = markup.index(";", i) + 1 if markup[i] == "&" else i + 1
        if plain is not None and markup[i].isspace() and (n >= len(plain) or not plain[n].isspace()):
            i = end
            continue
        if n == plain_idx:
            return i
        i = end
        n += 1
    return len(markup)


def _same(a, b):
    """マークアップの1文字と組んだ行の1文字が同じか（ReportLabは「　」を半角の空白にすることがある）．"""
    return a == b or (a.isspace() and b.isspace()) or a == "&"


def P(markup, style, width):
    """禁則処理を補強し，背の高い数式（分数など）が前後の行と重ならないようにしたParagraphを作る．"""
    if style.fontName == LATIN_FONT:
        markup = _jp_runs(markup)
    if "<img" not in markup:
        return _P(markup, style, width)
    fs = style.fontSize
    st = ParagraphStyle(style.name + "_m", parent=style, autoLeading="off")
    p = _P(markup, st, width)
    lines = getattr(getattr(p, "blPara", None), "lines", None)
    if not lines:
        return p
    # 行ごとに，ベースラインから上の高さと下の深さ（文字だけの行は文字の大きさ）を求める
    ups, downs = [], []
    for ln in lines:
        up, down = fs * 0.9, fs * 0.25
        for w in getattr(ln, "words", []):
            cb = getattr(w, "cbDefn", None)
            if cb is not None and getattr(cb, "kind", "") == "img":
                v = float(getattr(cb, "valign", 0) or 0) if not isinstance(getattr(cb, "valign", 0), str) else 0.0
                up = max(up, float(cb.height) + v)
                down = max(down, -v)
        ups.append(up)
        downs.append(down)
    # ReportLabは1行目のベースラインを段落の上端から文字の大きさぶん下に置き，以降は行の間隔（leading）ずつ下げる．
    # 隣り合う行の数式が重ならない行の間隔にし，1行目の上と最後の行の下にはみ出す分だけ余白を足す
    leading = max([style.leading] + [downs[i] + ups[i + 1] + fs * 0.5 for i in range(len(lines) - 1)])
    top = max(0.0, ups[0] - fs + 1.0)
    bottom = max(0.0, downs[-1] - (leading - fs) + 1.0)
    st2 = ParagraphStyle(style.name + "_m2", parent=st, leading=leading,
                         spaceBefore=style.spaceBefore + top, spaceAfter=style.spaceAfter + bottom)
    return _P(markup, st2, width)


_BUDOUX = None


def _phrase_bounds(plain):
    """文の中の文節の切れ目（文字の位置）の集合．BudouX がなければ None（どこでも改行してよい）．"""
    global _BUDOUX
    if _BUDOUX is None:
        try:
            import budoux
            _BUDOUX = budoux.load_default_japanese_parser()
        except Exception:  # pip install budoux ができない環境では今までどおり1文字ごとに改行してよい
            _BUDOUX = False
    if not _BUDOUX:
        return None
    b, n = set(), 0
    for ch in _BUDOUX.parse(plain):
        n += len(ch)
        b.add(n)
    return b


def _phrase_break(plain, starts, lines, skip=()):
    """文節の途中で切れている最初の行を探し，その文節の頭（改行を入れる位置）を返す．なければ None．
    skip は直せなかった位置（その位置までの文字列）の集合．"""
    bounds = _phrase_bounds(plain)
    if not bounds:
        return None
    for k in range(1, len(lines)):
        p0, p = starts[k - 1], starts[k]
        if p >= len(plain) or p in bounds or getattr(lines[k - 1], "lineBreak", False):
            continue
        b = max((x for x in bounds if p0 < x < p), default=None)
        # 文節が長くて前の行が半分より短くなるときは，その文節の途中で切ってよい
        if b is not None and b - p0 >= 0.5 * (p - p0) and plain[b] not in textsplit.ALL_CANNOT_START \
                and plain[:b] not in skip:
            return b
    return None


def _P(markup, style, width, phrase=True):
    """禁則処理を補強したParagraphを作る．
    ReportLabは行頭禁則文字を1文字しかぶら下げないため，「」．」のように2文字続くと
    行頭に句読点が来る．その場合は手前で改行を入れて組み直す．
    phrase=True なら，文節の途中でも改行しないようにする（収まらなければ文節は気にせず組み直す）．"""
    orig, skip = markup, set()
    for _ in range(60):
        p = Paragraph(markup, style)
        p.wrap(width, 10 ** 6)
        bl = getattr(p, "blPara", None)
        if bl is None or style.wordWrap != "CJK":  # 英文（単語単位で改行）は直さない
            return p
        lines = bl.lines
        # 1つの書体だけの段落（kind 0）は行が (余白, [文字列]) の組，それ以外は words を持つ
        texts = ["".join(ln[1]) if isinstance(ln, tuple) else "".join(w.text for w in ln.words) for ln in lines]
        starts, cum = [], 0
        for t in texts:
            starts.append(cum)
            cum += len(t)
        plain = "".join(texts)
        bad = None
        for k in range(1, len(lines)):
            if starts[k] < len(plain) and plain[starts[k]] in textsplit.ALL_CANNOT_START \
                    and not getattr(lines[k - 1], "lineBreak", False):
                bad = k
                break
        if bad is None:
            # 文節（「とすること」「四つの」など）の途中で改行しない．文節の切れ目は BudouX で求める
            j = _phrase_break(plain, starts, lines, skip) if phrase else None
            if j is None:
                return p
            pos = _plain_to_markup_pos(markup, j, plain)
            # 位置が合わない（数式の画像のそばなど）ときや，同じ所に改行が重なるときは，その行は直さない
            if not _same(markup[pos:pos + 1], plain[j]) or markup[max(0, pos - 5):pos] == "<br/>":
                skip.add(plain[:j])
                continue
            markup = markup[:pos] + "<br/>" + markup[pos:]
            continue
        j = starts[bad] - 1
        while j > starts[bad - 1] + 1 and plain[j] in textsplit.ALL_CANNOT_START:
            j -= 1
        pos = _plain_to_markup_pos(markup, j, plain)
        if not _same(markup[pos:pos + 1], plain[j]):  # 位置が合わないときは直さない（改行が末尾に重なるのを防ぐ）
            return p
        markup = markup[:pos] + "<br/>" + markup[pos:]
    if phrase:  # 禁則と文節の直しが行ったり来たりして決まらないときは，文節を気にせずに組む
        return _P(orig, style, width, phrase=False)
    return Paragraph(markup, style)


class Styles:
    def __init__(self, font, size):
        lead = size * 1.6
        self.size = size
        global MATH_SIZE
        MATH_SIZE = size

        def st(name, **kw):
            base = dict(fontName=font, fontSize=size, leading=lead, wordWrap="CJK", autoLeading="max")
            base.update(kw)
            return ParagraphStyle(name, **base)

        self.title = st("title", fontSize=size * 1.5, leading=size * 2.1, alignment=TA_CENTER)
        self.subtitle = st("subtitle", fontSize=size * 1.05, leading=size * 1.6, alignment=TA_CENTER)
        self.heading = st("heading", fontSize=size * 1.2, leading=size * 1.8, spaceAfter=size * 0.4)
        self.body = st("body")
        en = dict(fontName=LATIN_FONT, fontSize=size, wordWrap=None, leading=size * 1.6, autoLeading="max")
        self.font = font
        self.body_en = st("body_en", **en)
        self.indent = st("indent", leftIndent=size * 2.2, firstLineIndent=-size * 2.2)
        self.indent_en = st("indent_en", leftIndent=size * 2.2, firstLineIndent=-size * 2.2, **en)
        self.choice = st("choice", leftIndent=size * 3.2, firstLineIndent=-size * 1.2)
        self.choice_en = st("choice_en", leftIndent=size * 3.2, firstLineIndent=-size * 1.2, **en)
        self.name_field = st("name_field", alignment=2)  # 右寄せ
        self.note = st("note", fontSize=size * 0.85, leading=size * 1.35, textColor=colors.HexColor("#444444"))

    def pick(self, kind, text):
        en = is_mostly_latin(text)
        return getattr(self, kind + "_en") if en and hasattr(self, kind + "_en") else getattr(self, kind)


SHOW_LEVEL = False  # JSONの "show_level": true で設問番号の前に【基礎】などを出す
FIGURES = {}  # 図の id → 図の定義（extends で使い回すため．figures_from の問題JSONの図も入る）
FIGURE_NOTE_DEFAULT = "※問題の図は，必ずしも正確ではない．"


def block_flowables(block, s, font, base_dir, width=None):
    """1つのブロックをFlowableのリストに変換する．"""
    W = width or FRAME_INNER_W  # 枠（passage）の中では枠の内側の幅で組む
    t = block.get("type", "text")
    gap = Spacer(1, s.size * 0.5)
    out = []
    if t == "text":
        txt = block["text"]
        out.append(P(esc(txt), s.pick("body", txt), W))
    elif t == "note":
        out.append(P(esc(block["text"]), s.note, W))
    elif t == "choices":
        # 解答群（⓪ …，① … のように番号から始める選択肢の一覧）．設問に付けない選択肢に使う
        title = P(esc(block["title"]), s.body, W) if block.get("title") else None
        items = block.get("items", [])
        # 共通テストと同じく枠で囲み，5つ以上なら2列（左から右へ ⓪①／②③…）に並べる
        ncol = 2 if len(items) >= 5 else 1
        pad = s.size * 0.6
        col_w = (W - 2) / ncol
        rows = []
        for i in range(0, len(items), ncol):
            row = []
            for c in items[i:i + ncol]:
                st = s.pick("choice", c)
                st = ParagraphStyle(st.name + "_box", parent=st, leftIndent=s.size * 1.6,
                                    firstLineIndent=-s.size * 1.6)
                row.append(P(esc(c), st, col_w - 2 * pad))
            rows.append(row + [""] * (ncol - len(row)))
        if rows:
            tbl = Table(rows, colWidths=[col_w] * ncol)
            tbl.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), pad),
                ("RIGHTPADDING", (0, 0), (-1, -1), pad),
                ("TOPPADDING", (0, 0), (-1, -1), s.size * 0.15),
                ("BOTTOMPADDING", (0, 0), (-1, -1), s.size * 0.15),
            ]))
            # 見出し（「［コ］の解答群」）と枠が別のページ（面）に分かれないようにする
            if title:
                # 見出し（「［コ］の解答群」）と枠が別のページ（面）に分かれないよう，1つの表にまとめる
                tbl = Table([[title], [tbl]], colWidths=[W])
                tbl.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                         ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
            out.append(tbl)
        elif title:
            out.append(title)
    elif t == "passage":
        txt = block.get("text", "")
        style = s.pick("body", txt)
        cell_w = W - 2 - s.size * 1.6
        inner = [[P(esc(p), style, cell_w)] for p in txt.split("\n\n")] if txt else []
        # 英語の長文のように，見出し・表・図まで含めた本文全体を1つの枠で囲む
        for b in block.get("blocks", []):
            if b.get("type") not in ("text", "note", "table", "image", "figure", "space"):
                raise ValueError(f"枠（passage）の中に入れられないブロックtype: {b.get('type')}")
            inner += [[f] for f in block_flowables(b, s, font, base_dir, cell_w)]
        if inner and isinstance(inner[-1][0], Spacer):
            inner.pop()  # 枠の下に余白をためない
        if block.get("title"):
            ttl = block["title"]
            inner.insert(0, [Paragraph("<b>" + esc(ttl) + "</b>", s.pick("body", ttl))])
        tbl = Table(inner, colWidths=[W - 2])
        tbl.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.6, colors.black),
            ("LEFTPADDING", (0, 0), (-1, -1), s.size * 0.8),
            ("RIGHTPADDING", (0, 0), (-1, -1), s.size * 0.8),
            ("TOPPADDING", (0, 0), (-1, -1), s.size * 0.25),
            ("BOTTOMPADDING", (0, 0), (-1, -1), s.size * 0.25),
        ]))
        out.append(tbl)
    elif t in ("question", "answer"):
        num = block.get("number", "")
        txt = block.get("text", "")
        # 設問番号（「問1」など）は日本語書体で組む
        head = f'<font name="{font}"><b>{esc(num)}</b>　</font>' if num else ""
        if SHOW_LEVEL and t == "question" and block.get("level"):
            head = f'<font name="{font}">【{esc(block["level"])}】</font>' + head
        if t == "answer" and block.get("correct") not in (None, ""):
            head += f'<font name="{font}"><b>正答：{esc(block["correct"])}</b></font><br/>'
        out.append(P(head + esc(txt), s.pick("indent", txt), W))
        for c in block.get("choices", []):
            out.append(P(esc(c), s.pick("choice", c), W))
        if block.get("answer_lines"):
            n = int(block["answer_lines"])
            rows = [[""] for _ in range(n)]
            tbl = Table(rows, colWidths=[W - s.size * 2.2], rowHeights=[s.size * 2.0] * n)
            tbl.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.grey)]))
            tbl.hAlign = "RIGHT"
            out.append(tbl)
    elif t == "table":
        rows = block["rows"]
        ncol = max(len(r) for r in rows)
        widths = block.get("col_widths_ratio")
        if widths:
            total = sum(widths)
            cw = [(W - 2) * w / total for w in widths]
        else:
            cw = [(W - 2) / ncol] * ncol
        data = [[P(esc(c), s.pick("body", str(c)), cw[j] - 12) for j, c in enumerate(r)] for r in rows]
        tbl = Table(data, colWidths=cw, repeatRows=1 if block.get("header", True) else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                 ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if block.get("header", True):
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")))
        tbl.setStyle(TableStyle(style))
        out.append(tbl)
    elif t == "figure":
        spec = figures.resolve(block, FIGURES)
        try:
            out.append(figures.render(spec, font, s.size, W, FRAME_H * 0.6))
        except figures.FigureError as e:
            sys.exit(f"[error] 図 {block.get('id', '')}：{e}")
    elif t == "image":
        path = block["path"]
        if not os.path.isabs(path):
            path = os.path.join(base_dir, path)
        w = min(block.get("width_mm", 80) * mm, W)
        img = Image(path)
        ratio = img.imageHeight / float(img.imageWidth)
        img.drawWidth, img.drawHeight = w, w * ratio
        out.append(img)
    elif t == "space":
        out.append(Spacer(1, s.size * float(block.get("lines", 1)) * 1.6))
        return out
    else:
        raise ValueError(f"未対応のブロックtype: {t}")
    out.append(gap)
    return out


def section_groups(sec, s, font, base_dir):
    """大問を「まとまり」のリストにする．1つのまとまり＝1つのブロック（設問なら問題文・選択肢・解答欄）．
    見出しと指示文は最初のまとまりにくっつけ，見出しだけがページの下に残らないようにする．"""
    head = []
    if sec.get("heading"):
        head.append(Paragraph("<b>" + esc(sec["heading"]) + "</b>", s.heading))
    if sec.get("instruction"):
        head.append(P(esc(sec["instruction"]), s.body, FRAME_INNER_W))
        head.append(Spacer(1, s.size * 0.5))
    groups, prev = [], None
    for b in sec.get("blocks", []):
        fl = block_flowables(b, s, font, base_dir)
        if b.get("type") == "figure" and groups:
            # 図は直前の問題文・設問と同じページ（面）に置く．設問に解答欄があるときは，
            # 問題文のすぐ下（解答欄の上）に入れる
            if prev and prev.get("type") == "question" and prev.get("answer_lines"):
                groups[-1][-2:-2] = fl
            else:
                groups[-1] += fl
        elif b.get("type") == "choices" and groups:
            # 解答群は直前の設問と同じページ（面）に置く
            groups[-1] += fl
        else:
            groups.append(fl)
            prev = b
    if groups:
        groups[0] = head + groups[0]
    else:
        groups = [head]
    return groups


def section_flowables(sec, s, font, base_dir):
    return [f for g in section_groups(sec, s, font, base_dir) for f in g]


NAME_FIELD_DEFAULT = "　　年　　組　　番　名前＿＿＿＿＿＿＿＿＿＿＿＿"


def cover_flowables(doc, s):
    out = [Paragraph(esc(doc.get("title", "")), s.title)]
    if doc.get("subtitle"):
        out.append(Paragraph(esc(doc["subtitle"]), s.subtitle))
    nf = doc.get("name_field")
    if nf:
        text = NAME_FIELD_DEFAULT if nf is True else str(nf)
        out.append(Spacer(1, s.size * 0.4))
        out.append(Paragraph(esc(text), s.name_field))
    note = figure_note(doc)
    if note:
        out.append(Spacer(1, s.size * 0.4))
        out.append(P(esc(note), s.body, FRAME_INNER_W))
    out.append(Spacer(1, s.size))
    return out


def has_blocks(doc, kind):
    return any(b.get("type") == kind for sec in doc.get("sections", []) for b in sec.get("blocks", []))


def figure_note(doc):
    """問題冊子の先頭（題名の下）に入れる「図は正確とは限らない」の注記．図のある問題冊子にだけ入れる．"""
    v = doc.get("figure_note")
    if v is False:
        return None
    if isinstance(v, str) and v.strip():
        return v
    if has_blocks(doc, "figure") and has_blocks(doc, "question"):
        return FIGURE_NOTE_DEFAULT
    return None


LONG_CORRECT = 14  # これより長い正答（記述の模範解答など）は採点表では「解説参照」にする
SCORE_MIN_SIZE = 8  # 採点表を1ページに収めるために小さくするときの下限（pt）


def _fmt_pts(v):
    return str(int(v)) if float(v).is_integer() else str(v)


def section_label(sec, i):
    """採点表の「問題番号」欄の文字．score_label がなければ見出しの最初の語，それもなければ「大問i」．"""
    if sec.get("score_label"):
        return str(sec["score_label"])
    head = str(sec.get("heading", "")).strip()
    return re.split(r"[\s　]+", head)[0] if head else f"大問{i}"


def check_score_doc(doc):
    """採点表を作れるか調べ，問題があればエラーで止める．（合計点）を返す．"""
    missing, total, opt = [], 0.0, []
    for i, sec in enumerate(doc["sections"], 1):
        sub = 0.0
        for b in sec.get("blocks", []):
            if b.get("type") != "answer":
                continue
            if b.get("points") in (None, ""):
                missing.append(f"{section_label(sec, i)} {b.get('number', '')}")
            else:
                sub += float(b["points"])
        if sec.get("optional"):
            opt.append(sub)
        else:
            total += sub
    if missing:
        sys.exit(f"[error] score_table: true なのに配点（points）がない解答がある：{missing}")
    if opt:
        n = doc.get("optional_count")
        if not isinstance(n, int) or not 0 < n <= len(opt):
            sys.exit(f"[error] 選択問題（optional）が{len(opt)}つあるのに，optional_count（選ぶ数）がないか範囲外：{n}")
        total += sum(sorted(opt, reverse=True)[:n])  # 満点は配点の大きい大問を選んだとき
    if doc.get("total_points") not in (None, "") and abs(total - float(doc["total_points"])) > 1e-9:
        sys.exit(f"[error] 配点の合計が{_fmt_pts(total)}点で，total_points（{doc['total_points']}点）と合わない．")
    return total


def _score_table(secs, start, s, font, width, use_no, total=None):
    """sections の一部（start は最初の大問の番号）から採点表のTableを作る．total を渡すと合計の行を付ける．
    （Table，＊を使ったか，順不同を使ったか）を返す．"""
    star = order_free = False
    cs = ParagraphStyle("score_c", fontName=font, fontSize=s.size, leading=s.size * 1.25,
                        alignment=TA_CENTER, wordWrap="CJK", autoLeading="max")

    def c(text):
        m = esc(text)
        if "<img" in m:
            # 分数などの背の高い数式がセルの枠に重ならないよう，上下に余白を足す
            p = P(m, cs, width * 0.4)
            inner = ParagraphStyle(cs.name + "_i", parent=p.style, spaceBefore=0, spaceAfter=0)
            return [Spacer(1, p.style.spaceBefore), Paragraph(m, inner), Spacer(1, p.style.spaceAfter)]
        return Paragraph(m, cs)

    use_num = any(b.get("number") not in (None, "") for x in secs for b in x.get("blocks", []) if b.get("type") == "answer")
    header = ["問題\n番号\n(配点)"] + (["設問"] if use_num else []) + (["解答\n番号"] if use_no else []) \
        + ["正解", "配点", "正否"]
    # 列の幅：中身がいちばん長いものに合わせ，余りは正解と正否（書き込む欄）に回す
    def w(text):
        return max(pdfmetrics.stringWidth(mathrender.plain_text(x), font, s.size) for x in str(text).split("\n")) + 6
    cols = [[f"{section_label(x, i)}" for i, x in enumerate(secs, start)] + ["（000）"]]
    if use_num:
        cols.append([b.get("number", "") for x in secs for b in x.get("blocks", []) if b.get("type") == "answer"]
                    + ["小計"])
    if use_no:
        cols.append([b.get("answer_no", "") for x in secs for b in x.get("blocks", []) if b.get("type") == "answer"])
    corrs = [str(b.get("table_correct", b.get("correct", ""))) for x in secs for b in x.get("blocks", [])
             if b.get("type") == "answer"]
    # 正解の列に要る幅（w() の +6 のうち，セルの左右の余白は4pt）
    real = -2 + max(w("解説参照" if len(mathrender.plain_text(x)) > LONG_CORRECT else x) for x in corrs + [""])
    cols += [["000"], ["00＊"], ["000"]]
    need = [max([w(h)] + [w(v) for v in vals]) for h, vals in zip(header, cols)]
    extra = width - sum(need)
    short = 0
    if extra >= 0:
        cw = need[:]
        cw[-3] += extra * 0.6
        cw[-1] += extra * 0.4
        # 正解が収まらなければ，正否の欄（書き込む欄）から幅を回す
        short = max(0.0, real - cw[-3])
        move = min(short, cw[-1] - need[-1])
        cw[-3] += move
        cw[-1] -= move
        short -= move
    if extra < 0 or short > 0:
        need[-3] = max(need[-3], real)
        # 幅が足りないときは，文字の列（設問・解答番号・正解）のうち広いものから削って幅をそろえる
        flex = list(range(1, len(need) - 2))
        avail = width - sum(need[k] for k in range(len(need)) if k not in flex)
        cw = need[:]
        lo, hi = 0.0, max(need[k] for k in flex)
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sum(min(need[k], mid) for k in flex) <= avail else (lo, mid)
        if avail > 0 and lo >= max(need[0], s.size * 3):
            for k in flex:
                cw[k] = min(need[k], lo)
            left = width - sum(cw)  # 余った幅は今までどおり正解と正否に回す
            cw[-3] += left * 0.6
            cw[-1] += left * 0.4
        else:
            cw = [x * width / sum(need) for x in need]
    rows = [[c(h) for h in header]]
    ncol = len(header)
    i_pts = ncol - 2
    pad = s.size * getattr(s, "score_pad", 0.25)
    style = [("GRID", (0, 0), (-1, -1), 0.5, colors.black),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
             ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
             ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]
    for i, sec in enumerate(secs, start):
        ans = [b for b in sec.get("blocks", []) if b.get("type") == "answer"]
        if not ans:
            continue
        sub = sum(float(b["points"]) for b in ans)
        first = len(rows)
        for b in ans:
            corr = str(b.get("table_correct", b.get("correct", "")))
            if len(mathrender.plain_text(corr)) > LONG_CORRECT:
                corr = "解説参照"
            pts = _fmt_pts(float(b["points"]))
            if b.get("all_or_nothing"):
                pts += "＊"
                star = True
            pts += str(b.get("mark", ""))  # 独自の記号（意味は score_table_notes に書く）
            if b.get("order_free"):
                order_free = True
            rows.append([""] + ([c(b.get("number", ""))] if use_num else [])
                        + ([c(b.get("answer_no", ""))] if use_no else [])
                        + [c(corr), c(pts), ""])
        # 小計の行の正否の欄は空欄（大問ごとの小計点を書き込む）
        rows.append([""] + [c("小計")] + [""] * (i_pts - 2) + [c(_fmt_pts(sub)), ""])
        last = len(rows) - 1
        rows[first][0] = c(f"{section_label(sec, i)}\n（{_fmt_pts(sub)}）")
        style += [("SPAN", (0, first), (0, last)),
                  ("SPAN", (1, last), (i_pts - 1, last)),
                  ("BACKGROUND", (1, last), (i_pts, last), colors.HexColor("#F5F5F5"))]
    if total is not None:
        rows.append([c("合計")] + [""] * (i_pts - 1) + [c(_fmt_pts(total)), ""])
        last = len(rows) - 1
        style += [("SPAN", (0, last), (i_pts - 1, last)),
                  ("BACKGROUND", (0, last), (i_pts, last), colors.HexColor("#F5F5F5")),
                  ("LINEABOVE", (0, last), (-1, last), 1.2, colors.black)]
    tbl = Table(rows, colWidths=cw, repeatRows=1)
    tbl.setStyle(TableStyle(style))
    return tbl, star, order_free


def _score_notes(s, star, order_free, extra=()):
    notes = []
    if star:
        notes.append("＊は，全部正解の場合のみ点を与える．")
    if order_free:
        notes.append("－（ハイフン）でつながれた正解は，順序を問わない．")
    notes += list(extra)
    if not notes:
        return []
    ind = s.note.fontSize * 3  # 「（注）」の幅だけ2行目以降を下げる
    st = ParagraphStyle("score_note", parent=s.note, leftIndent=ind, firstLineIndent=-ind)
    return [Spacer(1, s.size * 0.4),
            P("（注）" + "<br/>".join(f"{k}　{esc(n)}" for k, n in enumerate(notes, 1)), st, FRAME_INNER_W)]


def score_table_flowables(doc, s, font, with_cover=False):
    """解答・配点表（採点表）を作る．大問ごとに「設問・（解答番号）・正解・配点・正否」を並べ，
    大問ごとの小計と合計の行を付ける．正否の欄は空欄で，設問の行には○×，小計と合計の行には点数を書き込む．
    1ページに収まればそのまま，収まらなければ左右2列に分けて1ページに収める．それでも収まらなければ，
    1ページ目（題名・表・注記）の文字だけを小さくして（下限 SCORE_MIN_SIZE）1ページに収める．解説の文字の大きさは変えない．
    下限でも収まらなければ，本文と同じ大きさの1列のままページをまたぐ．
    （Flowableのリスト，1ページに収まったか，表の文字の大きさ）を返す．"""
    total = check_score_doc(doc)
    secs = doc["sections"]
    use_no = any(b.get("answer_no") not in (None, "")
                 for sec in secs for b in sec.get("blocks", []) if b.get("type") == "answer")
    title = doc.get("score_table_title") or f"解答・配点（{_fmt_pts(total)}点満点）"

    def head(st):  # 題名と見出しも表と一緒に小さくする（1ページ目全体で収める）
        return (cover_flowables(doc, st) if with_cover else []) + [Paragraph(esc(title), st.heading)]
    tw = FRAME_INNER_W - 2
    extra = [str(x) for x in doc.get("score_table_notes", [])]
    opt = [section_label(x, i) for i, x in enumerate(secs, 1) if x.get("optional")]
    if opt:
        names = f"{opt[0]}～{opt[-1]}" if len(opt) > 2 else "，".join(opt)
        req = [section_label(x, i) for i, x in enumerate(secs, 1) if not x.get("optional")]
        extra.append((f"{req[0]}～{req[-1]}は必答．" if len(req) > 1 else f"{req[0]}は必答．" if req else "")
                     + f"{names}のうちから{doc['optional_count']}問選択．")
    size = s.size
    while size >= SCORE_MIN_SIZE:
        ts = s
        if size != s.size:
            ts = Styles(font, size)
            ts.score_pad = 0.1  # 小さくするときは行の上下の余白も詰める
        out, one = _score_layout(secs, head(ts), ts, font, tw, use_no, total, extra=extra)
        if one:
            return out, True, size
        size = round(size - 0.25, 2)
    out, _ = _score_layout(secs, head(s), s, font, tw, use_no, total, single=True, extra=extra)
    return out, False, s.size


def _score_layout(secs, head, s, font, tw, use_no, total, single=False, extra=()):
    """採点表を1列，収まらなければ左右2列で組む．（Flowableのリスト，1ページに収まったか）を返す．"""
    one, star, of = _score_table(secs, 1, s, font, tw, use_no, total)
    out = head + [one] + _score_notes(s, star, of, extra)
    if single or height_of(out) <= FRAME_H:
        return out, height_of(out) <= FRAME_H
    # 左右2列：行数がなるべくそろう位置で大問を分ける
    sizes = [len([b for b in x.get("blocks", []) if b.get("type") == "answer"]) + 1 for x in secs]
    best_k, best = 1, None
    for k in range(1, len(secs)):
        m = max(sum(sizes[:k]), sum(sizes[k:]) + 1)
        if best is None or m < best:
            best_k, best = k, m
    if len(secs) >= 2:
        gap = s.size * 0.8
        cw = (tw - gap) / 2
        left, s1, o1 = _score_table(secs[:best_k], 1, s, font, cw, use_no)
        right, s2, o2 = _score_table(secs[best_k:], best_k + 1, s, font, cw, use_no, total)
        outer = Table([[left, "", right]], colWidths=[cw, gap, cw])
        outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        out2 = head + [outer] + _score_notes(s, s1 or s2, o1 or o2, extra)
        if height_of(out2) <= FRAME_H:
            return out2, True
    return out, False


def height_of(flowables):
    h = 0.0
    for f in flowables:
        _, fh = f.wrap(FRAME_INNER_W, FRAME_H)
        h += fh + f.getSpaceBefore() + f.getSpaceAfter()
    return h


def score_report(doc, size, font):
    """採点表の要約（満点，1ページに収まったか）．"""
    s = Styles(font, size)
    _, one, tsize = score_table_flowables(doc, s, font, with_cover=doc.get("title_on_first_page", True))
    if not one:
        print(f"[warn] 解答・配点表が文字を {SCORE_MIN_SIZE}pt まで小さくしても1ページに収まらないため，"
              "大問の切れ目で次のページに続けた．", file=sys.stderr)
    return {"total_points": float(check_score_doc(doc)), "one_page": one, "font_size_pt": tsize}


def fits(doc, size, font, base_dir):
    """各大問が1ページに収まるかを調べ，収まらない大問の番号を返す．"""
    s = Styles(font, size)
    over = []
    for i, sec in enumerate(doc["sections"]):
        fl = section_flowables(sec, s, font, base_dir)
        if i == 0 and doc.get("title_on_first_page", True) and not doc.get("score_table"):
            fl = cover_flowables(doc, s) + fl
        if height_of(fl) > FRAME_H:
            over.append(i)
    # 採点表は表の文字だけを小さくして1ページに収めるので，解説の文字の大きさを選ぶときには考えない
    return over


def choose_size(doc, font, base_dir, min_size, max_size, fixed=None):
    if fixed:
        return fixed, fits(doc, fixed, font, base_dir)
    # 最小の大きさでも収まらない大問は，どうせページをまたぐので，その大問のために全体を小さくしない
    unavoidable = set(fits(doc, min_size, font, base_dir))
    if len(unavoidable) == len(doc["sections"]):
        # どの大問も収まらないなら，大きくするほど面が増えるだけなので最小の大きさにする
        return min_size, sorted(unavoidable)
    size = max_size
    while size >= min_size:
        over = fits(doc, size, font, base_dir)
        if set(over) <= unavoidable:
            return size, over
        size = round(size - 0.25, 2)
    return min_size, sorted(unavoidable)


def build(doc, out_path, font, base_dir, size, flow=False):
    """PDFを作り，（ページ数，ページをまたいだ大問の番号）を返す．"""
    s = Styles(font, size)
    story = []
    spans = []
    scored = bool(doc.get("score_table"))
    if scored:
        # 1ページ目（から）に解答・配点表を置き，解説は次のページから始める
        fl, _, _ = score_table_flowables(doc, s, font, with_cover=doc.get("title_on_first_page", True))
        story.extend(fl)
        story.append(PageBreak())
    for i, sec in enumerate(doc["sections"]):
        if i > 0 and not flow:
            story.append(PageBreak())
        if i == 0 and doc.get("title_on_first_page", True) and not scored:
            story.extend(cover_flowables(doc, s))
        if flow:
            groups = section_groups(sec, s, font, base_dir)
            flat = [f for g in groups for f in g] + [Spacer(1, s.size * 0.8)]
            if height_of(flat) <= FRAME_H:
                # 大問がページをまたぐなら，大問の前で改ページする
                story.append(KeepTogether(flat))
            else:
                # 1ページに収まらない大問は，設問の切れ目でだけページをまたぐ
                spans.append(i + 1)
                for g in groups:
                    story.append(KeepTogether(g))
                story.append(Spacer(1, s.size * 0.8))
        else:
            story.extend(section_flowables(sec, s, font, base_dir))

    footer = doc.get("footer", "")

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont(font, 9)
        canvas.drawCentredString(PAGE_W / 2, MARGIN_BOTTOM - 2 * mm, f"- {d.page} -")
        if footer:
            canvas.drawRightString(PAGE_W - MARGIN_X, MARGIN_BOTTOM - 2 * mm, footer)
        canvas.restoreState()

    pdf = SimpleDocTemplate(out_path, pagesize=(PAGE_W, PAGE_H), leftMargin=MARGIN_X, rightMargin=MARGIN_X,
                            topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM + FOOTER_SPACE,
                            title=doc.get("title", ""), author=doc.get("author", ""))
    pdf.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return pdf.page, spans


def booklet_order(n_pages):
    """中とじ冊子の面付け順（B4の各面の 左，右 の順に並べた論理ページ番号）を返す．"""
    order = []
    for i in range(n_pages // 4):
        order += [n_pages - 2 * i, 1 + 2 * i,          # おもて面：左，右
                  2 + 2 * i, n_pages - 1 - 2 * i]      # うら面：左，右
    return order


def sequential_order(n_pages):
    """順番どおりの並び（1枚目に1・2，2枚目に3・4…）を返す．"""
    return list(range(1, n_pages + 1))


def build_booklet(doc, out_path, font, base_dir, size, mode="b4-booklet"):
    """B4横にB5を2面ずつ並べて組む．mode が b4-booklet なら中とじの面付け，
    b4-2up なら順番どおり．（PDFのページ数，論理ページ数）を返す．"""
    s = Styles(font, size)
    secs = doc["sections"]
    if mode == "b4-booklet":
        n_pages = ((len(secs) + 3) // 4) * 4
        order = booklet_order(n_pages)
    else:
        n_pages = ((len(secs) + 1) // 2) * 2
        order = sequential_order(n_pages)
    sheet_w, sheet_h = SHEET_B4_LANDSCAPE

    def logical_page(k):
        if k > len(secs):
            return [Spacer(1, 1)]  # 白紙
        fl = []
        if k == 1 and doc.get("title_on_first_page", True):
            fl += cover_flowables(doc, s)
        fl += section_flowables(secs[k - 1], s, font, base_dir)
        return fl

    story = []
    for idx, k in enumerate(order):
        if idx > 0:
            story.append(FrameBreak())
        story.extend(logical_page(k))

    frames = [Frame(off + MARGIN_X, MARGIN_BOTTOM + FOOTER_SPACE, FRAME_W,
                    PAGE_H - MARGIN_TOP - MARGIN_BOTTOM - FOOTER_SPACE, id=fid)
              for off, fid in ((0, "left"), (PAGE_W, "right"))]
    footer = doc.get("footer", "")

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont(font, 8)
        left_no, right_no = order[2 * (d.page - 1)], order[2 * (d.page - 1) + 1]
        for off, no in ((0, left_no), (PAGE_W, right_no)):
            if no <= len(secs):
                canvas.drawCentredString(off + PAGE_W / 2, MARGIN_BOTTOM - 2 * mm, f"- {no} -")
                if footer:
                    canvas.drawRightString(off + PAGE_W - MARGIN_X, MARGIN_BOTTOM - 2 * mm, footer)
        # 折り位置の目印（上下の短い線）
        canvas.setLineWidth(0.3)
        canvas.setStrokeColor(colors.grey)
        canvas.line(sheet_w / 2, sheet_h, sheet_w / 2, sheet_h - 4 * mm)
        canvas.line(sheet_w / 2, 0, sheet_w / 2, 4 * mm)
        canvas.restoreState()

    pdf = BaseDocTemplate(out_path, pagesize=SHEET_B4_LANDSCAPE,
                          title=doc.get("title", ""), author=doc.get("author", ""))
    pdf.addPageTemplates([PageTemplate(id="b4", frames=frames, onPage=on_page)])
    pdf.build(story)
    return pdf.page, n_pages


def pack_faces(groups, avail_h):
    """まとまり（設問など）のリストを，高さ avail_h の面に詰め，面ごとのFlowableのリストを返す．
    まとまりは面をまたがないように詰め，1面に収まらないまとまりだけは中身の切れ目で分ける．"""
    faces, cur, used = [], [], 0.0

    def new_face():
        nonlocal cur, used
        if cur:
            faces.append(cur)
        cur, used = [], 0.0

    def put(f):
        """1つのFlowableを置く．入らなければ次の面へ，1面より大きければ分割する．"""
        nonlocal used
        _, h = f.wrap(FRAME_INNER_W, avail_h)
        h += f.getSpaceBefore() + f.getSpaceAfter()
        if used + h <= avail_h:
            cur.append(f)
            used += h
            return
        if cur and h <= avail_h:
            new_face()
            put(f)
            return
        parts = f.split(FRAME_INNER_W, avail_h - used)
        if len(parts) < 2:
            if cur:
                new_face()
                put(f)
                return
            cur.append(f)  # 分けられない大きなもの（図など）．そのまま置く
            used = avail_h
            return
        put(parts[0])
        new_face()
        for p in parts[1:]:
            put(p)

    for g in groups:
        h = height_of(g)
        if used + h <= avail_h:
            cur.extend(g)
            used += h
        elif h <= avail_h:
            new_face()
            cur.extend(g)
            used = h
        else:
            for f in g:
                put(f)
    new_face()
    return faces


def place_faces(start, k):
    """順番どおりのB4（1枚＝おもて左右・うら左右の4面）で，k面の大問を start 面目（0始まり）から
    置くときの各面の位置を返す．同じ紙のおもてとうらの両方を使わない（めくらずに解ける）ように，
    うらに続きそうなときは白紙を挟んで次の紙のおもてに進める．"""
    pos, used = [], {}
    p = start
    for _ in range(k):
        while True:
            sheet, side = p // 4, (p % 4) // 2
            if used.get(sheet, side) == side:
                break
            p = (sheet + 1) * 4   # 次の紙のおもての左へ
        used[sheet] = side
        pos.append(p)
        p += 1
    return pos


def build_2up(doc, out_path, font, base_dir, size):
    """B4横に順番どおり2面ずつ並べて組む（b4-2up）．
    1面に収まらない大問は，両面印刷でもめくらずに解けるように並べる：
      * 1つの大問が同じ紙のおもてとうらの両方にかからないように，必要なところに白紙の面を挟む
        （2面の大問は同じ側の左右に置く．3面以上の大問は紙のうらを白紙にして次の紙に続ける．
        結果的に片面印刷と同じになる）．白紙の数がいちばん少ない置き方を選ぶ．
    （PDFのページ数，面の情報）を返す．"""
    s = Styles(font, size)
    secs = doc["sections"]
    avail = FRAME_H - 1  # 丸めの誤差で次の面にあふれないよう少し余裕を取る
    slots = []        # 面ごとの内容（None は白紙）
    owner = []        # 面ごとの大問番号（白紙は None）
    inserted = []     # めくらずに済むよう挟んだ白紙の面（1始まり）
    spans = []
    for i, sec in enumerate(secs):
        groups = section_groups(sec, s, font, base_dir)
        if i == 0 and doc.get("title_on_first_page", True):
            groups[0] = cover_flowables(doc, s) + groups[0]
        faces = pack_faces(groups, avail)
        k = len(faces)

        if k > 1:
            spans.append(i + 1)
        start = len(slots)
        best = min((place_faces(start + off, k) for off in range(4)), key=lambda ps: (ps[-1], ps[0]))
        for j, pos in enumerate(best):
            while len(slots) < pos:
                slots.append(None)
                owner.append(None)
                inserted.append(len(slots))
            slots.append(faces[j])
            owner.append(i + 1)
    if len(slots) % 2 == 1:
        slots.append(None)
        owner.append(None)

    story = []
    for idx, fc in enumerate(slots):
        if idx > 0:
            story.append(FrameBreak())
        story.extend(fc if fc else [Spacer(1, 1)])

    numbers, n = [], 0
    for fc in slots:
        if fc:
            n += 1
            numbers.append(n)
        else:
            numbers.append(None)

    frames = [Frame(off + MARGIN_X, MARGIN_BOTTOM + FOOTER_SPACE, FRAME_W,
                    PAGE_H - MARGIN_TOP - MARGIN_BOTTOM - FOOTER_SPACE, id=fid)
              for off, fid in ((0, "left"), (PAGE_W, "right"))]
    footer = doc.get("footer", "")
    inserted_set = set(inserted)

    def on_page(canvas, d):
        canvas.saveState()
        canvas.setFont(font, 8)
        for side, off in ((0, 0), (1, PAGE_W)):
            idx = 2 * (d.page - 1) + side
            if idx >= len(slots):
                continue
            if numbers[idx]:
                canvas.drawCentredString(off + PAGE_W / 2, MARGIN_BOTTOM - 2 * mm, f"- {numbers[idx]} -")
                if footer:
                    canvas.drawRightString(off + PAGE_W - MARGIN_X, MARGIN_BOTTOM - 2 * mm, footer)
            elif idx + 1 in inserted_set:
                canvas.drawCentredString(off + PAGE_W / 2, MARGIN_BOTTOM - 2 * mm, "（このページは白紙です）")
        canvas.restoreState()

    pdf = BaseDocTemplate(out_path, pagesize=SHEET_B4_LANDSCAPE,
                          title=doc.get("title", ""), author=doc.get("author", ""))
    pdf.addPageTemplates([PageTemplate(id="b4", frames=frames, onPage=on_page)])
    pdf.build(story)
    expected = len(slots) // 2
    if pdf.page != expected:
        sys.exit(f"[error] 面の割り付けがずれた（PDF {pdf.page}ページ，想定 {expected}ページ）．"
                 "どこかの面で内容があふれている．")
    return pdf.page, {"faces": len(slots), "content_faces": n, "inserted_blank_faces": inserted,
                      "sections_over_one_page": spans}


def print_advice(spans):
    """両面印刷してよいか（ページをめくらずに解けるか）を返す．"""
    if spans:
        return {"duplex_ok": False,
                "print": f"大問 {spans} がページをまたぐため，片面印刷をすすめる（両面だと解く途中でページをめくることになる）"}
    return {"duplex_ok": True, "print": "どの大問も1ページに収まっているので，両面印刷してよい"}


def warn_spans(spans, size):
    """size：その大問を収めようとした最小の文字の大きさ．"""
    if spans:
        print(f"[warn] 大問 {spans} は{size}ptでも1ページに収まらずページをまたぐ．文字はこれ以上小さくしない．"
              "講師に片面印刷をすすめる（大問を分ける案は出してよいが，本文を減らす案は出さない）．", file=sys.stderr)


def load_figures(doc, base_dir):
    """図の定義を集め（figures_from の問題JSONの図も），図の条件（checks）を調べる．
    条件に合わない図があればPDFを作らずに止める．（図の数，条件の数）を返す．"""
    FIGURES.clear()
    src = doc.get("figures_from")
    if src:
        path = src if os.path.isabs(src) else os.path.join(base_dir, src)
        with open(path, encoding="utf-8") as f:
            other = json.load(f)
        for sec in other.get("sections", []):
            for b in sec.get("blocks", []):
                if b.get("type") == "figure" and b.get("id"):
                    FIGURES[b["id"]] = b
    blocks = [b for sec in doc["sections"] for b in sec.get("blocks", []) if b.get("type") == "figure"]
    for b in blocks:
        if b.get("id"):
            FIGURES[b["id"]] = b
    bad, n_checks = [], 0
    for b in blocks:
        try:
            spec = figures.resolve(b, FIGURES)
            n_checks += len(spec.get("checks", []))
            bad += [f"図 {b.get('id', '(idなし)')}：{m}" for m in figures.run_checks(spec)]
            bad += [f"図 {b.get('id', '(idなし)')}：{m}（値を問題文や図に書いてあるなら \"values_given\": true）"
                    for m in figures.readability(spec)]
        except figures.FigureError as e:
            bad.append(f"図 {b.get('id', '(idなし)')}：{e}")
    if bad:
        sys.exit("[error] 図が問題文の条件と合わないか，読み取る値が目盛りの上にない：\n  " + "\n  ".join(bad))
    return {"figures": len(blocks), "figure_checks": n_checks}


def setup_math(doc, font, font_path):
    """数式（$…$）・解答の枠・フォントにない文字を組む準備をする．"""
    global MATH, BLANK_BOX, FONT_CHARS
    BLANK_BOX = doc.get("blank_box", True) is not False
    family = None
    try:
        f = pdfmetrics.getFont(font)
        FONT_CHARS = set(f.face.charToGlyph.keys())
        family = getattr(f.face, "familyName", None)
        if isinstance(family, bytes):
            family = family.decode("utf-8", "ignore")
    except Exception:
        FONT_CHARS = None
    MATH = mathrender.Renderer(font_path if font_path != "builtin-cid" else None, family)
    # 先にすべての数式・枠・文字を集めてまとめて組む．組めない数式があればPDFを作る前に止める
    bodies = []

    def collect(text):
        for m in _MATH_RE.finditer(text):
            try:
                bodies.append(MATH.math_body(m.group(1)))
            except mathrender.MathError as e:
                MATH_ERRORS.append(str(e))
        rest = _MATH_RE.sub("", text)
        if BLANK_BOX:
            bodies.extend(MATH.blank_body(b) for b in mathrender.BLANK_RE.findall(rest))
        if FONT_CHARS is not None:
            circled = "⓪①②③④⑤⑥⑦⑧⑨⑩" if ord("⓪") not in FONT_CHARS else ""
            bodies.extend(MATH.char_body(c) for c in rest
                          if c in circled or (ord(c) > 127 and ord(c) not in FONT_CHARS and c != "\n"))

    def walk(v):
        if isinstance(v, str):
            collect(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(doc.get("sections", []))
    walk([doc.get("title", ""), doc.get("subtitle", ""), doc.get("score_table_title", "")])
    if MATH.available and not MATH_ERRORS:
        MATH.prefetch(bodies)
        for b in dict.fromkeys(bodies):
            try:
                MATH._compile(b)
            except mathrender.MathError as e:
                MATH_ERRORS.append(str(e))
    if MATH_ERRORS:
        sys.exit("[error] 数式を組めなかった．JSONの $…$ を直すこと：\n" + "\n".join(sorted(set(MATH_ERRORS))))


def math_report():
    """結果の報告に入れる数式の情報．使えない数式があればPDFを作らずに止める．"""
    if MATH_ERRORS:
        errs = sorted(set(MATH_ERRORS))
        sys.exit("[error] 数式を組めなかった．JSONの $…$ を直すこと：\n" + "\n".join(errs))
    if not MATH or not MATH.used and MATH.available:
        return {}
    if not MATH.available:
        print("[warn] Typst（pip install typst）が使えないため，数式を √ や ／ を使った簡易表示にした．"
              "講師への報告に「数式は簡易表示」と書くこと．", file=sys.stderr)
        return {"math": "fallback"}
    return {"math": MATH.mode, "math_images": MATH.used}


def main():
    ap = argparse.ArgumentParser(description="教材JSONからPDFを作る")
    ap.add_argument("json_path")
    ap.add_argument("out_pdf")
    ap.add_argument("--layout", choices=sorted(LAYOUTS), help="判型．省略時はJSONの layout，なければ a4")
    ap.add_argument("--font", help="日本語TrueTypeフォント（.ttf/.ttc）のパス")
    ap.add_argument("--min-size", type=float, default=12.0,
                    help="自動調整で使う最小の文字の大きさ．読みにくくなるので既定より小さくしない")
    ap.add_argument("--max-size", type=float, default=16.0)
    ap.add_argument("--size", type=float, help="文字の大きさを固定する（自動調整しない）")
    a = ap.parse_args()

    with open(a.json_path, encoding="utf-8") as f:
        doc = json.load(f)
    if not doc.get("sections"):
        sys.exit("[error] sections が空．大問を1つ以上入れること．")
    base_dir = os.path.dirname(os.path.abspath(a.json_path))
    global SHOW_LEVEL
    SHOW_LEVEL = bool(doc.get("show_level"))
    fig_report = load_figures(doc, base_dir)
    layout = a.layout or doc.get("layout", "a4")
    configure_layout(layout)
    font, font_path = register_font(a.font)
    global JP_FONT
    JP_FONT = font
    setup_math(doc, font, font_path)
    if doc.get("score_table") and layout != "a4":
        sys.exit("[error] score_table（解答・配点表）は解答・解説用なのでA4（--layout a4）でだけ使える．")
    page_break = doc.get("page_break", "section")
    if page_break not in ("section", "none"):
        sys.exit(f"[error] page_break は section か none：{page_break}")
    if page_break == "none":
        if layout != "a4":
            sys.exit("[error] page_break: none（大問を続けて並べる）はA4でだけ使える．")
        size = a.size or float(doc.get("font_size", 12))
        if not a.size and size < a.min_size:
            print(f"[warn] font_size {size}pt は最小の{a.min_size}ptより小さいので{a.min_size}ptにした．", file=sys.stderr)
            size = a.min_size
        pages, spans = build(doc, a.out_pdf, font, base_dir, size, flow=True)
        rep = {"output": a.out_pdf, "layout": layout, "page_break": "none", "font": font_path,
               "font_size_pt": size, "sections": len(doc["sections"]), "pages": pages,
               "sections_over_one_page": spans, **print_advice(spans)}
        if doc.get("score_table"):
            rep["score_table"] = score_report(doc, size, font)
        if fig_report["figures"]:
            rep.update(fig_report)
        rep.update(math_report())
        print(json.dumps(rep, ensure_ascii=False))
        warn_spans(spans, size)
        return
    size, over = choose_size(doc, font, base_dir, a.min_size, a.max_size, a.size)

    if layout == "b4-2up":
        sheets, info = build_2up(doc, a.out_pdf, font, base_dir, size)
        spans = info["sections_over_one_page"]
        if info["inserted_blank_faces"]:
            how = ("B4横・両面印刷（短辺とじ）．1面に収まらない大問はめくらずに解けるよう白紙の面を挟んだ"
                   f"（白紙：{info['inserted_blank_faces']}面目）．順に重ねて左上などをとじる")
        else:
            how = "B4横・片面印刷でも両面印刷（短辺とじ）でもよい．順に重ねて左上などをとじる"
        report = {"output": a.out_pdf, "layout": layout, "font": font_path, "font_size_pt": size,
                  "sections": len(doc["sections"]), "pdf_pages": sheets, **info,
                  "duplex_ok": True, "print": how}
        if fig_report["figures"]:
            report.update(fig_report)
        report.update(math_report())
        print(json.dumps(report, ensure_ascii=False))
        if spans:
            print(f"[info] 大問 {spans} は{a.size or a.min_size}ptでもB5の1面に収まらないため，"
                  "見開き（2面）か，うらを白紙にした並びにした．文字はこれ以上小さくしない．", file=sys.stderr)
        return

    if layout == "b4-booklet":
        if over:
            sys.exit(f"[error] 大問 {[i + 1 for i in over]} が{a.size or a.min_size}ptでもB5の1面に収まらない．"
                     "中とじ冊子では並びが崩れるためPDFを作らない．文字はこれ以上小さくしない．"
                     "B4（順番どおり，白紙を挟む）かA4にするか，大問を分けるかを講師に相談すること（本文を減らす案は出さない）．")
        sheets, n_pages = build_booklet(doc, a.out_pdf, font, base_dir, size, mode=layout)
        how = "B4横・両面印刷（短辺とじ）．印刷した紙を順に重ねて二つ折りにする"
        report = {"output": a.out_pdf, "layout": layout, "font": font_path, "font_size_pt": size,
                  "sections": len(doc["sections"]), "logical_pages": n_pages,
                  "blank_pages": n_pages - len(doc["sections"]), "pdf_pages": sheets,
                  "sections_over_one_page": [], "duplex_ok": True, "print": how}
        if fig_report["figures"]:
            report.update(fig_report)
        report.update(math_report())
        print(json.dumps(report, ensure_ascii=False))
        return

    pages, _ = build(doc, a.out_pdf, font, base_dir, size)
    spans = [i + 1 for i in over if i >= 0]
    report = {"output": a.out_pdf, "layout": layout, "font": font_path, "font_size_pt": size,
              "sections": len(doc["sections"]), "pages": pages,
              "sections_over_one_page": spans, **print_advice(spans)}
    if doc.get("score_table"):
        report["score_table"] = score_report(doc, size, font)
    if fig_report["figures"]:
        report.update(fig_report)
    report.update(math_report())
    print(json.dumps(report, ensure_ascii=False))
    warn_spans(spans, a.size or a.min_size)


if __name__ == "__main__":
    main()
