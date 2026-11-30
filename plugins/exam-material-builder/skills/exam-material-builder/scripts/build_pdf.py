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

# ---- 禁則処理：行頭に来てはいけない文字を追加（全角の，．？！なども含める） ----
_EXTRA_CANNOT_START = "，．、。？！：；）〉》」』】〕］｝〟’”ー～…‥・"
textsplit.ALL_CANNOT_START = textsplit.ALL_CANNOT_START + "".join(
    c for c in _EXTRA_CANNOT_START if c not in textsplit.ALL_CANNOT_START)
rl_paragraph.ALL_CANNOT_START = textsplit.ALL_CANNOT_START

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


def is_mostly_latin(text):
    """日本語の文字を1つも含まない英文かどうか．英文は欧文書体と単語単位の改行で組む．"""
    letters = re.findall(r"[A-Za-z]", text)
    cjk = re.findall(r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]", text)
    return len(letters) > 0 and not cjk


def esc(text):
    """ReportLabのマークアップ用にエスケープし，改行を<br/>に変える．**太字** と __下線__ に対応する．"""
    t = (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"__(.+?)__", r"<u>\1</u>", t)
    return t.replace("\n", "<br/>")


def _plain_to_markup_pos(markup, plain_idx):
    """ReportLabのマークアップ文字列で，plain_idx番目の表示文字が始まる位置を返す．"""
    i, n = 0, 0
    while i < len(markup):
        if markup[i] == "<":
            i = markup.index(">", i) + 1
            continue
        if n == plain_idx:
            return i
        if markup[i] == "&":
            i = markup.index(";", i) + 1
        else:
            i += 1
        n += 1
    return len(markup)


def P(markup, style, width):
    """禁則処理を補強したParagraphを作る．
    ReportLabは行頭禁則文字を1文字しかぶら下げないため，「」．」のように2文字続くと
    行頭に句読点が来る．その場合は手前で改行を入れて組み直す．"""
    for _ in range(8):
        p = Paragraph(markup, style)
        p.wrap(width, 10 ** 6)
        bl = getattr(p, "blPara", None)
        if bl is None or getattr(bl, "kind", 0) != 1:
            return p
        lines = bl.lines
        starts, cum = [], 0
        for ln in lines:
            starts.append(cum)
            cum += sum(len(w.text) for w in ln.words)
        plain = "".join(w.text for ln in lines for w in ln.words)
        bad = None
        for k in range(1, len(lines)):
            if starts[k] < len(plain) and plain[starts[k]] in textsplit.ALL_CANNOT_START \
                    and not getattr(lines[k - 1], "lineBreak", False):
                bad = k
                break
        if bad is None:
            return p
        j = starts[bad] - 1
        while j > starts[bad - 1] + 1 and plain[j] in textsplit.ALL_CANNOT_START:
            j -= 1
        pos = _plain_to_markup_pos(markup, j)
        markup = markup[:pos] + "<br/>" + markup[pos:]
    return Paragraph(markup, style)


class Styles:
    def __init__(self, font, size):
        lead = size * 1.6
        self.size = size

        def st(name, **kw):
            base = dict(fontName=font, fontSize=size, leading=lead, wordWrap="CJK")
            base.update(kw)
            return ParagraphStyle(name, **base)

        self.title = st("title", fontSize=size * 1.5, leading=size * 2.1, alignment=TA_CENTER)
        self.subtitle = st("subtitle", fontSize=size * 1.05, leading=size * 1.6, alignment=TA_CENTER)
        self.heading = st("heading", fontSize=size * 1.2, leading=size * 1.8, spaceAfter=size * 0.4)
        self.body = st("body")
        en = dict(fontName=LATIN_FONT, fontSize=size, wordWrap=None, leading=size * 1.6)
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


def block_flowables(block, s, font, base_dir):
    """1つのブロックをFlowableのリストに変換する．"""
    t = block.get("type", "text")
    gap = Spacer(1, s.size * 0.5)
    out = []
    if t == "text":
        txt = block["text"]
        out.append(P(esc(txt), s.pick("body", txt), FRAME_INNER_W))
    elif t == "note":
        out.append(P(esc(block["text"]), s.note, FRAME_INNER_W))
    elif t == "passage":
        txt = block["text"]
        paras = [p for p in txt.split("\n\n")]
        style = s.pick("body", txt)
        cell_w = FRAME_INNER_W - 2 - s.size * 1.6
        inner = [[P(esc(p), style, cell_w)] for p in paras]
        if block.get("title"):
            inner.insert(0, [Paragraph("<b>" + esc(block["title"]) + "</b>", s.body)])
        tbl = Table(inner, colWidths=[FRAME_INNER_W - 2])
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
        out.append(P(head + esc(txt), s.pick("indent", txt), FRAME_INNER_W))
        for c in block.get("choices", []):
            out.append(P(esc(c), s.pick("choice", c), FRAME_INNER_W))
        if block.get("answer_lines"):
            n = int(block["answer_lines"])
            rows = [[""] for _ in range(n)]
            tbl = Table(rows, colWidths=[FRAME_INNER_W - s.size * 2.2], rowHeights=[s.size * 2.0] * n)
            tbl.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.grey)]))
            tbl.hAlign = "RIGHT"
            out.append(tbl)
    elif t == "table":
        rows = block["rows"]
        ncol = max(len(r) for r in rows)
        widths = block.get("col_widths_ratio")
        if widths:
            total = sum(widths)
            cw = [(FRAME_INNER_W - 2) * w / total for w in widths]
        else:
            cw = [(FRAME_INNER_W - 2) / ncol] * ncol
        data = [[P(esc(c), s.pick("body", str(c)), cw[j] - 12) for j, c in enumerate(r)] for r in rows]
        tbl = Table(data, colWidths=cw, repeatRows=1 if block.get("header", True) else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                 ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if block.get("header", True):
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")))
        tbl.setStyle(TableStyle(style))
        out.append(tbl)
    elif t == "image":
        path = block["path"]
        if not os.path.isabs(path):
            path = os.path.join(base_dir, path)
        w = block.get("width_mm", 80) * mm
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
    groups = [block_flowables(b, s, font, base_dir) for b in sec.get("blocks", [])]
    if groups:
        groups[0] = head + groups[0]
    else:
        groups = [head]
    return groups


def section_flowables(sec, s, font, base_dir):
    out = []
    if sec.get("heading"):
        out.append(Paragraph("<b>" + esc(sec["heading"]) + "</b>", s.heading))
    if sec.get("instruction"):
        out.append(P(esc(sec["instruction"]), s.body, FRAME_INNER_W))
        out.append(Spacer(1, s.size * 0.5))
    for b in sec.get("blocks", []):
        out.extend(block_flowables(b, s, font, base_dir))
    return out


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
    out.append(Spacer(1, s.size))
    return out


def height_of(flowables):
    h = 0.0
    for f in flowables:
        _, fh = f.wrap(FRAME_INNER_W, FRAME_H)
        h += fh + f.getSpaceBefore() + f.getSpaceAfter()
    return h


def fits(doc, size, font, base_dir):
    """各大問が1ページに収まるかを調べ，収まらない大問の番号を返す．"""
    s = Styles(font, size)
    over = []
    for i, sec in enumerate(doc["sections"]):
        fl = section_flowables(sec, s, font, base_dir)
        if i == 0 and doc.get("title_on_first_page", True):
            fl = cover_flowables(doc, s) + fl
        if height_of(fl) > FRAME_H:
            over.append(i)
    return over


def choose_size(doc, font, base_dir, min_size, max_size, fixed=None):
    if fixed:
        return fixed, fits(doc, fixed, font, base_dir)
    # 最小の大きさでも収まらない大問は，どうせページをまたぐので，その大問のために全体を小さくしない
    unavoidable = set(fits(doc, min_size, font, base_dir))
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
    for i, sec in enumerate(doc["sections"]):
        if i > 0 and not flow:
            story.append(PageBreak())
        if i == 0 and doc.get("title_on_first_page", True):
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
    layout = a.layout or doc.get("layout", "a4")
    configure_layout(layout)
    font, font_path = register_font(a.font)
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
        print(json.dumps({"output": a.out_pdf, "layout": layout, "page_break": "none", "font": font_path,
                          "font_size_pt": size, "sections": len(doc["sections"]), "pages": pages,
                          "sections_over_one_page": spans, **print_advice(spans)},
                         ensure_ascii=False))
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
        print(json.dumps(report, ensure_ascii=False))
        return

    pages, _ = build(doc, a.out_pdf, font, base_dir, size)
    spans = [i + 1 for i in over]
    report = {"output": a.out_pdf, "layout": layout, "font": font_path, "font_size_pt": size,
              "sections": len(doc["sections"]), "pages": pages,
              "sections_over_one_page": spans, **print_advice(spans)}
    print(json.dumps(report, ensure_ascii=False))
    warn_spans(spans, a.size or a.min_size)


if __name__ == "__main__":
    main()
