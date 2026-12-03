#!/usr/bin/env python3
"""大学入試センターの「過去３年分の試験問題」ページから，共通テストの問題と正解のPDFをまとめてダウンロードする．

講師のパソコンで実行する（AIのチャットの中では，ネットにつながらないため動かない）．
Python 3 の標準ライブラリだけで動く．

使い方の例:
    python3 download_kyotsu.py --year 8 --subject リーディング
    python3 download_kyotsu.py --year 7 8 --subject 数学Ⅰ，数学Ａ --tuisai
    python3 download_kyotsu.py --list            # 何が取れるかを表示するだけ

保存先: ./kyotsu_pdf/令和8年度_本試験/問題_リーディング.pdf など．
解説は大学入試センターでは公開されていない（公開されているのは問題と正解）．

注意: ダウンロードしたPDFは手元で読むためのもの．問題の複写・配布・問題集への利用（二次利用）には，
大学入試センターへの利用申請が必要（https://www.dnc.ac.jp/about_site.html#mondai）．
"""
import argparse
import os
import re
import sys
import time
import unicodedata
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

INDEX = "https://www.dnc.ac.jp/kyotsu/kakomondai/"
UA = "Mozilla/5.0 (exam-material-builder download_kyotsu.py)"
WAIT = 1.0  # サーバーに負担をかけないよう，1件ごとに待つ秒数


def norm(s):
    return unicodedata.normalize("NFKC", s)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


class Links(HTMLParser):
    """<a> を (文字, href, 列の見出し) で集める．rowspan をたどって，リンクがどの列の見出しの下にあるかを出す．"""

    def __init__(self):
        super().__init__()
        self.out, self.headers = [], []
        self.carry = {}  # 列番号 -> 残りの行数（rowspan）
        self.in_table = self.in_cell = False
        self.row = None
        self.col = -1
        self.cell_text = ""
        self.a_href, self.a_text = None, ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.in_table, self.headers, self.carry = True, [], {}
        elif tag == "tr" and self.in_table:
            self.row, self.col = [], -1
        elif tag in ("td", "th") and self.row is not None:
            self.col += 1
            while self.carry.get(self.col, 0) > 0:  # 上の行から続くセルを飛ばす
                self.col += 1
            rs = int(a.get("rowspan", "1") or 1)
            if rs > 1:
                self.carry[self.col] = rs
            self.in_cell, self.cell_text = True, ""
        elif tag == "a":
            self.a_href, self.a_text = a.get("href"), ""

    def handle_endtag(self, tag):
        if tag == "a" and self.a_href is not None:
            head = ""
            if self.in_cell and 0 <= self.col < len(self.headers):
                head = self.headers[self.col]
            self.out.append((self.a_text.strip(), self.a_href, head))
            self.a_href = None
        elif tag in ("td", "th") and self.row is not None:
            self.row.append(self.cell_text)
            self.in_cell = False
        elif tag == "tr" and self.row is not None:
            if not self.headers:
                self.headers = [norm(t).strip() for t in self.row]
            for k in list(self.carry):  # 1行進んだので rowspan を減らす
                self.carry[k] -= 1
            self.row = None
        elif tag == "table":
            self.in_table = False

    def handle_data(self, data):
        if self.a_href is not None:
            self.a_text += data
        if self.in_cell:
            self.cell_text += data


def links(url):
    p = Links()
    p.feed(get(url).decode("utf-8", "replace"))
    return [(t, urljoin(url, h), head) for t, h, head in p.out if h]


def clean_name(text):
    """「リーディング(PDF)(PDF)(1.4 MB)」→「リーディング」．ファイル名に使えない文字も消す．"""
    t = re.split(r"[(（]PDF[)）]|[(（]mp3[)）]", text, flags=re.I)[0].strip()
    return re.sub(r'[\\/:*?"<>|]', "_", t)


def pages(years, tuisai):
    """目次から，対象の年度・試験の「問題」「正解」ページを探す．"""
    kinds = ["本試験"] + (["追・再試験"] if tuisai else [])
    found = []
    for text, url, _ in links(INDEX):
        m = re.match(r"令和(\d+)年度 (本試験|追・再試験)の(問題|正解)$", norm(text))
        if m and int(m.group(1)) in years and m.group(2) in kinds:
            found.append((int(m.group(1)), m.group(2), m.group(3), url))
    return found


def targets(page_url, kind, subjects, with_cover):
    for text, url, head in links(page_url):
        if "abm.php" not in url or "(PDF)" not in norm(text).upper():
            continue
        if kind == "問題" and "表紙" in head and not with_cover:
            continue
        name = clean_name(text)
        if subjects and not any(norm(s) in norm(name) for s in subjects):
            continue
        prefix = "表紙" if "表紙" in head else kind
        yield f"{prefix}_{name}.pdf", url


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, nargs="+", help="令和の年度（例: 8 → 令和8年度）．省略すると公開中の全年度")
    ap.add_argument("--subject", nargs="+", help="科目名の一部（例: リーディング 数学Ⅰ，数学Ａ）．省略すると全科目")
    ap.add_argument("--tuisai", action="store_true", help="追・再試験も取る")
    ap.add_argument("--cover", action="store_true", help="問題冊子の表紙も取る")
    ap.add_argument("--out", default="kyotsu_pdf", help="保存先フォルダ（既定: kyotsu_pdf）")
    ap.add_argument("--list", action="store_true", help="ダウンロードせず，取れるファイルを表示する")
    a = ap.parse_args()

    years = set(a.year) if a.year else set(range(1, 100))
    found = pages(years, a.tuisai)
    if not found:
        sys.exit("対象のページが見つからなかった．--year を確認して（公開は過去3年分）．")
    total = 0
    for y, exam, kind, url in found:
        time.sleep(WAIT)
        folder = os.path.join(a.out, f"令和{y}年度_{exam.replace('・', '')}")
        for fname, furl in targets(url, kind, a.subject, a.cover):
            path = os.path.join(folder, fname)
            if a.list:
                print(path)
                continue
            if os.path.exists(path):
                print("あり（飛ばす）:", path)
                continue
            os.makedirs(folder, exist_ok=True)
            time.sleep(WAIT)
            data = get(furl)
            if not data.startswith(b"%PDF"):
                print("PDFではなかったので保存しない:", fname, file=sys.stderr)
                continue
            with open(path, "wb") as f:
                f.write(data)
            total += 1
            print("保存:", path)
    if not a.list:
        print(f"完了：{total} 件保存した（{os.path.abspath(a.out)}）")


if __name__ == "__main__":
    main()
