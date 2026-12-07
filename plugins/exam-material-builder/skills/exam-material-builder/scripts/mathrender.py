"""文中の数式（$…$）・解答の枠（［ア］）・フォントにない文字を，Typstで組んだ画像にしてPDFに入れる．

* 数式は LaTeX の書き方で $…$ に入れる（例：$\\dfrac{\\sqrt{6}+\\sqrt{2}}{2}$）．
  よく使う命令（\\frac \\dfrac \\sqrt \\times \\le \\angle \\triangle \\overline ^ _ など）を Typst に変換して組む．
* ［ア］［イウ］のようにカタカナだけを全角の角かっこで囲んだ所は，数式の中でも外でも，
  共通テストと同じ枠付きの □ア□イ にする（JSONの "blank_box": false で止められる）．
* 本文のフォントにない文字（⓪ など）は，その文字だけTypstで組んで入れる．
* Typst（pip install typst）が使えないときは止まらず，数式を √ や ／ を使った簡易表示に置き換える
  （結果の "math" に "fallback" と出る．報告に「数式は簡易表示」と書くこと）．

必要なライブラリ：typst（pip install typst）．なくても簡易表示で動く．
"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile

REF_PT = 10.0          # 画像を作るときの基準の文字の大きさ（pt）．使うときに本文の大きさに合わせて拡大する
PPI = 720              # 画像の解像度（基準の大きさで．16ptで使っても約450ppi）

BLANK_RE = re.compile(r"［([\u30A1-\u30FA\u30FC]+)］")   # ［ア］［イウ］（カタカナだけ）


class MathError(ValueError):
    pass


# ------------------------------------------------------------------ LaTeX → Typst（数式の中身）
GREEK = ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau "
         "upsilon phi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega").split()
FUNCS = "sin cos tan log ln exp lim max min".split()
SYMBOLS = {
    "times": "times", "div": "div", "cdot": "dot.op", "cdots": "dots.c", "ldots": "dots", "dots": "dots",
    "pm": "plus.minus", "mp": "minus.plus",
    "le": "≦", "leq": "≦", "leqq": "≦", "leqslant": "≦", "ge": "≧", "geq": "≧", "geqq": "≧", "geqslant": "≧",
    "lt": "<", "gt": ">", "ne": "≠", "neq": "≠", "fallingdotseq": "≒", "approx": "≈", "equiv": "≡",
    "sim": "∼", "cong": "≅", "angle": "∠", "triangle": "△", "circ": "∘", "perp": "⊥", "parallel": "∥",
    "infty": "∞", "in": "∈", "notin": "∉", "ni": "∋", "subset": "⊂", "subseteq": "⊆", "supset": "⊃",
    "supseteq": "⊇", "cap": "∩", "cup": "∪", "emptyset": "∅", "varnothing": "∅",
    "Rightarrow": "⇒", "implies": "⇒", "Leftarrow": "⇐", "Leftrightarrow": "⇔", "iff": "⇔",
    "rightarrow": "→", "to": "→", "leftarrow": "←", "therefore": "∴", "because": "∵", "prime": "′",
    "mid": "bar.v", "varphi": "phi", "phi": "phi.alt", "varepsilon": "epsilon", "epsilon": "epsilon.alt",
    "quad": "quad", "qquad": "wide", "%": "%", "#": "\\#", "&": "\\&", "_": "\\_", "$": "\\$",
    ",": "thin", ";": "med", ":": "med", "!": "", " ": "thin", "|": "bar.v.double",
    "{": "brace.l", "}": "brace.r", "lbrace": "brace.l", "rbrace": "brace.r",
}
ONE_ARG = {"overline": "overline", "underline": "underline", "vec": "arrow", "overrightarrow": "arrow",
           "widehat": "hat", "hat": "hat", "bar": "overline", "bm": "bold", "boldsymbol": "bold",
           "mathbf": "bold", "mathit": "italic"}
ASCII_PASS = set("+-=<>!':*")
PUNCT = {"(": "paren.l", ")": "paren.r", "[": "bracket.l", "]": "bracket.r", ",": "comma", ";": "semi",
         "|": "|", "/": "slash", ".": ".", "~": "thin", "\"": "quote.double", "#": "\\#", "@": "\\@",
         "&": "\\&", "\\": "\\\\", "`": "\\`", "?": "?"}
FULLWIDTH = {"＋": "+", "－": "-", "＝": "=", "（": "(", "）": ")", "，": ",", "／": "/", "＜": "<", "＞": ">",
             "：": ":", "；": ";", "｜": "|", "［": "[", "］": "]", "．": ".", "！": "!"}
UNICODE_MATH = set("≦≧≠±×÷∠△°√π⇒⇔∈∩∪⊂⊃∞・…∴∵≒≡∽∥⊥→←∅′≅∼▲□○△")
DELIMS = {"(": "paren.l", ")": "paren.r", "[": "bracket.l", "]": "bracket.r", "\\{": "brace.l",
          "\\}": "brace.r", "|": "bar.v", ".": ""}


def _q(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def blank_typst(letters):
    """枠付きの空欄（1文字ずつ枠）をTypstのコードにする．"""
    return "#bx(" + _q(letters) + ")"


class _Conv:
    def __init__(self, src):
        s = src
        for k, v in FULLWIDTH.items():
            if k in ("［", "］"):
                continue
            s = s.replace(k, v)
        s = re.sub(r"[０-９]", lambda m: chr(ord(m.group()) - 0xFEE0), s)
        self.s = s
        self.i = 0
        self.src = src

    def err(self, msg):
        raise MathError(f"数式「{self.src}」：{msg}")

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def read_cmd(self):
        # self.s[self.i] == "\\"
        j = self.i + 1
        if j < len(self.s) and self.s[j].isalpha():
            k = j
            while k < len(self.s) and self.s[k].isalpha():
                k += 1
            name = self.s[j:k]
        else:
            k = j + 1
            name = self.s[j:k]
        self.i = k
        return name

    def skip_spaces(self):
        while self.peek() == " ":
            self.i += 1

    def group(self):
        """{...} を読んで変換結果を返す．{ がなければ次の1つの要素．"""
        self.skip_spaces()
        if self.peek() == "{":
            self.i += 1
            out = self.seq(stop="}")
            if self.peek() != "}":
                self.err("{ に対応する } がない")
            self.i += 1
            return out
        return self.atom()

    def raw_group(self):
        self.skip_spaces()
        if self.peek() != "{":
            self.err("{ } で囲んだ文字が必要")
        depth, j = 0, self.i
        while j < len(self.s):
            if self.s[j] == "{":
                depth += 1
            elif self.s[j] == "}":
                depth -= 1
                if depth == 0:
                    text = self.s[self.i + 1:j]
                    self.i = j + 1
                    return text
            j += 1
        self.err("{ に対応する } がない")

    def optional(self):
        self.skip_spaces()
        if self.peek() == "[":
            j = self.s.index("]", self.i)
            inner = _Conv(self.s[self.i + 1:j]).seq()
            self.i = j + 1
            return inner
        return None

    def delim(self):
        self.skip_spaces()
        if self.peek() == "\\":
            name = self.read_cmd()
            key = "\\" + name
            if key in DELIMS:
                return DELIMS[key]
            if name in ("{", "}"):
                return "brace.l" if name == "{" else "brace.r"
            if name in ("langle", "rangle"):
                return "angle.l" if name == "langle" else "angle.r"
            if name == "|":
                return "bar.v.double"
            self.err(f"\\left・\\right のあとに使えない記号：\\{name}")
        c = self.peek()
        self.i += 1
        if c in DELIMS:
            return DELIMS[c]
        self.err(f"\\left・\\right のあとに使えない記号：{c}")

    def atom(self):
        """1つの要素を読んで変換結果を返す（なければ空文字）．"""
        self.skip_spaces()
        c = self.peek()
        if not c:
            return ""
        if c == "\\":
            return self.command(self.read_cmd())
        if c == "{":
            return self.group()
        if c in "^_":
            self.i += 1
            arg = self.group()
            return "\"\"" + c + "(" + arg + ")"
        if c == "［":
            m = BLANK_RE.match(self.s, self.i)
            if not m:
                self.err("［ ］の中はカタカナだけにする（例：［ア］）")
            self.i = m.end()
            return blank_typst(m.group(1))
        if c.isdigit():
            j = self.i
            while j < len(self.s) and (self.s[j].isdigit() or (self.s[j] == "." and j + 1 < len(self.s)
                                                               and self.s[j + 1].isdigit())):
                j += 1
            num = self.s[self.i:j]
            self.i = j
            return num
        if c.isascii() and c.isalpha():
            if c.isupper():
                # 点の名前などの大文字は立体（共通テストと同じ）．続けて書いた大文字はまとめる
                j = self.i
                while j < len(self.s) and self.s[j].isascii() and self.s[j].isupper():
                    j += 1
                text = self.s[self.i:j]
                # 1文字だけの大文字は，角の大きさや面積などを表す文字として斜体にする（例：$\sin P$，$S_1$）．
                # ただし ∠A，△A のように記号のすぐ後ろは点の名前なので立体．点の名前1文字は \mathrm{A} と書く
                if len(text) == 1 and not re.search(r"\\(angle|triangle)\s*\{?\s*$", self.s[:self.i]):
                    self.i = j
                    return text
                self.i = j
                return "upright(" + _q(text) + ")"
            self.i += 1
            return c
        self.i += 1
        if c in PUNCT:
            return PUNCT[c]
        if c in ASCII_PASS:
            return c
        if c in UNICODE_MATH:
            return c
        if c == "}":
            self.err("{ と } の数が合わない")
        # 日本語などはひと続きを文字として入れる
        j = self.i
        while j < len(self.s) and not self.s[j].isascii() and self.s[j] not in UNICODE_MATH \
                and self.s[j] != "［":
            j += 1
        text = self.s[self.i - 1:j]
        self.i = j
        return _q(text)

    def command(self, name):
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            a = self.group()
            b = self.group()
            return f"frac({a}, {b})"
        if name == "sqrt":
            n = self.optional()
            x = self.group()
            return f"root({n}, {x})" if n else f"sqrt({x})"
        if name in ("text", "textrm", "mathrm", "textgt", "mathsf", "textbf"):
            t = self.raw_group()
            return "upright(" + _q(t) + ")"
        if name == "boxed":
            t = self.raw_group().strip()
            t = t[1:-1] if t.startswith("［") and t.endswith("］") else t
            return blank_typst(t)
        if name in ONE_ARG:
            return f"{ONE_ARG[name]}({self.group()})"
        if name == "binom":
            a = self.group()
            b = self.group()
            return f"binom({a}, {b})"
        if name == "left":
            l = self.delim()
            inner = self.seq(stop="\\right")
            if not self.s.startswith("\\right", self.i):
                self.err("\\left に対応する \\right がない")
            self.i += len("\\right")
            r = self.delim()
            return f"lr({l} {inner} {r})" if l and r else f"{l} {inner} {r}"
        if name == "right":
            self.err("\\right に対応する \\left がない")
        if name in GREEK:
            return name
        if name in FUNCS:
            return name
        if name in SYMBOLS:
            return SYMBOLS[name]
        self.err(f"使えない命令：\\{name}")

    def seq(self, stop=None):
        parts = []
        while self.i < len(self.s):
            if stop == "}" and self.peek() == "}":
                break
            if stop and stop.startswith("\\") and self.s.startswith(stop, self.i):
                break
            # ^\circ は度（°）
            m = re.match(r"\^\s*(\{\s*\\circ\s*\}|\\circ)", self.s[self.i:])
            if m:
                self.i += m.end()
                parts.append("°")
                continue
            c = self.peek()
            if c in "^_":
                self.i += 1
                arg = self.group()
                if not parts:
                    parts.append('""')
                parts[-1] = parts[-1] + c + "(" + arg + ")"
                continue
            a = self.atom()
            if a != "":
                parts.append(a)
        return " ".join(parts)


def latex_to_typst(src):
    """LaTeXの数式（$ $ の中身）をTypstの数式に変換する．使えない命令があれば MathError．"""
    c = _Conv(src.strip())
    out = c.seq()
    if c.i < len(c.s):
        c.err("{ と } の数が合わない")
    return out


# ------------------------------------------------------------------ Typstがないときの簡易表示
_SUP = str.maketrans("0123456789+-()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁽⁾ⁿ")


def latex_to_plain(src):
    """LaTeXの数式を，Typstなしで読める文字（√，／，² など）に置き換える．"""
    s = src

    def brace(m):
        return m.group(1)
    simple = re.compile(r"√?(?:[\w.]+|［\w+］)")

    def wrap(x):
        return x if simple.fullmatch(x) else f"({x})"
    for _ in range(6):
        s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", lambda m: "√" + wrap(m.group(1)), s)
        s = re.sub(r"\\[dtc]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
                   lambda m: wrap(m.group(1)) + "／" + wrap(m.group(2)), s)
    s = re.sub(r"\\(?:overline|vec|text|mathrm|textrm|boxed)\s*\{([^{}]*)\}", brace, s)
    s = re.sub(r"\^\s*\{?\\circ\}?", "°", s)
    s = re.sub(r"\^\s*\{([0-9+\-()n]+)\}", lambda m: m.group(1).translate(_SUP), s)
    s = re.sub(r"\^([0-9n])", lambda m: m.group(1).translate(_SUP), s)
    s = re.sub(r"_\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"_([0-9A-Za-z])", r"\1", s)
    for k, v in SYMBOLS.items():
        if len(v) == 1 and not v.isascii():
            s = re.sub(r"\\" + re.escape(k) + r"(?![A-Za-z])", v, s)
    rep = {"times": "×", "div": "÷", "cdot": "・", "pm": "±", "pi": "π", "theta": "θ", "alpha": "α",
           "beta": "β", "left": "", "right": "", "quad": "　", ",": " "}
    for k, v in rep.items():
        s = re.sub(r"\\" + re.escape(k) + r"(?![A-Za-z])", v, s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    return s


def plain_text(text):
    """$…$ を簡易表示に置き換えた文字列（文字数を数えるときなどに使う）．"""
    return re.sub(r"(?<!\\)\$(.+?)(?<!\\)\$", lambda m: latex_to_plain(m.group(1)), str(text)).replace("\\$", "$")


# ------------------------------------------------------------------ Typstで組んで画像にする
class Renderer:
    def __init__(self, font_path=None, font_family=None):
        self.mode = None
        self.font_path = font_path
        self.font_family = font_family
        self.cache = {}
        self.dir = tempfile.mkdtemp(prefix="mathimg_")
        self.used = 0
        try:
            import typst  # noqa: F401
            self.mode = "typst-py"
        except Exception:
            if shutil.which("typst"):
                self.mode = "typst-cli"
            else:
                self.mode = "fallback"

    @property
    def available(self):
        return self.mode != "fallback"

    def _preamble(self):
        fams = [self.font_family] if self.font_family else []
        fams += ["IPAexGothic", "IPAGothic", "Noto Sans CJK JP", "Yu Gothic", "Hiragino Sans"]
        flist = ", ".join(_q(f) for f in fams)
        return (
            "#set page(width: auto, height: auto, margin: 0pt, fill: none)\n"
            f"#set text(size: {REF_PT}pt, font: ({flist}), top-edge: \"bounds\", bottom-edge: \"bounds\")\n"
            "#show math.equation: set text(font: (\"New Computer Modern Math\", " + flist + "))\n"
            "#let bx(s) = box(baseline: 0.18em, {for c in s.clusters() { box(stroke: 0.6pt, "
            "inset: (x: 0.16em, y: 0.13em), text(font: (" + flist + "), weight: \"regular\", c)) }})\n"
        )

    def _key(self, body):
        return hashlib.sha1(body.encode("utf-8")).hexdigest()[:16]

    def _run(self, src, name):
        """Typstのソースを組んで，各ページのPNGのパスの一覧を返す．"""
        typ = os.path.join(self.dir, name + ".typ")
        with open(typ, "w", encoding="utf-8") as f:
            f.write(src)
        fonts = [os.path.dirname(self.font_path)] if self.font_path and os.path.exists(self.font_path) else []
        fonts += [d for d in ("/usr/share/fonts", "/Library/Fonts", "C:/Windows/Fonts") if os.path.isdir(d)]
        png = os.path.join(self.dir, name + "-{0p}.png")
        if self.mode == "typst-py":
            import typst
            typst.compile(typ, output=png, format="png", ppi=PPI, font_paths=fonts)
        else:
            fp = sum((["--font-path", d] for d in fonts), [])
            r = subprocess.run(["typst", "compile", *fp, "--format", "png", "--ppi", str(PPI), typ, png],
                               capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(r.stderr)
        return sorted(os.path.join(self.dir, f) for f in os.listdir(self.dir)
                      if f.startswith(name + "-") and f.endswith(".png"))

    @staticmethod
    def _pair(body):
        # 1ページ目：上下とも字面いっぱい，2ページ目：下をベースラインにして，ベースラインから下の深さを測る
        return (body + "\n#pagebreak()\n#set text(bottom-edge: \"baseline\")\n" + body
                + "\n#set text(bottom-edge: \"bounds\")\n")

    def _store(self, key, png1, png2):
        from PIL import Image
        with Image.open(png1) as a, Image.open(png2) as b:
            w, h1 = a.size
            h2 = b.size[1]
        k = 72.0 / PPI
        self.cache[key] = (png1, w * k, h1 * k, max(h1 - h2, 0) * k)
        self.used += 1

    def prefetch(self, bodies):
        """まとめて1回で組んでおく（速くするため）．組めないものがあれば1つずつ組んで原因を見つける．"""
        todo = [b for b in dict.fromkeys(bodies) if self._key(b) not in self.cache]
        if not todo:
            return
        src = self._preamble() + "\n#pagebreak()\n".join(self._pair(b) for b in todo)
        try:
            pngs = self._run(src, "batch%d" % len(self.cache))
        except Exception:
            for b in todo:
                self._compile(b)
            return
        if len(pngs) != 2 * len(todo):
            for b in todo:
                self._compile(b)
            return
        for i, b in enumerate(todo):
            self._store(self._key(b), pngs[2 * i], pngs[2 * i + 1])

    def _compile(self, body):
        """body を組んで（画像のパス，幅pt，高さpt，ベースラインから下の深さpt）を返す（基準の大きさで）．"""
        key = self._key(body)
        if key in self.cache:
            return self.cache[key]
        try:
            pngs = self._run(self._preamble() + self._pair(body), key)
        except Exception as e:
            raise MathError(f"Typstで組めなかった：{body}\n{e}")
        self._store(key, pngs[0], pngs[1])
        return self.cache[key]

    def math_body(self, latex):
        return "$display(" + latex_to_typst(latex) + ")$"

    def math(self, latex):
        return self._compile(self.math_body(latex))

    @staticmethod
    def blank_body(letters):
        return blank_typst(letters)

    def blank(self, letters):
        return self._compile(self.blank_body(letters))

    @staticmethod
    def char_body(ch):
        return "#text(" + _q(ch) + ")"

    def char(self, ch):
        return self._compile(self.char_body(ch))


def _page_sizes(pdf):
    """PDFの1ページ目の幅・高さと2ページ目の高さ（pt）を返す．"""
    try:
        from pypdf import PdfReader
        r = PdfReader(pdf)
        b1, b2 = r.pages[0].mediabox, r.pages[1].mediabox
        return float(b1.width), float(b1.height), float(b2.height)
    except ImportError:
        data = open(pdf, "rb").read().decode("latin-1")
        boxes = re.findall(r"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]", data)
        (x0, y0, x1, y1), (_, b0, _, b1) = [tuple(map(float, b)) for b in boxes[:2]]
        return x1 - x0, y1 - y0, b1 - b0
