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
    en      英語・外国語（欧文）  ：語数，文の長さ，3音節以上の語の割合，読みやすさの学年（FK），設問数，
                                  選択肢の語数・語彙（CEFR-J），正答・誤答と本文の重なりなど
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
    #正解
    （選択肢のまとまりの順に，1行に1つずつ正解の記号．「③」「2-4」など．正答・誤答と本文の重なりを測る）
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
import functools
import json
import os
import re
import sys
import unicodedata
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))

# ---------------------------------------------------------------- 文字列の取り出し

Q_RE = re.compile(r"^\s*(問\s*[0-9０-９]+|[(（][0-9０-９]+[)）]|Q\s*[0-9]+)")
CHOICE_RE = re.compile(r"^\s*([①-⑳]|[ア-オ][．.)）]|[(（]?[a-dA-D][)）.．]|[0-9０-９]{1,2}[．.)）])")


def parse_reference(text):
    """切り出したテキスト（本番の大問1つ分）を，本文・設問・選択肢・解答に分ける．"""
    parts = {"本文": [], "設問": [], "解答": [], "正解": []}
    cur = "本文"
    for line in text.splitlines():
        m = re.match(r"^\s*#\s*(本文|設問|解答|正解)\s*$", line)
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
    sets = choice_groups("\n".join(parts["設問"]))
    # 「#正解」の行（1行に1つの選択肢のまとまりの正解．「③」「2-4」など）を，まとまりの順に当てる
    keys = [x for x in parts["正解"] if x.strip()]
    for s, k in zip(sets, keys):
        idx = [i for i, lab in enumerate(s["labels"]) if lab in answer_labels(Q_RE.sub("", k))]
        s["correct"] = set(idx) or None
    return {"passage": "\n".join(parts["本文"]).strip(), "questions": questions,
            "choices": choices, "solutions": solutions, "figures": None, "choice_sets": sets}


def label_of(choice):
    """選択肢の記号（「③」「3.」「ア．」「(a)」）をそろえた形（"3"，"ア"，"a"）にする．なければ None．"""
    m = CHOICE_RE.match(str(choice))
    if not m:
        return None
    return re.sub(r"[()（）.．)）\s]", "", unicodedata.normalize("NFKC", m.group(1))).lower()


def answer_labels(correct):
    """正解の書き方（「③」「3」「2-4」「①，③」）から記号の集合を作る．"""
    s = unicodedata.normalize("NFKC", str(correct))
    return {re.sub(r"[()（）.．)）]", "", x).lower() for x in re.split(r"[-－,，、・\s]+", s) if x}


def _choice_set(items, number):
    return {"items": [CHOICE_RE.sub("", str(c)).strip() for c in items],
            "labels": [label_of(c) for c in items], "correct": None,
            "_n": None if number is None else str(number)}


def choice_groups(text):
    """選択肢の行（①…）が続くところを1つのまとまりにする（1つの選択肢は1行で書く）．"""
    sets, cur, prev_choice = [], None, False
    for line in text.splitlines():
        if not line.strip():
            continue
        if CHOICE_RE.match(line):
            if not prev_choice:
                cur = {"items": [], "labels": [], "correct": None}
                sets.append(cur)
            cur["items"].append(CHOICE_RE.sub("", line).strip())
            cur["labels"].append(label_of(line))
            prev_choice = True
        else:
            prev_choice = False
    return sets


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
    blocks, sets = [], []
    for b in sec.get("blocks", []):  # 枠（passage）の中の表・図・文章も本文として数える
        blocks += [b] + (b.get("blocks", []) if b.get("type") == "passage" else [])
    for b in blocks:
        t = b.get("type", "text")
        if t in ("passage", "text"):
            passage.append(str(b.get("text", "")))
        elif t == "question":
            questions.append(str(b.get("text", "")))
            choices += [CHOICE_RE.sub("", str(c)).strip() for c in b.get("choices", [])]
            if b.get("choices"):
                sets.append(_choice_set(b["choices"], b.get("number")))
        elif t == "choices":  # 解答群．本番の書き起こしでは問題文に含まれるので，数学などでは問題文として数える
            choice_blocks += [str(c) for c in b.get("items", [])]
            sets.append(_choice_set(b.get("items", []), None))
        elif t in ("table", "image", "figure"):
            figures += 1
    if sec.get("instruction"):
        passage.insert(0, str(sec["instruction"]))
    solutions = []
    keys = {}
    if ans_sec:
        for b in ans_sec.get("blocks", []):
            if b.get("type") == "answer":
                solutions.append(len([x for x in str(b.get("text", "")).splitlines() if x.strip()]))
                keys.setdefault(str(b.get("number", "")), set()).update(answer_labels(b.get("correct", "")))
    for s in sets:  # 設問の選択肢は，同じ設問番号の解答の正解で正答と誤答に分ける（解答群は分けない）
        n = s.pop("_n", None)
        if n is not None and n in keys:
            s["correct"] = {i for i, lab in enumerate(s["labels"]) if lab in keys[n]} or None
    return {"passage": "\n".join(passage).strip(), "questions": questions, "choices": choices,
            "choice_blocks": choice_blocks, "solutions": solutions, "figures": figures, "choice_sets": sets}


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


# ---------------------------------------------------------------- 選択肢

EN_STOP = set("""a an the of to in on at for and or but nor is are was were be been being am it its this that
these those with as by from not no do does did have has had will would can could should may might must shall
i you he she we they his her their our your my me him them us there here which who whom whose what when where
how why than then so if into about also just only very more most such any all each both some other""".split())
EN_IRREG = {"went": "go", "gone": "go", "saw": "see", "seen": "see", "made": "make", "took": "take",
            "taken": "take", "came": "come", "got": "get", "gave": "give", "given": "give", "knew": "know",
            "known": "know", "thought": "think", "told": "tell", "found": "find", "felt": "feel", "left": "leave",
            "kept": "keep", "brought": "bring", "bought": "buy", "began": "begin", "begun": "begin", "wrote": "write",
            "written": "write", "ran": "run", "ate": "eat", "eaten": "eat", "spoke": "speak", "spoken": "speak",
            "met": "meet", "paid": "pay", "sold": "sell", "sent": "send", "spent": "spend", "built": "build",
            "held": "hold", "stood": "stand", "understood": "understand", "lost": "lose", "won": "win",
            "chose": "choose", "chosen": "choose", "became": "become", "children": "child", "people": "person",
            "men": "man", "women": "woman", "better": "good", "best": "good", "worse": "bad", "worst": "bad",
            "said": "say", "heard": "hear", "taught": "teach", "caught": "catch", "fell": "fall", "grew": "grow",
            "drew": "draw", "drove": "drive", "flew": "fly", "rose": "rise", "led": "lead", "lay": "lie",
            "slept": "sleep", "woke": "wake", "wore": "wear", "broke": "break", "broken": "break", "forgot": "forget",
            "mice": "mouse", "feet": "foot", "teeth": "tooth", "data": "datum"}
EN_LEVELS = {"A1": 1, "A2": 2, "B1": 3, "B2": 4}


@functools.lru_cache(maxsize=1)
def cefrj():
    """CEFR-J Wordlist（references/cefrj_wordlist.tsv）を {語: レベル(1〜4)} で読む．なければ空．"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "cefrj_wordlist.tsv")
    out = {}
    try:
        for line in open(path, encoding="utf-8"):
            if line.startswith("#") or "\t" not in line:
                continue
            w, lv = line.rstrip("\n").split("\t")
            out[w] = EN_LEVELS[lv]
    except OSError:
        print("[warn] references/cefrj_wordlist.tsv がないため，選択肢の語彙レベルは測らない", file=sys.stderr)
    return out


def en_level(word):
    """語の CEFR-J レベル（1=A1〜4=B2）．語形変化は簡易的にもとに戻して探す．リストにない語は None．"""
    lv = cefrj()
    w = re.sub(r"n['’]t$", "", word.lower())  # don't → do，can't → ca → can
    w = {"ca": "can", "wo": "will", "sha": "shall"}.get(w, w)
    w = re.sub(r"['’](s|re|ve|ll|d|m)$", "", w)
    w = EN_IRREG.get(w, w)
    cands = [w]
    for suf, add in (("ies", "y"), ("ied", "y"), ("ier", "y"), ("iest", "y"), ("ily", "y"), ("es", ""), ("s", ""),
                     ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("er", ""), ("er", "e"), ("est", ""),
                     ("est", "e"), ("ly", ""), ("ly", "le")):
        if w.endswith(suf) and len(w) - len(suf) >= 2:
            base = w[:-len(suf)]
            cands.append(base + add)
            if add == "" and len(base) > 2 and base[-1] == base[-2]:  # stopped → stop
                cands.append(base[:-1])
    found = [lv[c] for c in cands if c in lv]
    return min(found) if found else None


def en_hard_ratio(texts):
    """B2以上かリストにない語の割合（%）．文の途中の大文字で始まる語（人名・地名）と数字は数えない．"""
    hard = n = 0
    for text in texts:
        for i, m in enumerate(EN_WORD.finditer(text)):
            w = m.group()
            lv = en_level(w)
            if lv is None and w[0].isupper():
                continue
            n += 1
            hard += lv is None or lv >= 4
    return 100 * hard / n if n else None


def _en_stem(w):
    w = re.sub(r"['’](s|t|re|ve|ll|d|m)$", "", w.lower())
    w = EN_IRREG.get(w, w)
    for suf in ("ing", "ed", "es", "s", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[:-len(suf)]
            break
    return w.rstrip("e")


def _units(text, subject):
    """重なりを数える単位：英語は内容語（語幹），日本語は2文字の組．"""
    if subject == "en":
        return {_en_stem(w) for w in EN_WORD.findall(text) if w.lower() not in EN_STOP and len(w) > 2}
    s = re.sub(r"[^぀-ヿ一-鿿々ーA-Za-z0-9]", "", unicodedata.normalize("NFKC", text))
    return {s[i:i + 2] for i in range(len(s) - 1)}


def choice_overlap(d, subject):
    """正答と誤答それぞれの，本文（本文＋設問文）との重なり（%）の平均．正解の分かるまとまりだけで測る．"""
    body = _units(d["passage"] + "\n" + "\n".join(d["questions"]), subject)
    right, wrong = [], []
    for s in d.get("choice_sets") or []:
        if not s.get("correct"):
            continue
        for i, item in enumerate(s["items"]):
            u = _units(item, subject)
            if u:
                (right if i in s["correct"] else wrong).append(100 * len(u & body) / len(u))
    return (avg(right) if right else None), (avg(wrong) if wrong else None)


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
        cw = [w for c in ch for w in EN_WORD.findall(c)]
        if cw:
            put("選択肢の3音節以上の語の割合（%）", 100 * sum(syllables(w) >= 3 for w in cw) / len(cw), "difficulty")
            hard = en_hard_ratio(ch) if cefrj() else None
            if hard is not None:
                put("選択肢のB2以上の語の割合（%，CEFR-J）", hard, "difficulty")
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
    if subject in ("ja", "general"):
        cc = [x for c in ch for x in JA_CHAR.findall(c)]
        if cc:
            if subject == "general":
                put("選択肢の平均字数", avg([len(JA_CHAR.findall(c)) for c in ch]), "difficulty")
            put("選択肢の漢字の割合（%）", 100 * sum(bool(KANJI.match(x)) for x in cc) / len(cc), "difficulty")
    if subject in ("en", "ja", "general"):
        r, w = choice_overlap(d, subject)
        if r is not None and w is not None:
            put("正答と本文の重なり（%）", r, "difficulty")
            put("誤答と本文の重なり（%）", w, "difficulty")
    if subject in ("math", "general"):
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
        groups = [s for s in d.get("choice_sets") or [] if s["items"]] if subject == "math" else []
        if groups:
            items = [x for s in groups for x in s["items"]]
            put("解答群1つあたりの選択肢の数", avg([len(s["items"]) for s in groups]), "difficulty")
            put("選択肢の平均字数", avg([len(re.sub(r"\s", "", x)) for x in items]), "difficulty")
            put("式や数値だけの選択肢の割合（%）", 100 * sum(not JA_CHAR.search(x) for x in items) / len(items),
                "difficulty")
    if subject not in ("en", "ja", "math", "general"):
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


# 値が大きいほど易しい指標（easier で範囲を上に，harder で下にずらす）．
# 正答が本文の言葉そのままに近いほど，言い換えが弱く見つけやすい
EASIER_WHEN_HIGH = {"正答と本文の重なり（%）"}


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
        rows, skipped = [], []
        for name, p in prof["metrics"].items():
            if name in (a.ignore or []):
                continue
            if name not in m:
                skipped.append(name)
                continue
            lo, hi = p["min"] * (1 - a.tolerance), p["max"] * (1 + a.tolerance)
            if p["kind"] == "difficulty":
                sh = -shift if name in EASIER_WHEN_HIGH else shift
                lo, hi = lo * (1 + sh), hi * (1 + sh)
            lo, hi = round(min(lo, hi), 2), round(max(lo, hi), 2)
            v = m[name]
            st = "ok" if lo <= v <= hi else ("high" if v > hi else "low")
            rows.append({"metric": name, "kind": p["kind"], "value": v, "range": [lo, hi],
                         "exam": [p["min"], p["max"]], "status": st})
            if st != "ok":
                word = "大きすぎ" if st == "high" else "小さすぎ"
                problems.append(f"大問{i}：{name}が{v}で，目標の範囲{lo}〜{hi}より{word}")
        res = {"section": i, "heading": secs[i - 1].get("heading", ""), "metrics": rows}
        if skipped:
            # 正答・誤答の重なりは，解答JSON（--answers）の正解で選択肢を分けないと測れない
            res["not_measured"] = skipped
            if any("重なり" in x for x in skipped) and not ans_sec:
                res["note"] = "正答・誤答と本文の重なりを測るには --answers で解答JSONを渡す"
        results.append(res)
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
