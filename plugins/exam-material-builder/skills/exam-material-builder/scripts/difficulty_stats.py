#!/usr/bin/env python3
"""本番の問題と作った問題の難易度を，同じ指標で数値にして比べる．

使い方:
    # 1. 公開されている問題PDFから文字を取り出す（ページごとに区切って出す）
    python difficulty_stats.py extract 過去問.pdf --out 過去問.txt [--pages 3-10]

    # 2. 取り出した文字から対象の大問を1つずつテキストファイルに切り出し（書式は下），
    #    何年分かをまとめて「難易度プロファイル」にする
    python difficulty_stats.py profile --subject en --out profile_大問3.json 2024_大問3.txt 2025_大問3.txt

    # 3. 作った問題（問題JSON）をプロファイルと比べる
    python difficulty_stats.py compare --profile profile_大問3.json --target same 問題.json \
        [--section 1] [--answers 解答.json]

    # 同梱の試験プロファイル（references/exams/）を使うときは，比べる本番の大問を指定する
    python difficulty_stats.py compare --profile ../references/exams/kyotsu/english_reading.json \
        --exam-section 第6問 問題.json --section 1

科目（--subject）:
    en      英語・外国語（欧文）  ：語数，文の長さ，3音節以上の語の割合，読みやすさの学年（FK），設問数など
    ja      国語                  ：字数，文の長さ，漢字の割合，記述の字数，設問数など
    math    数学                  ：小問の数，問題文の字数，式の複雑さ，解答の段数
    general 理科・社会など        ：問題文の字数，設問数，図表の数，数値の数，解答の段数

切り出したテキストファイルの書式（本番の大問1つ分）:
    #本文
    （長文・資料・問題の前置きなど）
    #設問
    問1 ……          ← 設問は「問1」「(1)」「（1）」「Q1」で始まる行
    1. ……           ← 選択肢は「1.」「①」「ア．」「(a)」などで始まる行
    #解答
    （数学・理科などの解答の手順．1行に1段ずつ書く．設問ごとに「問1」などの行で区切る）
  「#本文」などの見出しがなければ，全体を本文として数える．

指標の種類:
  * 分量の指標（語数・字数・設問数など）：出題仕様書の分量どおりかを見る．--target でずらさない．
  * 難しさの指標（文の長さ・難しい語の割合・式の複雑さ・解答の段数など）：
    --target same は本番の範囲，easier は範囲を下に，harder は上にずらして比べる（既定10%）．
範囲は，プロファイルにした本番の値の最小〜最大を，さらに --tolerance（既定10%）だけ広げたもの．

compare の結果は "status" が PASS／FAIL．外れた指標は "high"（大きすぎ）か "low"（小さすぎ）になる．
終了コード: すべて範囲内なら0，外れがあれば1．
"""
import argparse
import json
import re
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))

# ---------------------------------------------------------------- 文字列の取り出し

Q_RE = re.compile(r"^\s*(問\s*[0-9０-９]+|[(（][0-9０-９]+[)）]|Q\s*[0-9]+)")
CHOICE_RE = re.compile(r"^\s*([①-⑳]|[ア-オ][．.)）]|[(（]?[a-dA-D][)）.．]|[0-9０-９]{1,2}[．.)）])")


def parse_reference(text):
    """切り出したテキスト（本番の大問1つ分）を，本文・設問・選択肢・解答に分ける．"""
    parts = {"本文": [], "設問": [], "解答": []}
    cur = "本文"
    for line in text.splitlines():
        m = re.match(r"^\s*#\s*(本文|設問|解答)\s*$", line)
        if m:
            cur = m.group(1)
            continue
        parts[cur].append(line)
    questions, choices = [], []
    for line in parts["設問"]:
        if not line.strip():
            continue
        if Q_RE.match(line):
            questions.append(line.strip())
        elif CHOICE_RE.match(line):
            choices.append(CHOICE_RE.sub("", line).strip())
        elif questions:
            questions[-1] += line.strip()
    solutions = _split_solutions(parts["解答"])
    return {"passage": "\n".join(parts["本文"]).strip(), "questions": questions,
            "choices": choices, "solutions": solutions, "figures": None}


def _split_solutions(lines):
    """解答の行を設問ごとに分け，各設問の段数（空行でない行の数）を返す．"""
    sols, cur = [], None
    for line in lines:
        if not line.strip():
            continue
        if Q_RE.match(line):
            cur = []
            sols.append(cur)
            rest = Q_RE.sub("", line).strip()
            if rest:
                cur.append(rest)
            continue
        if cur is None:
            cur = []
            sols.append(cur)
        cur.append(line.strip())
    return [len(s) for s in sols if s]


def parse_problem_section(sec, ans_sec=None):
    """問題JSONの大問1つを，本文・設問・選択肢・解答（解答JSONがあれば）に分ける．"""
    passage, questions, choices, choice_blocks, figures = [], [], [], [], 0
    blocks = []
    for b in sec.get("blocks", []):  # 枠（passage）の中の表・図・文章も本文として数える
        blocks += [b] + (b.get("blocks", []) if b.get("type") == "passage" else [])
    for b in blocks:
        t = b.get("type", "text")
        if t in ("passage", "text"):
            passage.append(str(b.get("text", "")))
        elif t == "question":
            questions.append(str(b.get("text", "")))
            choices += [CHOICE_RE.sub("", str(c)).strip() for c in b.get("choices", [])]
        elif t == "choices":  # 解答群．本番の書き起こしでは問題文に含まれるので，数学などでは問題文として数える
            choice_blocks += [str(c) for c in b.get("items", [])]
        elif t in ("table", "image", "figure"):
            figures += 1
    if sec.get("instruction"):
        passage.insert(0, str(sec["instruction"]))
    solutions = []
    if ans_sec:
        for b in ans_sec.get("blocks", []):
            if b.get("type") == "answer":
                solutions.append(len([x for x in str(b.get("text", "")).splitlines() if x.strip()]))
    return {"passage": "\n".join(passage).strip(), "questions": questions, "choices": choices,
            "choice_blocks": choice_blocks, "solutions": solutions, "figures": figures}


# ---------------------------------------------------------------- 指標

EN_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
JA_SENT_END = re.compile(r"[。．！？!?]+")
KANJI = re.compile(r"[一-鿿々]")
JA_CHAR = re.compile(r"[぀-ヿ一-鿿々ー]")


def syllables(word):
    """英単語の音節数の目安（母音のまとまりを数える簡易法）．"""
    w = word.lower()
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w) if len(w) > 3 else w
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def en_sentences(text):
    t = re.sub(r"\b(Mr|Mrs|Ms|Dr|St|vs|etc|e\.g|i\.e)\.", r"\1", text)
    return [s for s in re.split(r"(?<=[.!?])[\"”’)]*\s+", t) if EN_WORD.search(s)]


KANJI_DIGIT = {c: i for i, c in enumerate("〇一二三四五六七八九")}


def ja_number(s):
    """「40」「４０」「四十」「百二十」などを数にする．"""
    s = s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    if s.isdigit():
        return int(s)
    total, cur = 0, 0
    for ch in s:
        if ch in KANJI_DIGIT:
            cur = KANJI_DIGIT[ch]
        elif ch in "十百千":
            unit = {"十": 10, "百": 100, "千": 1000}[ch]
            total += (cur or 1) * unit
            cur = 0
    return total + cur


def avg(xs):
    return round(sum(xs) / len(xs), 2) if xs else 0.0


def metrics(subject, d):
    """（指標名 → 値）と（指標名 → 種類 volume／difficulty）を返す．"""
    p, qs, ch, sols = d["passage"], d["questions"], d["choices"], d["solutions"]
    nq = max(1, len(qs))
    m, kind = {}, {}

    def put(name, value, k):
        m[name] = round(float(value), 2)
        kind[name] = k

    if subject == "en":
        words = EN_WORD.findall(p)
        sents = en_sentences(p)
        n = max(1, len(words))
        poly = sum(1 for w in words if syllables(w) >= 3)
        syl = sum(syllables(w) for w in words)
        wps = len(words) / max(1, len(sents))
        put("本文の語数", len(words), "volume")
        put("設問数", len(qs), "volume")
        put("設問1つあたりの本文の語数", len(words) / nq, "volume")
        put("1文の平均語数", wps, "difficulty")
        put("3音節以上の語の割合（%）", 100 * poly / n, "difficulty")
        put("読みやすさの学年（FK）", 0.39 * wps + 11.8 * syl / n - 15.59, "difficulty")
        put("選択肢の平均語数", avg([len(EN_WORD.findall(c)) for c in ch]), "difficulty")
    elif subject == "ja":
        chars = JA_CHAR.findall(p)
        sents = [s for s in JA_SENT_END.split(p) if JA_CHAR.search(s)]
        limits = [ja_number(x) for q in qs for x in re.findall(r"([0-9０-９〇一二三四五六七八九十百千]+)\s*字", q)]
        put("本文の字数", len(chars), "volume")
        put("設問数", len(qs), "volume")
        put("1文の平均字数", len(chars) / max(1, len(sents)), "difficulty")
        put("漢字の割合（%）", 100 * len(KANJI.findall(p)) / max(1, len(chars)), "difficulty")
        put("記述の字数（合計）", sum(limits), "volume")
        put("選択肢の平均字数", avg([len(JA_CHAR.findall(c)) for c in ch]), "difficulty")
    elif subject in ("math", "general"):
        stem = p + "\n" + "\n".join(qs) + "\n" + "\n".join(d.get("choice_blocks", []))
        stem_chars = len(re.sub(r"\s", "", stem))
        put("小問の数" if subject == "math" else "設問数", len(qs), "volume")
        put("問題文の字数", stem_chars, "volume")
        if subject == "math":
            # $…$ の外に残ったLaTeXの命令（\dfrac，\sqrt など）も数える
            ops = len(re.findall(r"√|∫|Σ|∑|lim|log|sin|cos|tan|π|[²³⁴ⁿ]|\^|/|／|分の|≦|≧|≤|≥"
                                 r"|\\[dt]?frac|\\sqrt|\\int(?![a-z])|\\sum|\\pi(?![a-z])"
                                 r"|\\[lg]eq?q?(?![a-z])", stem))
            bignum = len(re.findall(r"\d{3,}", stem))
            put("小問1つあたりの式の複雑さ", (ops + bignum) / nq, "difficulty")
        else:
            nums = len(re.findall(r"\d+(?:\.\d+)?", stem))
            figs = d["figures"]
            if figs is None:
                figs = len(set(re.findall(r"[図表]\s*[0-9０-９]+", stem)))
            put("図表の数", figs, "volume")
            put("設問1つあたりの数値の数", nums / nq, "difficulty")
        if sols:
            put("解答の平均段数", avg(sols), "difficulty")
    else:
        sys.exit(f"[error] 未対応の科目：{subject}（en，ja，math，general のどれか）")
    return m, kind


# ---------------------------------------------------------------- コマンド

def cmd_extract(a):
    import pdfplumber
    first, last = None, None
    if a.pages:
        mm = re.match(r"^(\d+)(?:-(\d+))?$", a.pages)
        if not mm:
            sys.exit("[error] --pages は 3 や 3-10 の形で書く")
        first, last = int(mm.group(1)), int(mm.group(2) or mm.group(1))
    out, thin = [], []
    with pdfplumber.open(a.pdf) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            if first and not (first <= i <= last):
                continue
            t = page.extract_text() or ""
            if len(t.strip()) < 30:
                thin.append(i)
            out.append(f"===== p{i} =====\n{t}")
    text = "\n".join(out) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    info = {"pdf": a.pdf, "pages": len(out), "pages_with_little_text": thin}
    if thin:
        info["note"] = ("文字がほとんど取れないページがある．画像（スキャン）のPDFかもしれない．"
                        "AIが画像として読んで書き起こすか，講師に文字の入ったPDFを渡してもらう．")
    print(json.dumps(info, ensure_ascii=False), file=sys.stderr)


def cmd_profile(a):
    values, kind = {}, {}
    for path in a.files:
        with open(path, encoding="utf-8") as f:
            # 書き起こしに $…$ の数式があれば，compare と同じく √ や ／ に直してから測る
            m, k = metrics(a.subject, parse_reference(_plain(f.read())))
        kind.update(k)
        for name, v in m.items():
            values.setdefault(name, []).append(v)
    prof = {"subject": a.subject, "sources": a.files, "metrics": {}}
    for name, vs in values.items():
        prof["metrics"][name] = {"kind": kind[name], "min": min(vs), "max": max(vs),
                                 "mean": avg(vs), "values": vs}
    text = json.dumps(prof, ensure_ascii=False, indent=2)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)


def _plain(v):
    try:
        import mathrender
    except ImportError:
        # mathrender.py が同じフォルダにないと $…$ を直せない．字数が多めに出るので知らせる
        print("[warn] mathrender.py が見つからないため $…$ の数式をそのまま測る（scripts フォルダごと使う）",
              file=sys.stderr)
        return v
    if isinstance(v, str):
        return mathrender.plain_text(v)
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return v


def cmd_compare(a):
    with open(a.profile, encoding="utf-8") as f:
        prof = json.load(f)
    if "sections" in prof:  # 同梱の試験プロファイル（references/exams/）は大問ごとに入っている
        if a.exam_section not in prof["sections"]:
            sys.exit(f"[error] --exam-section で大問を指定する（{'，'.join(prof['sections'])} のどれか）")
        prof = prof["sections"][a.exam_section]
    with open(a.problem, encoding="utf-8") as f:
        doc = json.load(f)
    ans = None
    if a.answers:
        with open(a.answers, encoding="utf-8") as f:
            ans = json.load(f)
    # $…$ の数式は √ や ／ を使った文字に直してから測る（本番の問題のテキストと同じ形にそろえる）
    doc, ans = _plain(doc), _plain(ans)
    secs = doc.get("sections", [])
    idxs = [a.section] if a.section else list(range(1, len(secs) + 1))
    shift = {"same": 0.0, "easier": -a.shift, "harder": a.shift}[a.target]
    results, problems = [], []
    for i in idxs:
        if not 1 <= i <= len(secs):
            sys.exit(f"[error] 大問{i}はない（大問の数は{len(secs)}）")
        ans_sec = ans["sections"][i - 1] if ans and i - 1 < len(ans.get("sections", [])) else None
        m, _ = metrics(prof["subject"], parse_problem_section(secs[i - 1], ans_sec))
        rows = []
        for name, p in prof["metrics"].items():
            if name not in m or name in (a.ignore or []):
                continue
            lo, hi = p["min"] * (1 - a.tolerance), p["max"] * (1 + a.tolerance)
            if p["kind"] == "difficulty":
                lo, hi = lo * (1 + shift), hi * (1 + shift)
            lo, hi = round(min(lo, hi), 2), round(max(lo, hi), 2)
            v = m[name]
            st = "ok" if lo <= v <= hi else ("high" if v > hi else "low")
            rows.append({"metric": name, "kind": p["kind"], "value": v, "range": [lo, hi],
                         "exam": [p["min"], p["max"]], "status": st})
            if st != "ok":
                word = "大きすぎ" if st == "high" else "小さすぎ"
                problems.append(f"大問{i}：{name}が{v}で，目標の範囲{lo}〜{hi}より{word}")
        results.append({"section": i, "heading": secs[i - 1].get("heading", ""), "metrics": rows})
    out = {"profile": a.profile, "target": a.target, "sections": results,
           "status": "PASS" if not problems else "FAIL", "problems": problems}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if not problems else 1)


def main():
    ap = argparse.ArgumentParser(description="本番の問題と作った問題の難易度を数値で比べる")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract", help="問題PDFから文字を取り出す")
    e.add_argument("pdf")
    e.add_argument("--out")
    e.add_argument("--pages", help="取り出すページ（例：3-10）")
    p = sub.add_parser("profile", help="本番の大問（テキスト）から難易度プロファイルを作る")
    p.add_argument("--subject", required=True, choices=["en", "ja", "math", "general"])
    p.add_argument("--out")
    p.add_argument("files", nargs="+")
    c = sub.add_parser("compare", help="作った問題をプロファイルと比べる")
    c.add_argument("--profile", required=True)
    c.add_argument("problem")
    c.add_argument("--section", type=int, help="比べる大問の番号（1始まり）．省略するとすべての大問")
    c.add_argument("--exam-section", help="同梱の試験プロファイルのどの大問と比べるか（例：第3問）")
    c.add_argument("--answers", help="解答JSON（数学・理科の解答の段数を測るとき）")
    c.add_argument("--target", default="same", choices=["same", "easier", "harder"],
                   help="出題仕様書の難易度：本番と同じ／やや易しい／やや難しい")
    c.add_argument("--tolerance", type=float, default=0.10, help="本番の範囲を広げる割合（既定0.10）")
    c.add_argument("--shift", type=float, default=0.10, help="easier／harder でずらす割合（既定0.10）")
    c.add_argument("--ignore", nargs="*", help="比べない指標の名前")
    a = ap.parse_args()
    {"extract": cmd_extract, "profile": cmd_profile, "compare": cmd_compare}[a.cmd](a)


if __name__ == "__main__":
    main()
