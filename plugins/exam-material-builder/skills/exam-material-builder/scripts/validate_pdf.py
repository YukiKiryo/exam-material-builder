#!/usr/bin/env python3
"""生成したPDFを機械的に検証し，目視確認用の画像を作る．

使い方:
    python validate_pdf.py 問題.pdf [--expect-pages 5] [--expect-text 大問1 --expect-text 大問2]
                           [--render-dir check_images]

調べること:
  * ページ数（--expect-pages を指定したとき）
  * 各ページに文字があるか，期待する文字列（見出しなど）が含まれるか
  * 文字がページの端に近すぎないか（はみ出しの疑い）
  * 本文の文字の大きさが全ページで共通か（1ページ目の解答・配点表は除く）
  * 行頭に句読点・閉じ括弧が来ていないか（禁則．数式などの画像の直後の文字は行頭とみなさない）
  * 数式などの画像がページの端からはみ出していないか
  * 文字化け（U+FFFD）がないか
  * 横長のページ（B4冊子）は左右の2面に分けて，それぞれ同じことを調べる
  * --render-dir を指定すると，各ページのPNGと一覧画像（contact_sheet.png）を書き出す

終了コード: すべて合格なら0，不合格があれば1．
必要なライブラリ: pdfplumber．画像化は pypdfium2 または pdftoppm（どちらかがあればよい）．
"""
import argparse
import collections
import json
import os
import shutil
import subprocess
import sys

import pdfplumber

FOOTER_ZONE_PT = 45  # 下端からこの範囲はページ番号・フッター
CANNOT_START = set("，．、。,.?!？！：；:;）)」』】〕］]｝}〉》〟’”ー～…‥・")


def render_pages(pdf_path, out_dir, dpi=80):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(pdf_path)
        for i in range(len(pdf)):
            img = pdf[i].render(scale=dpi / 72).to_pil()
            p = os.path.join(out_dir, f"page_{i + 1:02d}.png")
            img.save(p)
            paths.append(p)
    except ImportError:
        if not shutil.which("pdftoppm"):
            print("[warn] pypdfium2もpdftoppmもないため画像化をスキップした．PDFを直接開いて目視すること．",
                  file=sys.stderr)
            return []
        subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf_path, os.path.join(out_dir, "page")],
                       check=True)
        paths = sorted(os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.startswith("page"))
    try:
        from PIL import Image
        imgs = [Image.open(p) for p in paths]
        if imgs:
            cols = min(4, len(imgs))
            rows = (len(imgs) + cols - 1) // cols
            w, h = imgs[0].size
            sheet = Image.new("RGB", (cols * w, rows * h), "white")
            for k, im in enumerate(imgs):
                sheet.paste(im, ((k % cols) * w, (k // cols) * h))
            sheet.save(os.path.join(out_dir, "contact_sheet.png"))
    except ImportError:
        pass
    return paths


def main():
    ap = argparse.ArgumentParser(description="教材PDFの検証")
    ap.add_argument("pdf")
    ap.add_argument("--expect-pages", type=int)
    ap.add_argument("--expect-text", action="append", default=[])
    ap.add_argument("--edge-pt", type=float, default=20.0, help="端からこの距離(pt)以内の文字を警告する")
    ap.add_argument("--render-dir")
    a = ap.parse_args()

    problems, notes = [], []
    with pdfplumber.open(a.pdf) as pdf:
        n = len(pdf.pages)
        all_text = first_text = ""
        page_main_sizes = []
        for i, page in enumerate(pdf.pages, 1):
            # 横長のページ（B4横に2面）は左右に分けて調べる
            if page.width > page.height:
                half = page.width / 2
                regions = [("左", page.crop((0, 0, half, page.height)), 0, half),
                           ("右", page.crop((half, 0, page.width, page.height)), half, page.width)]
            else:
                regions = [("", page, 0, page.width)]
            page_sizes = collections.Counter()
            for side, reg, x0, x1 in regions:
                where = f"p{i}{side}"
                text = reg.extract_text() or ""
                all_text += text + "\n"
                if i == 1:
                    first_text += text
                if not text.strip() and not side:
                    problems.append(f"{where}: 文字が抽出できない（空ページかフォント不具合）")
                if "\ufffd" in text:
                    problems.append(f"{where}: 文字化け（U+FFFD）がある")
                edge = [c for c in reg.chars if c["x0"] < x0 + a.edge_pt or c["x1"] > x1 - a.edge_pt
                        or c["top"] < a.edge_pt or c["bottom"] > page.height - a.edge_pt]
                if edge:
                    problems.append(f"{where}: 端から{a.edge_pt}pt以内に文字が{len(edge)}個ある（はみ出しの疑い）："
                                    + "".join(c["text"] for c in edge[:20]))
                # ページ番号・フッター（下端から45pt以内）は本文の大きさに数えない
                page_sizes.update(round(c["size"], 1) for c in reg.chars
                                  if c["text"].strip() and c["bottom"] < page.height - FOOTER_ZONE_PT)
                # 数式などの画像（Typstで組んだもの）：はみ出しを調べ，行頭禁則の判定にも使う
                imgs = [im for im in reg.images if im["width"] < (x1 - x0) * 0.9 and im["height"] < 120]
                over = [im for im in imgs if im["x0"] < x0 + a.edge_pt or im["x1"] > x1 - a.edge_pt]
                if over:
                    problems.append(f"{where}: 端から{a.edge_pt}pt以内に数式などの画像が{len(over)}個ある（はみ出しの疑い）")
                for line in reg.extract_text_lines():
                    t = line["text"].lstrip()
                    first = next((c for c in line.get("chars", []) if c["text"].strip()), None)
                    # 行の最初の文字の左に，同じ行の画像（数式・解答の枠）があれば，その文字は行頭ではない
                    if first and any(im["x1"] <= first["x0"] + 1 and im["top"] < first["bottom"]
                                     and im["bottom"] > first["top"] for im in imgs):
                        continue
                    if t and t[0] in CANNOT_START:
                        problems.append(f"{where}: 行頭に「{t[0]}」がある：{t[:30]}")
            if page_sizes:
                page_main_sizes.append(page_sizes.most_common(1)[0][0])
    if a.expect_pages is not None and n != a.expect_pages:
        problems.append(f"ページ数が{n}（期待値{a.expect_pages}）")
    for s in a.expect_text:
        if s not in all_text:
            problems.append(f"期待する文字列が見つからない：{s}")
    # 解答・配点表（1ページ目）は，1ページに収めるため表の文字だけを小さくすることがあるので比べない
    sizes = page_main_sizes
    if n > 1 and len(page_main_sizes) == n and "正否" in first_text and "配点" in first_text:
        sizes = page_main_sizes[1:]
        notes.append("1ページ目の解答・配点表は，文字の大きさの統一を調べる対象から外した")
    if len(set(sizes)) > 1:
        problems.append(f"本文の文字の大きさがページによって違う：{page_main_sizes}")

    images = render_pages(a.pdf, a.render_dir) if a.render_dir else []
    if a.render_dir and images:
        notes.append(f"目視用画像：{a.render_dir}/contact_sheet.png ほか{len(images)}枚")

    result = {"pdf": a.pdf, "pages": n, "main_font_size_by_page": page_main_sizes,
              "status": "PASS" if not problems else "FAIL", "problems": problems, "notes": notes}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
