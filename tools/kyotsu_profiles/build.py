"""共通テストの問題・正解PDFから，科目ごと・大問ごとの難易度プロファイルを作る（問題文は保存しない）．

使い方（講師やメンテナンスする人のパソコンで）:
    python3 ../download_kyotsu.py --year 7 8 --out kyotsu_pdf
    python3 build.py kyotsu_pdf out_dir            # 全科目
    python3 build.py kyotsu_pdf out_dir math1a     # 一部の科目だけ
できた out_dir/*.json を skills/exam-material-builder/references/exams/kyotsu/ に置く．
YEARS（令和の年度）は，公開されている新課程の年度に合わせて書き換える．
必要なもの: pdfplumber
"""
import json, re, sys, unicodedata, os
import pdfplumber
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "plugins", "exam-material-builder", "skills", "exam-material-builder", "scripts"))
import difficulty_stats as ds
import seikai

ROOT = None  # main() で引数から入れる
YEARS = [7, 8]
# (ファイル名に使う名前, 表示名, 問題PDF, 正解PDF, 正解表の範囲名, 指標の種類)
SUBJECTS = [
    ("english_reading", "英語（リーディング）", "リーディング", "リーディング", "英語(リーディング)", "en"),
    ("english_listening", "英語（リスニング）", "リスニング", "リスニング", "英語(リスニング)", "en"),
    ("kokugo", "国語", "国語", "国語", "国語", "ja"),
    ("math1a", "数学Ⅰ，数学Ａ", "数学Ⅰ，数学Ａ", "数学Ⅰ，数学Ａ", "数学I,数学A", "math"),
    ("math1", "数学Ⅰ", "数学Ⅰ", "数学Ⅰ", "数学I", "math"),
    ("math2bc", "数学Ⅱ，数学Ｂ，数学Ｃ", "数学Ⅱ，数学Ｂ，数学Ｃ", "数学Ⅱ，数学Ｂ，数学Ｃ", "数学II,数学B,数学C", "math"),
    ("physics_basic", "物理基礎", "物理基礎", "物理基礎／化学基礎／生物基礎／地学基礎", "物理基礎", "general"),
    ("chemistry_basic", "化学基礎", "化学基礎", "物理基礎／化学基礎／生物基礎／地学基礎", "化学基礎", "general"),
    ("biology_basic", "生物基礎", "生物基礎", "物理基礎／化学基礎／生物基礎／地学基礎", "生物基礎", "general"),
    ("earth_science_basic", "地学基礎", "地学基礎", "物理基礎／化学基礎／生物基礎／地学基礎", "地学基礎", "general"),
    ("physics", "物理", "物理", "物理", "物理", "general"),
    ("chemistry", "化学", "化学", "化学", "化学", "general"),
    ("biology", "生物", "生物", "生物", "生物", "general"),
    ("earth_science", "地学", "地学", "地学", "地学", "general"),
    ("geography_sogo_tankyu", "地理総合，地理探究", "地理総合，地理探究", "地理総合，地理探究", "地理総合,地理探究", "general"),
    ("history_sogo_japan", "歴史総合，日本史探究", "歴史総合，日本史探究", "歴史総合，日本史探究", "歴史総合,日本史探究", "general"),
    ("history_sogo_world", "歴史総合，世界史探究", "歴史総合，世界史探究", "歴史総合，世界史探究", "歴史総合,世界史探究", "general"),
    ("kokyo_rinri", "公共，倫理", "公共，倫理", "公共，倫理", "公共,倫理", "general"),
    ("kokyo_seikei", "公共，政治・経済", "公共，政治・経済", "公共，政治・経済", "公共,政治・経済", "general"),
    ("geography_sogo", "地理総合（地理総合／歴史総合／公共）", "地理総合", "地理総合／歴史総合／公共", "地理総合", "general"),
    ("history_sogo", "歴史総合（地理総合／歴史総合／公共）", "歴史総合", "地理総合／歴史総合／公共", "歴史総合", "general"),
    ("kokyo", "公共（地理総合／歴史総合／公共）", "公共", "地理総合／歴史総合／公共", "公共", "general"),
    ("joho1", "情報Ⅰ", "情報Ⅰ", "情報Ⅰ", "情報I", "general"),
]

def N(s):
    # 丸数字（選択肢の記号）はNFKCで「1」になるので，そのまま残す
    return "".join(c if "\u2460" <= c <= "\u2473" or c == "\u24ea" else unicodedata.normalize("NFKC", c) for c in (s or ""))

def vertical_text(page):
    """縦書きのページ：文字を右の列から順に，上から下へ並べる（小さいルビは除く）．"""
    chars = [c for c in page.chars if c["size"] >= 8.5 and c["text"].strip()]
    chars.sort(key=lambda c: (-round(c["x0"] / 4), c["top"]))
    cols, cur, last = [], [], None
    for c in chars:
        key = round(c["x0"] / 4)
        if last is not None and key != last:
            cols.append("".join(cur)); cur = []
        cur.append(c["text"]); last = key
    if cur:
        cols.append("".join(cur))
    return "\n".join(cols)

def page_texts(pdf, vertical):
    """ページごとの文字と，字形番号（(cid:N)）の数．字形番号は丸数字のことが多いので①に置き換える（縦書きは消す）．"""
    out, cids = [], []
    for pg in pdf.pages:
        t = vertical_text(pg) if vertical else (pg.extract_text() or "")
        cids.append(len(re.findall(r"\(cid:\d+\)", t)))
        if vertical:  # 行頭の小さい字形番号は選択肢の丸数字（①…）．選択肢を取り出すために残す
            t = re.sub(r"(?m)^\(cid:(?:[1-9]|1\d|20)\)", "①", t)
        t = N(re.sub(r"\(cid:\d+\)", "" if vertical else "①", t))
        out.append(t)
    return out, cids

def headings(pdf, texts=()):
    found = {}
    for i, t in enumerate(texts):  # 見出しが小さい文字や1行だけで取れるとき
        for m in re.findall(r"(?m)^\s*第(\d+)問\s*$", t):
            found.setdefault(int(m), i)
    for i, pg in enumerate(pdf.pages):
        big = [c for c in pg.chars if c["size"] >= 12.5]
        for key in (lambda c: (round(c["top"]), c["x0"]), lambda c: (-round(c["x0"]), c["top"])):
            s = "".join(N(c["text"]) for c in sorted(big, key=key))
            for m in re.findall(r"第(\d+)問", s):
                found.setdefault(int(m), i)
    return found

def qnums(text):
    return [int(x) for x in re.findall(r"(?m)^\s*問\s*(\d+)", text)]

def split_sections(pdf, texts, n_sections):
    """大問ごとのページ範囲．見出しが取れない大問は，設問番号が戻ったページから始める．"""
    h = headings(pdf, texts)
    starts = {}
    for k in range(1, n_sections + 1):
        if k in h:
            starts[k] = h[k]
            continue
        prev = starts.get(k - 1, 0)
        last_q, last_text = 0, prev
        for i in range(prev + 1, len(texts)):
            if nxt := h.get(k + 1):
                if i >= nxt:
                    break
            q = qnums(texts[i])
            if len(texts[i].strip()) >= 30:
                if q and q[0] < last_q:
                    starts[k] = last_text + 1
                    break
                last_text = i
            if q:
                last_q = max(q)
        else:
            pass
        starts.setdefault(k, None)
    ranges, notes = {}, []
    ks = sorted(k for k in starts if starts[k] is not None)
    for idx, k in enumerate(ks):
        end = starts[ks[idx + 1]] if idx + 1 < len(ks) else len(texts)
        ranges[k] = list(range(starts[k], end))
        if k not in h:
            notes.append(f"第{k}問の見出しが文字として取れず，設問番号から始まりのページを推定した")
    for k in range(1, n_sections + 1):
        if starts.get(k) is None:
            notes.append(f"第{k}問の範囲を特定できなかった")
    return ranges, notes

QLINE = re.compile(r"^\s*(問\s*\d+|\(\d+\))")
CHOICE = re.compile(r"^\s*[\u2460-\u2473\u24ea]\s*")  # 本番の選択肢は丸数字（「1.」は本文の箇条書きに多い）

def classify(text):
    """行を本文・設問・選択肢に分ける（設問は「問N」「(N)」で始まる行から，選択肢が出るまで）．"""
    passage, qs, choices = [], [], []
    mode = "p"
    for line in text.splitlines():
        s = line.strip()
        if not s or re.fullmatch(r"[-–—\d\s]+", s):
            continue
        if QLINE.match(s):
            qs.append(s); mode = "q"
        elif CHOICE.match(s):
            choices.append(CHOICE.sub("", s).strip()); mode = "c"
        elif mode == "q":
            qs[-1] += s
        elif mode == "c" and (s[0].islower() or not re.search(r"[.?!。」\"”)）]$", choices[-1])):
            choices[-1] += " " + s  # 折り返した選択肢の続き
        else:
            passage.append(s); mode = "p"
    return {"passage": "\n".join(passage), "questions": qs, "choices": choices, "solutions": [], "figures": None}

JUNK = re.compile(r"[―\-–—\d\s]+")
EXPLICIT = re.compile(r"解答番号は\s*([0-9\s・，、,〜～\-]+)")
FOOTER = re.compile(r"―\s*\d+\s*―.*")  # ページ番号の行（「― 14 ― (2107―14)」）
END = re.compile(r"[.?!。︒」\"”)）]$")


KANA = re.compile(r"[ア-ン]")


def kana_tokens(seg, order):
    """設問文の中の解答記号（前後にカタカナが続かない1文字）．「ウ 〜 カ」は正解表の並びで間を埋める．"""
    out = []
    for m in re.finditer(r"(?<![ァ-ヶー])([ア-ン])(?![ァ-ヶー])(?:\s*[〜～]\s*([ア-ン])(?![ァ-ヶー]))?", seg):
        a, b = m.group(1), m.group(2)
        if b and a in order and b in order:
            out += order[order.index(a):order.index(b) + 1]
        else:
            out.append(a)
    return out


def choice_sets(text, keys, base):
    """選択肢のまとまり（丸数字の行が続くところ）を取り出し，正解表の解答番号と突き合わせる．
    まとまりの直前の設問（前のまとまりとの間の，最後の「問N」の行から後ろ）に出てくる数のうち，
    まだ当てていない解答番号を順に当てる（本文の空欄の番号は使わない）．
    丸数字は字形番号で区別できないので，選択肢の記号は並び順（base は最初の記号の数：⓪なら0）とする．
    （まとまりのリスト，正解を当てられた解答の割合）を返す．"""
    answers = []  # [(解答番号（数）か解答記号（ア…）, 正解の記号の集合)]
    for ano, corr in keys:
        corr = re.sub(r"[(（].*?[)）]", "", corr)  # 「(解答の順序は問わない)」を除く
        kana = KANA.findall(ano)
        if kana:  # 数学・情報のような解答記号（「ウ,エ,オ」「4,8,1」）
            cs = [x for x in re.split(r"[,，、]", corr) if x]
            for i, a in enumerate(kana):
                answers.append((a, ds.answer_labels(cs[i] if len(cs) == len(kana) else corr)))
            continue
        nums = [int(x) for x in re.findall(r"\d+", ano)]
        if len(nums) == 2 and "-" in ano:
            nums = list(range(nums[0], nums[1] + 1))
        for n in nums:
            answers.append((n, ds.answer_labels(corr)))
    sets, pre, cur, prev = [], [], None, None
    for line in text.splitlines():
        s = line.strip()
        if not s or FOOTER.fullmatch(s):
            continue
        if JUNK.fullmatch(s):  # 数だけの行（解答番号のことがある）．折り返した選択肢の続きは切らない
            pre.append(s)
            continue
        if CHOICE.match(s) and not re.sub(r"[\u2460-\u2473\u24ea\s]", "", s):
            continue  # 「① ①」だけの行（絵の選択肢の記号など）は飛ばす
        if CHOICE.match(s):
            if prev != "c":
                cur = {"items": [], "pre": "\n".join(pre), "correct": None}
                sets.append(cur)
                pre = []
            cur["items"].append(CHOICE.sub("", s).strip())
            prev = "c"
        elif prev == "c" and not QLINE.match(s) and not END.search(cur["items"][-1]):
            cur["items"][-1] += s  # 折り返した選択肢の続き
        else:
            pre.append(s)
            prev = "p"
    # 「解答番号は 7」と書いてある科目は，その数だけを使う（行番号などの数と混ざらないように）．
    # 国語のように大問ごとに1から数え直していれば，正解表の番号に合うようずらす
    explicit = lambda txt: [int(x) for m in EXPLICIT.findall(txt) for x in re.findall(r"\d+", m)]
    found = explicit(text)
    shift = 0
    if found and answers and not set(found) & {a for a, _ in answers}:
        shift = answers[0][0] - min(found)
    ptr, hit, used = 0, 0, 0
    one_to_one = len(sets) == len(answers)  # まとまりと解答が同じ数なら，順に1対1で当てる
    for st in sets:
        labels = set()
        pre = st.pop("pre")
        if one_to_one:
            labels, ptr, used = answers[ptr][1], ptr + 1, used + 1
        else:
            lines = pre.splitlines()
            start = max([i for i, x in enumerate(lines) if QLINE.match(x)] or [0])
            seg = "\n".join(lines[start:])
            if answers and isinstance(answers[0][0], str):
                toks = kana_tokens(seg, [a for a, _ in answers])
            else:
                toks = [x + shift for x in explicit(seg)] if found else [int(x) for x in re.findall(r"\d+", seg)]
            for tok in toks:
                j = next((j for j in range(ptr, len(answers)) if answers[j][0] == tok), None)
                if j is not None:
                    labels |= answers[j][1]
                    ptr, used = j + 1, used + 1
        idx = {int(x) - base for x in labels if x.isdigit()}
        if idx and all(0 <= i < len(st["items"]) for i in idx):
            st["correct"] = idx
            hit += 1
    return sets, (used / len(answers) if answers else 0.0)


def script_sections(path):
    """リスニングのスクリプトPDF：表のセルを大問ごとに集め，英語の読み上げ部分と読み上げ回数を返す．"""
    secs, cur = {}, None
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            for t in pg.extract_tables():
                for row in t:
                    for cell in row:
                        c = N(cell)
                        if not c.strip():
                            continue
                        m = re.match(r"\s*第(\d+)問", c)
                        if m:
                            cur = int(m.group(1))
                            secs.setdefault(cur, {"en": [], "times": None})
                            mt = re.search(r"音声は(\d+)回", c)
                            if mt and secs[cur]["times"] is None:
                                secs[cur]["times"] = int(mt.group(1))
                            continue
                        if cur is None:
                            continue
                        for line in c.splitlines():
                            if re.search(r"[ぁ-んァ-ン一-龥]", line) or re.match(r"\s*Questions? No\.", line):
                                continue
                            line = re.sub(r"^\s*[A-Z][a-z]*\s*:\s*", "", line)  # 話者名（M:，Jane: など）
                            if re.search(r"[A-Za-z]", line):
                                secs[cur]["en"].append(line.strip())
    return secs

def build():
    result = {}
    for slug, label, mondai, seikai_file, sname, kind in SUBJECTS:
        per = {"label": label, "metric_subject": kind, "years": {}, "notes": []}
        for y in YEARS:
            d = os.path.join(ROOT, f"令和{y}年度_本試験")
            ans = seikai.parse(os.path.join(d, f"正解_{seikai_file}.pdf"))
            key = next((k for k in ans if re.sub(r"^[A-Z]", "", k) == sname), None)
            if key is None:
                per["notes"].append(f"令和{y}年度：正解表の「{sname}」が見つからない（{list(ans)}）")
                continue
            secs = ans[key]["sections"]
            with pdfplumber.open(os.path.join(d, f"問題_{mondai}.pdf")) as pdf:
                texts, cids = page_texts(pdf, vertical=(kind == "ja"))
                ranges, notes = split_sections(pdf, texts, len(secs))
            per["notes"] += [f"令和{y}年度：{n}" for n in notes]
            script = script_sections(os.path.join(d, "問題_スクリプト.pdf")) if slug == "english_listening" else None
            ydata = {"full_marks": ans[key]["full"], "sections": {}}
            for i, s in enumerate(secs, 1):
                pages = ranges.get(i, [])
                body = "\n".join(texts[p] for p in pages)
                dd = classify(body)
                base = 0 if any(c.strip() in ("0", "⓪") for x in secs for _, c in x["keys"]) else 1
                if kind == "ja":  # 縦書き：最初の「問1」より前を本文にし，その後ろから選択肢を取る
                    lines = body.splitlines()
                    cut = next((j for j, l in enumerate(lines) if re.match(r"\s*問\s*1(?!\d)", l)), len(lines))
                    sets, rate = choice_sets("\n".join(lines[cut:]), s["keys"], base)
                    dd = {"passage": "\n".join(lines[:cut]), "questions": [l for l in lines[cut:] if QLINE.match(l)],
                          "choices": [x for st in sets for x in st["items"]], "solutions": [], "figures": None}
                else:
                    sets, rate = choice_sets(body, s["keys"], base)
                dd["choice_sets"] = sets
                cid_n = sum(cids[p] for p in pages)
                extra = {}
                if script is not None and i in script:
                    dd["passage"] = "\n".join(script[i]["en"])  # 聞き取る英語はスクリプトで測る
                    if script[i]["times"]:
                        extra["読み上げ回数"] = script[i]["times"]
                m, k = ds.metrics(kind, dd)
                nq_text = max(1, len(dd["questions"]))
                if "設問1つあたりの数値の数" in m and s["questions"]:
                    m["設問1つあたりの数値の数"] = round(m["設問1つあたりの数値の数"] * nq_text / s["questions"], 2)
                if kind != "math":  # 設問数は正解表の数を使う（文字の取り出しより確か）
                    m["設問数"] = float(s["questions"]); k["設問数"] = "volume"
                    if "設問1つあたりの本文の語数" in m and s["questions"]:
                        m["設問1つあたりの本文の語数"] = round(m["本文の語数"] / s["questions"], 2)
                if kind == "ja" and not dd["choices"]:
                    m.pop("選択肢の平均字数", None)
                if kind == "math":  # 数字や記号が字形番号になっていて，式の複雑さと小問の区切りは測れない
                    for x in ("小問の数", "小問1つあたりの式の複雑さ"):
                        m.pop(x, None)
                if kind == "general" and cid_n > 30:  # 数字が字形番号になっていて数えられない
                    m.pop("設問1つあたりの数値の数", None)
                    m.pop("図表の数", None)
                omitted = [p + 1 for p in pages if len(texts[p].strip()) < 30]
                ydata["sections"][s["name"]] = {
                    "structure": {"配点": s["points"], "設問数": s["questions"], "解答数": s["answers"],
                                  "全部正解で得点の解答": s["all_or_nothing"], **extra},
                    "pages": [p + 1 for p in pages], "blank_or_omitted_pages": omitted,
                    "answer_match_rate": round(rate, 2),
                    "metrics": m, "kinds": k}
            tot = sum(s["points"] for s in secs)
            if tot != ans[key]["full"]:
                per["notes"].append(f"令和{y}年度：大問の配点の合計（{tot}点）が満点（{ans[key]['full']}点）と違う＝選択問題がある")
            per["years"][f"令和{y}年度"] = ydata
        result[slug] = per
        print(slug, {y: {n: (v["structure"]["配点"], len(v["pages"]), v["blank_or_omitted_pages"]) for n, v in yd["sections"].items()} for y, yd in per["years"].items()}, per["notes"], file=sys.stderr)
    return result

def aggregate(raw):
    """年度ごとの値を，difficulty_stats.py の compare で使えるプロファイルの形にまとめる．"""
    out = {}
    for slug, per in raw.items():
        years = list(per["years"])
        names = []
        for y in years:
            names += [n for n in per["years"][y]["sections"] if n not in names]
        secs = {}
        for n in sorted(names, key=lambda s: int(re.sub(r"\D", "", s))):
            got = [per["years"][y]["sections"][n] for y in years if n in per["years"][y]["sections"]]
            metrics = {}
            for name in got[0]["metrics"]:
                vs = [g["metrics"].get(name) for g in got]
                if None in vs or (name == "選択肢の平均語数" and 0 in vs):
                    continue  # どこかの年で測れなかった指標は載せない
                metrics[name] = {"kind": got[0]["kinds"][name], "min": min(vs), "max": max(vs),
                                 "mean": ds.avg(vs), "values": vs}
            structure = {k: [g["structure"].get(k) for g in got] for k in got[0]["structure"]}
            # 選択肢と正解表の解答を突き合わせられた割合（正答・誤答の重なりはこの解答だけで測った）
            structure["選択肢と正解を突き合わせた割合"] = [g.get("answer_match_rate") for g in got]
            secs[n] = {"subject": per["metric_subject"], "years": [y for y in years if n in per["years"][y]["sections"]],
                       "structure": structure, "metrics": metrics,
                       "pages_without_text": [len(g["blank_or_omitted_pages"]) for g in got]}
        out[slug] = {"exam": "大学入学共通テスト（本試験）", "subject_name": per["label"],
                     "metric_subject": per["metric_subject"], "years": years,
                     "full_marks": [per["years"][y]["full_marks"] for y in years],
                     "source": "大学入試センター「過去３年分の試験問題」 https://www.dnc.ac.jp/kyotsu/kakomondai/ （問題と正解のPDFから数値だけを取り出した）",
                     "notes": per["notes"], "sections": secs}
    return out

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    ROOT, out_dir, only = sys.argv[1], sys.argv[2], sys.argv[3:]
    if only:
        SUBJECTS[:] = [s for s in SUBJECTS if s[0] in only]
    os.makedirs(out_dir, exist_ok=True)
    for slug, prof in aggregate(build()).items():
        with open(os.path.join(out_dir, f"{slug}.json"), "w", encoding="utf-8") as f:
            json.dump(prof, f, ensure_ascii=False, indent=2)
            f.write("\n")
