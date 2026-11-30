"""教材JSONの "figure" ブロックを描く（build_pdf.py から使う）．

図の種類（"kind"）:
  plane       平面図形（点・線分・多角形・円・弧・角の印・直角の印・等しい長さの印）
  graph       関数のグラフ・座標平面（軸・目盛り・方眼・曲線・塗りつぶし・点）
  numberline  数直線（点・範囲）
  stats       統計のグラフ（棒グラフ・ヒストグラム・箱ひげ図・散布図）
  solid       立体の見取図（直方体・角柱・角錐・円柱・円錐・球．見えない辺は破線）

書式は references/json-format.md の「図（figure）」を参照．
図の中の文字は本文と同じ大きさで組む（最小12ptのルールを図にも当てはめる）．
"""
import ast
import copy
import math

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Polygon, String
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics

BLACK = colors.black
GRAY = colors.HexColor("#888888")
LIGHT = colors.HexColor("#DDDDDD")
DASH = {"solid": None, "dashed": [4, 3], "dotted": [1, 2.5]}


class FigureError(ValueError):
    pass


# ------------------------------------------------------------------ 式の安全な計算

_FUNCS = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "exp": math.exp, "log": math.log,
          "log10": math.log10, "log2": math.log2, "sqrt": math.sqrt, "abs": abs,
          "asin": math.asin, "acos": math.acos, "atan": math.atan}
_CONST = {"pi": math.pi, "e": math.e}
_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant,
            ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.Mod)


def compile_expr(expr):
    """"x**2 - 2*x + 1" のような式を，x の関数にする（使える名前は x と sin・sqrt・pi など）．"""
    src = str(expr).replace("^", "**")
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        raise FigureError(f"式が読めない：{expr}（{e.msg}）")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise FigureError(f"式に使えないものがある：{expr}")
        if isinstance(node, ast.Name) and node.id not in _FUNCS and node.id not in _CONST and node.id != "x":
            raise FigureError(f"式に使えない名前がある：{node.id}（{expr}）")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in _FUNCS):
            raise FigureError(f"式に使えない関数がある：{expr}")
    # 整数は小数にして計算する（10**10**10 のような式で計算が終わらなくなるのを防ぐ）
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
                raise FigureError(f"式に数以外の値がある：{expr}")
            node.value = float(node.value)
    code = compile(tree, "<expr>", "eval")

    def f(x):
        return eval(code, {"__builtins__": {}}, dict(_FUNCS, **_CONST, x=x))
    return f


# ------------------------------------------------------------------ 図の条件チェック

def _pt(points, name):
    if name not in points:
        raise FigureError(f"点 {name} が points にない")
    return [float(v) for v in points[name]]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    return math.sqrt(_dot(a, a))


def _cross2(a, b):
    if len(a) == 2:
        return a[0] * b[1] - a[1] * b[0]
    c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    return _norm(c)


def angle_deg(points, b, a, c):
    """∠BAC（度）．"""
    u, v = _sub(_pt(points, b), _pt(points, a)), _sub(_pt(points, c), _pt(points, a))
    cosv = max(-1.0, min(1.0, _dot(u, v) / (_norm(u) * _norm(v))))
    return math.degrees(math.acos(cosv))


def run_checks(spec):
    """"checks" に書いた条件が座標と合うかを調べ，合わないものの説明のリストを返す．"""
    pts = spec.get("points", {})
    if spec.get("kind") == "solid":
        pts = solid_points(spec)[0]
    tol = float(spec.get("tolerance", 1e-3))
    bad = []

    def close(v, want):
        return abs(v - want) <= tol * max(1.0, abs(want))

    for ck in spec.get("checks", []):
        try:
            if "length" in ck:
                a, b = ck["length"]
                v = _norm(_sub(_pt(pts, a), _pt(pts, b)))
                if not close(v, float(ck["equals"])):
                    bad.append(f"{a}{b} の長さが {v:.4g}（条件は {ck['equals']}）")
            elif "angle" in ck:
                b, a, c = ck["angle"]
                v = angle_deg(pts, b, a, c)
                if not close(v, float(ck["equals"])):
                    bad.append(f"∠{b}{a}{c} が {v:.4g}°（条件は {ck['equals']}°）")
            elif "ratio" in ck:
                (a, b), (c, d) = ck["ratio"]
                v = _norm(_sub(_pt(pts, a), _pt(pts, b))) / _norm(_sub(_pt(pts, c), _pt(pts, d)))
                if not close(v, float(ck["equals"])):
                    bad.append(f"{a}{b}:{c}{d} が {v:.4g}（条件は {ck['equals']}）")
            elif "equal_length" in ck:
                (a, b), (c, d) = ck["equal_length"]
                v1 = _norm(_sub(_pt(pts, a), _pt(pts, b)))
                v2 = _norm(_sub(_pt(pts, c), _pt(pts, d)))
                if not close(v1, v2):
                    bad.append(f"{a}{b}（{v1:.4g}）と {c}{d}（{v2:.4g}）が等しくない")
            elif "parallel" in ck or "perpendicular" in ck:
                key = "parallel" if "parallel" in ck else "perpendicular"
                (a, b), (c, d) = ck[key]
                u, v = _sub(_pt(pts, b), _pt(pts, a)), _sub(_pt(pts, d), _pt(pts, c))
                val = _cross2(u, v) if key == "parallel" else _dot(u, v)
                if abs(val) > tol * _norm(u) * _norm(v):
                    word = "平行" if key == "parallel" else "垂直"
                    bad.append(f"{a}{b} と {c}{d} が{word}でない")
            elif "collinear" in ck:
                ns = ck["collinear"]
                p0 = _pt(pts, ns[0])
                u = _sub(_pt(pts, ns[1]), p0)
                for n in ns[2:]:
                    v = _sub(_pt(pts, n), p0)
                    if abs(_cross2(u, v)) > tol * _norm(u) * max(1.0, _norm(v)):
                        bad.append(f"{''.join(ns)} が一直線上にない（{n}）")
            elif "on_circle" in ck:
                oc = ck["on_circle"]
                cen = _pt(pts, oc["center"])
                r = float(oc["radius"]) if "radius" in oc else _norm(_sub(_pt(pts, oc["through"]), cen))
                for n in oc["points"]:
                    v = _norm(_sub(_pt(pts, n), cen))
                    if not close(v, r):
                        bad.append(f"{n} が円（中心 {oc['center']}，半径 {r:.4g}）の上にない")
            elif "on_function" in ck:
                of = ck["on_function"]
                f = compile_expr(of["expr"])
                for n in of["points"]:
                    x, y = _pt(pts, n)[:2]
                    if not close(y, f(x)):
                        bad.append(f"{n}({x:g}, {y:g}) が y = {of['expr']} の上にない")
            else:
                bad.append(f"知らない条件：{ck}")
        except FigureError as e:
            bad.append(str(e))
        except (ValueError, ZeroDivisionError, TypeError, OverflowError) as e:
            bad.append(f"条件 {ck} を計算できない：{e}")
    return bad


# ------------------------------------------------------------------ 共通の描画部品

class Canvas2D:
    """図の座標（数学の座標）→ 図の中の位置（pt）の変換と，描く部品の入れ物．"""

    def __init__(self, xmin, xmax, ymin, ymax, width, height, pad, font, size):
        self.xmin, self.xmax, self.ymin, self.ymax = xmin, xmax, ymin, ymax
        # pad は余白．数なら4辺同じ，(左, 右, 下, 上) なら辺ごと
        pl, pr, pb, pt = pad if isinstance(pad, (tuple, list)) else (pad, pad, pad, pad)
        self.w, self.h, self.pl, self.pb = width, height, pl, pb
        self.sx = (width - pl - pr) / (xmax - xmin)
        self.sy = (height - pb - pt) / (ymax - ymin)
        self.font, self.size = font, size
        self.items = []
        self.late = []  # 最後に描くもの（下地つきの文字．ほかの線の上に出す）

    def P(self, x, y):
        return self.pl + (x - self.xmin) * self.sx, self.pb + (y - self.ymin) * self.sy

    def line(self, a, b, style="solid", width=0.9, color=BLACK):
        (x1, y1), (x2, y2) = self.P(*a), self.P(*b)
        ln = Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=width)
        if DASH.get(style):
            ln.strokeDashArray = DASH[style]
        self.items.append(ln)

    def poly(self, pts, closed=False, style="solid", width=0.9, fill=None, color=BLACK):
        flat = [v for p in pts for v in self.P(*p)]
        if closed:
            g = Polygon(flat, strokeColor=color if style != "none" else None, strokeWidth=width,
                        fillColor=colors.HexColor(fill) if fill else None)
        else:
            g = PolyLine(flat, strokeColor=color, strokeWidth=width)
        if DASH.get(style):
            g.strokeDashArray = DASH[style]
        self.items.append(g)

    def dot(self, p, r=1.8, filled=True):
        x, y = self.P(*p)
        self.items.append(Circle(x, y, r, fillColor=BLACK if filled else colors.white,
                                 strokeColor=BLACK, strokeWidth=0.8))

    def text(self, x, y, s, anchor="middle"):
        """位置（pt）に文字を置く．y は文字の中心の高さ．"""
        self.items.append(String(x, y - self.size * 0.35, str(s), fontName=self.font,
                                 fontSize=self.size, textAnchor=anchor))

    def text_bg(self, x, y, s, anchor="middle"):
        """白い下地を敷いて文字を置く（線や方眼の上でも読めるように）．"""
        w = self.width_of(s)
        x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor] - 1.5
        hgt = self.size * 1.05
        self.late.append(Polygon([x0, y - hgt / 2, x0 + w + 3, y - hgt / 2, x0 + w + 3, y + hgt / 2, x0, y + hgt / 2],
                                 fillColor=colors.white, strokeColor=None, strokeWidth=0))
        self.late.append(String(x, y - self.size * 0.35, str(s), fontName=self.font, fontSize=self.size,
                                textAnchor=anchor))

    def text_at(self, p, s, dx=0.0, dy=0.0, anchor="middle"):
        x, y = self.P(*p)
        self.text(x + dx, y + dy, s, anchor)

    def width_of(self, s):
        return pdfmetrics.stringWidth(str(s), self.font, self.size)

    def drawing(self):
        d = Drawing(self.w, self.h)
        for it in self.items + self.late:
            d.add(it)
        d.hAlign = "CENTER"
        return d


def _dir_offset(c, p, center, dist):
    """点 p の名前を，図の中心 center から離れる向きに dist だけずらした位置（pt）．"""
    x, y = c.P(*p)
    cx, cy = c.P(*center)
    vx, vy = x - cx, y - cy
    n = math.hypot(vx, vy) or 1.0
    return x + vx / n * dist, y + vy / n * dist


POS = {"n": (0, 1), "s": (0, -1), "e": (1, 0), "w": (-1, 0), "ne": (0.8, 0.8), "nw": (-0.8, 0.8),
       "se": (0.8, -0.8), "sw": (-0.8, -0.8), "nne": (0.45, 0.85), "nnw": (-0.45, 0.85),
       "sse": (0.45, -0.85), "ssw": (-0.45, -0.85)}


def _point_label(c, name, p, center, pos=None, text=None, nbrs=None, offset=None):
    """点の名前を置く．pos（n，ne など）がなければ，その点から出ている線のいちばん広いすき間の
    まん中の向きに置く（線に重ならないように）．線がなければ図の中心から離れる向きに置く．"""
    s = text if text is not None else name
    d = c.size * 0.9
    x, y = c.P(*p)
    if isinstance(pos, (list, tuple)) and len(pos) == 2:
        x, y = x + float(pos[0]) * d, y + float(pos[1]) * d  # [右へ, 上へ]（文字の大きさを1とした量）
    elif pos in POS:
        x, y = x + POS[pos][0] * d, y + POS[pos][1] * d
    elif nbrs:
        angs = sorted({round(math.atan2(c.P(*q)[1] - y, c.P(*q)[0] - x), 6) for q in nbrs
                       if c.P(*q) != (x, y)})
        if not angs:
            x, y = _dir_offset(c, p, center, d)
        else:
            best, mid = -1.0, 0.0
            for i, a in enumerate(angs):
                b = angs[(i + 1) % len(angs)] + (2 * math.pi if i == len(angs) - 1 else 0)
                if b - a > best:
                    best, mid = b - a, (a + b) / 2
            x, y = x + math.cos(mid) * d, y + math.sin(mid) * d
    else:
        x, y = _dir_offset(c, p, center, d)
    if offset:
        x, y = x + float(offset[0]), y + float(offset[1])  # 最後の微調整（pt．右へ，上へ）
    c.text(x, y, s)


def neighbors(pts, items, extra_edges=()):
    """描いた線（線分・多角形・直線など）から，点ごとにつながっている点の座標を集める．"""
    nb = {}

    def add(a, b):
        if a in pts and b in pts:
            nb.setdefault(a, []).append(pts[b])
            nb.setdefault(b, []).append(pts[a])
    for a, b in extra_edges:
        add(a, b)
    for it in items:
        for key in ("segment", "line", "ray"):
            if key in it:
                add(*it[key])
        if "polygon" in it:
            ps = it["polygon"]
            for i in range(len(ps)):
                add(ps[i], ps[(i + 1) % len(ps)])
    return nb


def _arc_points(cx, cy, r, a0, a1, n=48):
    if a1 < a0:
        a1 += 360
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def draw_items(c, pts, items, center):
    """plane と graph で共通の描く部品（segment，polygon，circle など）を描く．"""
    for it in items:
        st = it.get("style", "solid")
        wd = float(it.get("width", 0.9))
        if "segment" in it:
            a, b = it["segment"]
            c.line(_pt(pts, a), _pt(pts, b), st, wd)
        elif "line" in it or "ray" in it:
            a, b = it.get("line") or it.get("ray")
            pa, pb = _pt(pts, a), _pt(pts, b)
            d = _sub(pb, pa)
            big = 10 * max(c.xmax - c.xmin, c.ymax - c.ymin)
            n = _norm(d)
            far = [pa[0] + d[0] / n * big, pa[1] + d[1] / n * big]
            start = pa if "ray" in it else [pa[0] - d[0] / n * big, pa[1] - d[1] / n * big]
            seg = _clip(start, far, c)
            if seg:
                c.line(seg[0], seg[1], st, wd)
        elif "polygon" in it:
            c.poly([_pt(pts, n) for n in it["polygon"]], True, st, wd, it.get("fill"))
        elif "circle" in it:
            ci = it["circle"]
            cen = _pt(pts, ci["center"])
            r = float(ci["radius"]) if "radius" in ci else _norm(_sub(_pt(pts, ci["through"]), cen))
            c.poly(_arc_points(cen[0], cen[1], r, 0, 360, 96), False, st, wd)
        elif "arc" in it:
            ar = it["arc"]
            cen = _pt(pts, ar["center"])
            r = float(ar["radius"]) if "radius" in ar else _norm(_sub(_pt(pts, ar["through"]), cen))
            c.poly(_arc_points(cen[0], cen[1], r, float(ar["from"]), float(ar["to"])), False, st, wd)
        elif "angle" in it:
            b, a, cc = it["angle"]
            _angle_mark(c, pts, b, a, cc, it.get("label"), int(it.get("arcs", 1)))
        elif "right_angle" in it:
            b, a, cc = it["right_angle"]
            _right_mark(c, pts, b, a, cc)
        elif "tick" in it:
            a, b = it["tick"]
            _tick_mark(c, _pt(pts, a), _pt(pts, b), int(it.get("count", 1)))
        elif "segment_label" in it:
            a, b = it["segment_label"]
            _segment_label(c, _pt(pts, a), _pt(pts, b), it["text"], center, it.get("side"))
        elif "point" in it:
            names = it["point"] if isinstance(it["point"], list) else [it["point"]]
            for n in names:
                c.dot(_pt(pts, n), filled=not it.get("open"))
        elif "label" in it:
            lb = it["label"]
            at = _pt(pts, lb["at"]) if isinstance(lb["at"], str) else [float(v) for v in lb["at"]]
            c.text_at(at, lb["text"])
        else:
            raise FigureError(f"知らない部品：{it}")


def _clip(p, q, c):
    """線分 pq を図の範囲に切り取る（Liang–Barsky）．"""
    x0, y0 = p
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, x0 - c.xmin), (dx, c.xmax - x0), (-dy, y0 - c.ymin), (dy, c.ymax - y0)):
        if pp == 0:
            if qq < 0:
                return None
            continue
        t = qq / pp
        if pp < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return [x0 + t0 * dx, y0 + t0 * dy], [x0 + t1 * dx, y0 + t1 * dy]


def _angle_mark(c, pts, b, a, cc, label, arcs):
    A = c.P(*_pt(pts, a))
    B = c.P(*_pt(pts, b))
    C = c.P(*_pt(pts, cc))
    a0 = math.degrees(math.atan2(B[1] - A[1], B[0] - A[0]))
    a1 = math.degrees(math.atan2(C[1] - A[1], C[0] - A[0]))
    sweep = (a1 - a0) % 360
    if sweep > 180:
        a0, a1, sweep = a1, a0, 360 - sweep
    r = c.size * 1.1
    for k in range(arcs):
        rr = r + k * 2.5
        arc = _arc_points(A[0], A[1], rr, a0, a0 + sweep, 24)
        c.items.append(PolyLine([v for p in arc for v in p], strokeColor=BLACK, strokeWidth=0.7))
    if label:
        mid = math.radians(a0 + sweep / 2)
        rl = r + arcs * 2.5 + c.size * 0.7
        c.text(A[0] + rl * math.cos(mid), A[1] + rl * math.sin(mid), label)


def _right_mark(c, pts, b, a, cc):
    A = c.P(*_pt(pts, a))
    B = c.P(*_pt(pts, b))
    C = c.P(*_pt(pts, cc))
    s = c.size * 0.6
    u = [(B[0] - A[0]), (B[1] - A[1])]
    v = [(C[0] - A[0]), (C[1] - A[1])]
    nu, nv = math.hypot(*u), math.hypot(*v)
    u = [u[0] / nu * s, u[1] / nu * s]
    v = [v[0] / nv * s, v[1] / nv * s]
    p1 = (A[0] + u[0], A[1] + u[1])
    p2 = (A[0] + u[0] + v[0], A[1] + u[1] + v[1])
    p3 = (A[0] + v[0], A[1] + v[1])
    c.items.append(PolyLine([*p1, *p2, *p3], strokeColor=BLACK, strokeWidth=0.7))


def _tick_mark(c, pa, pb, count):
    A, B = c.P(*pa), c.P(*pb)
    mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
    dx, dy = B[0] - A[0], B[1] - A[1]
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    nx, ny = -uy, ux
    L = 4.0
    for k in range(count):
        off = (k - (count - 1) / 2) * 3.0
        cx, cy = mx + ux * off, my + uy * off
        c.items.append(Line(cx - nx * L, cy - ny * L, cx + nx * L, cy + ny * L,
                            strokeColor=BLACK, strokeWidth=0.8))


def _segment_label(c, pa, pb, text, center, side=None):
    A, B = c.P(*pa), c.P(*pb)
    mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
    dx, dy = B[0] - A[0], B[1] - A[1]
    n = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / n, dx / n
    cx, cy = c.P(*center)
    if (mx - cx) * nx + (my - cy) * ny < 0:
        nx, ny = -nx, -ny
    if side == "in":
        nx, ny = -nx, -ny
    d = c.size * 0.55 + c.width_of(text) * 0.5 * abs(nx)
    c.text(mx + nx * d, my + ny * d, text)


def _nice_step(span, max_ticks=8):
    raw = span / max_ticks
    k = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * k >= raw:
            return m * k
    return 10 * k


def _fmt(v):
    return str(int(round(v))) if abs(v - round(v)) < 1e-9 else f"{v:g}"


# ------------------------------------------------------------------ 各種の図

def _bbox(points, extra=()):
    xs = [float(p[0]) for p in list(points.values()) + list(extra)]
    ys = [float(p[1]) for p in list(points.values()) + list(extra)]
    return min(xs), max(xs), min(ys), max(ys)


def _fit_size(spec, xspan, yspan, pad, max_w, max_h, default_mm):
    """縦横の比を保ったまま，width_mm（既定 default_mm）で描き，入らなければ小さくする．"""
    w = min(float(spec.get("width_mm", default_mm)) * mm, max_w)
    h = (w - 2 * pad) * yspan / xspan + 2 * pad
    if h > max_h:
        w = (w - 2 * pad) * (max_h - 2 * pad) / (h - 2 * pad) + 2 * pad
        h = max_h
    return w, h


def render_plane(spec, font, size, max_w, max_h):
    pts = spec.get("points", {})
    if not pts:
        raise FigureError("plane の図には points が必要")
    extra = []
    for it in spec.get("draw", []):
        if "circle" in it:
            ci = it["circle"]
            cen = _pt(pts, ci["center"])
            r = float(ci["radius"]) if "radius" in ci else _norm(_sub(_pt(pts, ci["through"]), cen))
            extra += [[cen[0] - r, cen[1] - r], [cen[0] + r, cen[1] + r]]
    x0, x1, y0, y1 = _bbox(pts, extra)
    span = max(x1 - x0, y1 - y0, 1e-9)
    m = span * 0.04
    x0, x1, y0, y1 = x0 - m, x1 + m, y0 - m, y1 + m
    pad = size * 1.8
    w, h = _fit_size(spec, x1 - x0, y1 - y0, pad, max_w, max_h, 70)
    c = Canvas2D(x0, x1, y0, y1, w, h, pad, font, size)
    center = [(x0 + x1) / 2, (y0 + y1) / 2]
    draw_items(c, pts, spec.get("draw", []), center)
    _labels(c, pts, spec, center, neighbors(pts, spec.get("draw", [])))
    return c.drawing()


def _labels(c, pts, spec, center, nbrs=None):
    show = spec.get("point_labels", True)
    pos = spec.get("label_pos", {})
    names = pts.keys() if show is True else (show or [])
    hide = set(spec.get("hide_labels", []))
    nbrs = nbrs or {}
    offs = spec.get("label_offset", {})
    for n in names:
        if n in hide:
            continue
        _point_label(c, n, _pt(pts, n), center, pos.get(n), nbrs=nbrs.get(n), offset=offs.get(n))


def render_graph(spec, font, size, max_w, max_h):
    xr = [float(v) for v in spec.get("xrange", [-5, 5])]
    yr = [float(v) for v in spec.get("yrange", [-5, 5])]
    pad = size * 1.6
    # 曲線の名前（式）は図の中に入れず，曲線が図の枠から出る所のすぐ外に置く．そのぶんの余白を足す
    labels = _function_label_spots(spec, xr, yr)
    widths = [pdfmetrics.stringWidth(str(lb["text"]), font, size) for lb in labels]
    extra = {"left": 0.0, "right": 0.0, "bottom": 0.0, "top": 0.0}
    for lb, wt in zip(labels, widths):
        if lb["side"] in ("left", "right"):
            extra[lb["side"]] = max(extra[lb["side"]], wt + size * 0.6)
        else:
            extra[lb["side"]] += size * 1.3
    pl, pr = pad + extra["left"], pad + extra["right"]
    pb, pt = pad + extra["bottom"], pad + extra["top"]
    w = min(float(spec.get("width_mm", 70)) * mm + extra["left"] + extra["right"], max_w)
    if spec.get("aspect") == "auto" or spec.get("height_mm"):
        h = float(spec.get("height_mm", (w - pl - pr) / mm * 0.75)) * mm + extra["bottom"] + extra["top"]
    else:
        h = (w - pl - pr) * (yr[1] - yr[0]) / (xr[1] - xr[0]) + pb + pt
    if h > max_h:
        if spec.get("aspect") == "auto":
            h = max_h
        else:
            w = (w - pl - pr) * (max_h - pb - pt) / (h - pb - pt) + pl + pr
            h = max_h
    c = Canvas2D(xr[0], xr[1], yr[0], yr[1], w, h, (pl, pr, pb, pt), font, size)
    pts = {k: [float(v) for v in p] for k, p in spec.get("points", {}).items()}
    # 方眼
    if spec.get("grid"):
        gs = float(spec.get("grid_step", 1))
        gx = math.ceil(xr[0] / gs) * gs
        while gx <= xr[1] + 1e-9:
            c.line([gx, yr[0]], [gx, yr[1]], width=0.3, color=LIGHT)
            gx += gs
        gy = math.ceil(yr[0] / gs) * gs
        while gy <= yr[1] + 1e-9:
            c.line([xr[0], gy], [xr[1], gy], width=0.3, color=LIGHT)
            gy += gs
    # 塗りつぶし
    for fb in spec.get("fill_between", []):
        fu = compile_expr(fb.get("upper", "0"))
        fl = compile_expr(fb.get("lower", "0"))
        a, b = [float(v) for v in fb["domain"]]
        n = 120
        xs = [a + (b - a) * k / n for k in range(n + 1)]
        try:
            top = [[x, _clamp(fu(x), yr)] for x in xs]
            bot = [[x, _clamp(fl(x), yr)] for x in reversed(xs)]
        except (ValueError, ZeroDivisionError, OverflowError) as e:
            raise FigureError(f"fill_between の式を domain の範囲で計算できない：{e}")
        c.poly(top + bot, True, "none", 0, fb.get("fill", "#E6E6E6"))
    # 軸
    if spec.get("axes", True):
        ox = 0.0 if xr[0] <= 0 <= xr[1] else xr[0]
        oy = 0.0 if yr[0] <= 0 <= yr[1] else yr[0]
        c.line([xr[0], oy], [xr[1], oy], width=0.8)
        c.line([ox, yr[0]], [ox, yr[1]], width=0.8)
        _arrow(c, c.P(xr[1], oy), 0)
        _arrow(c, c.P(ox, yr[1]), 90)
        ex, ey = c.P(xr[1], oy)
        c.text(ex + size * 0.6, ey - size * 0.7, spec.get("xlabel", "x"))
        ex, ey = c.P(ox, yr[1])
        c.text(ex + size * 0.7, ey + size * 0.2, spec.get("ylabel", "y"))
        if ox == 0 and oy == 0 and spec.get("origin_label", True):
            x, y = c.P(0, 0)
            c.text(x - size * 0.6, y - size * 0.7, "O")
        _axis_ticks(c, spec, xr, yr, ox, oy)
    # 曲線
    for fn in spec.get("functions", []):
        f = compile_expr(fn["expr"])
        a, b = [float(v) for v in fn.get("domain", xr)]
        n = int(fn.get("samples", 400))
        seg = []
        for k in range(n + 1):
            x = a + (b - a) * k / n
            try:
                y = f(x)
                ok = isinstance(y, (int, float)) and math.isfinite(y) and yr[0] - 1e-9 <= y <= yr[1] + 1e-9
            except (ValueError, ZeroDivisionError, OverflowError):
                ok = False
            if ok:
                seg.append([x, y])
            else:
                if len(seg) > 1:
                    c.poly(seg, False, fn.get("style", "solid"), float(fn.get("width", 1.1)))
                seg = []
        if len(seg) > 1:
            c.poly(seg, False, fn.get("style", "solid"), float(fn.get("width", 1.1)))

    _draw_function_labels(c, labels, widths, xr, yr)
    center = [(xr[0] + xr[1]) / 2, (yr[0] + yr[1]) / 2]
    draw_items(c, pts, spec.get("draw", []), center)
    for n, p in pts.items():
        if n in spec.get("hide_points", []):
            continue
        c.dot(p)
    if pts:
        spec2 = dict(spec)
        spec2.setdefault("point_labels", True)
        _labels(c, pts, spec2, center)
    return c.drawing()


def _function_label_spots(spec, xr, yr):
    """曲線の名前（label）を置く場所を決める．曲線が図の枠から出る所（定義域の右端に近い方）を探し，
    その辺（上・下・右・左）と位置を返す．名前は図の枠の外に置く（図の中に式を入れない）．"""
    out = []
    for fn in spec.get("functions", []):
        if not fn.get("label"):
            continue
        f = compile_expr(fn["expr"])
        a, b = [float(v) for v in fn.get("domain", xr)]
        n = 400
        last = None
        for k in range(n, -1, -1):
            x = a + (b - a) * k / n
            try:
                y = f(x)
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            if isinstance(y, (int, float)) and math.isfinite(y) and yr[0] - 1e-9 <= y <= yr[1] + 1e-9:
                last = (x, y)
                break
        if last is None:
            continue
        x, y = last
        ys, xs = yr[1] - yr[0], xr[1] - xr[0]
        if "label_side" in fn:
            side = fn["label_side"]
        elif x >= xr[1] - xs * 0.03:
            side = "right"  # 右の端（右上・右下の角も）から出る曲線は右に置く
        elif y >= yr[1] - ys * 0.03:
            side = "top"
        elif y <= yr[0] + ys * 0.03:
            side = "bottom"
        elif x <= xr[0] + xs * 0.03:
            side = "left"
        else:
            side = "right"
        out.append({"text": fn["label"], "side": side, "x": x, "y": y})
    return out


def _draw_function_labels(c, labels, widths, xr, yr):
    """曲線の名前を図の枠の外に置く．上・下に置く名前が重なるときは段を分ける．"""
    size = c.size
    rows = {"top": [], "bottom": []}
    for lb, wt in zip(labels, widths):
        px, py = c.P(lb["x"], lb["y"])
        if lb["side"] in ("top", "bottom"):
            row = 0
            while any(abs(px - qx) < (wt + qw) / 2 + size * 0.5 for qx, qw, r in rows[lb["side"]] if r == row):
                row += 1
            rows[lb["side"]].append((px, wt, row))
            if lb["side"] == "top":
                _, by = c.P(xr[0], yr[1])
                ty = by + size * (0.9 + 1.3 * row)
            else:
                _, by = c.P(xr[0], yr[0])
                ty = by - size * (0.9 + 1.3 * row)
            tx = min(max(px, wt / 2), c.w - wt / 2)
            c.late.append(String(tx, ty - size * 0.35, str(lb["text"]), fontName=c.font, fontSize=size,
                                 textAnchor="middle"))
        else:
            if lb["side"] == "right":
                bx, _ = c.P(xr[1], 0)
                tx, anchor = bx + size * 0.4, "start"
            else:
                bx, _ = c.P(xr[0], 0)
                tx, anchor = bx - size * 0.4, "end"
            c.late.append(String(tx, py - size * 0.35, str(lb["text"]), fontName=c.font, fontSize=size,
                                 textAnchor=anchor))


def _clamp(v, r):
    return max(r[0], min(r[1], v))


def _arrow(c, at, deg):
    x, y = at
    L, W = 6.0, 3.0
    a = math.radians(deg)
    bx, by = x - L * math.cos(a), y - L * math.sin(a)
    nx, ny = -math.sin(a) * W, math.cos(a) * W
    c.items.append(Polygon([x, y, bx + nx, by + ny, bx - nx, by - ny], fillColor=BLACK,
                           strokeColor=BLACK, strokeWidth=0.5))


def _axis_ticks(c, spec, xr, yr, ox, oy):
    """目盛りと目盛りの数字．数字どうしが重ならない間隔を，図の大きさと文字の大きさから決める．"""
    ticks = spec.get("ticks", "auto")
    if ticks is False or ticks == "none":
        return
    size = c.size
    for axis, (lo, hi) in (("x", xr), ("y", yr)):
        length = (hi - lo) * (c.sx if axis == "x" else c.sy)
        fixed = spec.get(f"{axis}_tick") or (ticks if isinstance(ticks, (int, float)) else None)
        if fixed:
            step = float(fixed)
        else:
            room = size * (2.2 if axis == "x" else 1.5)
            step = _nice_step(hi - lo, max(2, int(length / room)))
        v = math.ceil(lo / step) * step
        while v <= hi - step * 0.3 + 1e-9:
            if abs(v) > 1e-9:
                if axis == "x":
                    x, y = c.P(v, oy)
                    c.items.append(Line(x, y - 2.5, x, y + 2.5, strokeColor=BLACK, strokeWidth=0.6))
                    c.text(x, y - size * 0.9, _fmt(v))
                else:
                    x, y = c.P(ox, v)
                    c.items.append(Line(x - 2.5, y, x + 2.5, y, strokeColor=BLACK, strokeWidth=0.6))
                    c.text(x - size * 0.4, y, _fmt(v), anchor="end")
            v += step


def render_numberline(spec, font, size, max_w, max_h):
    lo, hi = [float(v) for v in spec.get("range", [-5, 5])]
    pad = size * 1.6
    w = min(float(spec.get("width_mm", 100)) * mm, max_w)
    levels = max([int(iv.get("level", 1)) for iv in spec.get("intervals", [])] or [0])
    h = size * (3.2 + 1.2 * levels)
    c = Canvas2D(lo, hi, 0, 1, w, h, pad, font, size)
    base = size * 1.6
    x0, _ = c.P(lo, 0)
    x1, _ = c.P(hi, 0)
    c.items.append(Line(x0 - pad * 0.6, base, x1 + pad * 0.6, base, strokeColor=BLACK, strokeWidth=0.9))
    _arrow(c, (x1 + pad * 0.6, base), 0)
    step = float(spec.get("tick", 1))
    lab = float(spec.get("label_every", step))
    v = math.ceil(lo / step) * step
    while v <= hi + 1e-9:
        x, _ = c.P(v, 0)
        c.items.append(Line(x, base - 3, x, base + 3, strokeColor=BLACK, strokeWidth=0.7))
        if abs((v / lab) - round(v / lab)) < 1e-9:
            c.text(x, base - size * 0.95, _fmt(v))
        v += step
    for iv in spec.get("intervals", []):
        lvl = int(iv.get("level", 1))
        y = base + size * 0.9 * lvl
        a = iv.get("from")
        b = iv.get("to")
        xa = c.P(float(a), 0)[0] if a is not None else x0 - pad * 0.4
        xb = c.P(float(b), 0)[0] if b is not None else x1 + pad * 0.4
        c.items.append(Line(xa, y, xb, y, strokeColor=BLACK, strokeWidth=1.6))
        for val, x, op in ((a, xa, iv.get("from_open")), (b, xb, iv.get("to_open"))):
            if val is None:
                continue
            c.items.append(Line(x, base, x, y, strokeColor=BLACK, strokeWidth=0.7))
            c.items.append(Circle(x, y, 2.6, fillColor=colors.white if op else BLACK,
                                  strokeColor=BLACK, strokeWidth=0.9))
    for p in spec.get("points", []):
        x, _ = c.P(float(p["x"]), 0)
        c.items.append(Circle(x, base, 2.4, fillColor=colors.white if p.get("open") else BLACK,
                              strokeColor=BLACK, strokeWidth=0.9))
        if p.get("label"):
            c.text(x, base + size * 0.9, p["label"])
    return c.drawing()


def render_stats(spec, font, size, max_w, max_h):
    chart = spec.get("chart", "bar")
    w = min(float(spec.get("width_mm", 90)) * mm, max_w)
    h = min(float(spec.get("height_mm", 60)) * mm, max_h)
    left = size * 3.2
    bottom = size * (3.2 if spec.get("xlabel") else 2.2)
    top, right = size * 1.4, size * 1.0
    items = []
    pw, ph = w - left - right, h - bottom - top

    def T(x, y, s, anchor="middle"):
        items.append(String(x, y - size * 0.35, str(s), fontName=font, fontSize=size, textAnchor=anchor))

    if chart in ("bar", "histogram"):
        if chart == "bar":
            cats = [str(x) for x in spec["categories"]]
            vals = [float(v) for v in spec["values"]]
        else:
            edges = [float(v) for v in spec["bins"]]
            vals = [float(v) for v in spec["counts"]]
            if len(edges) != len(vals) + 1:
                raise FigureError("histogram は bins（区切り）が counts より1つ多い必要がある")
        ymax = float(spec.get("ymax", 0)) or max(vals) * 1.15 or 1
        step = float(spec.get("y_tick", 0)) or _nice_step(ymax, 6)
        ymax = math.ceil(ymax / step) * step
        sy = ph / ymax
        X0, Y0 = left, bottom
        items.append(Line(X0, Y0, X0 + pw, Y0, strokeColor=BLACK, strokeWidth=0.8))
        items.append(Line(X0, Y0, X0, Y0 + ph, strokeColor=BLACK, strokeWidth=0.8))
        v = step
        lab = float(spec.get("y_label_every", 0)) or _label_step(step, sy, size * 1.3)
        while v <= ymax + 1e-9:
            y = Y0 + v * sy
            items.append(Line(X0, y, X0 + pw, y, strokeColor=LIGHT, strokeWidth=0.4))
            if _on_step(v, lab):
                T(X0 - size * 0.3, y, _fmt(v), "end")
            v += step
        T(X0 - size * 0.3, Y0, "0", "end")
        if chart == "bar":
            n = len(vals)
            slot = pw / n
            bw = slot * 0.6
            for i, (cat, val) in enumerate(zip(cats, vals)):
                x = X0 + slot * i + (slot - bw) / 2
                items.append(Polygon([x, Y0, x + bw, Y0, x + bw, Y0 + val * sy, x, Y0 + val * sy],
                                     fillColor=LIGHT, strokeColor=BLACK, strokeWidth=0.7))
                T(X0 + slot * (i + 0.5), Y0 - size * 0.9, cat)
        else:
            lo, hi = edges[0], edges[-1]
            sx = pw / (hi - lo)
            for i, val in enumerate(vals):
                xa, xb = X0 + (edges[i] - lo) * sx, X0 + (edges[i + 1] - lo) * sx
                items.append(Polygon([xa, Y0, xb, Y0, xb, Y0 + val * sy, xa, Y0 + val * sy],
                                     fillColor=LIGHT, strokeColor=BLACK, strokeWidth=0.7))
            every = max(1, math.ceil(size * 2.2 / ((edges[1] - edges[0]) * sx)))
            for i, e in enumerate(edges):
                if i % every == 0:
                    T(X0 + (e - lo) * sx, Y0 - size * 0.9, _fmt(e))
    elif chart in ("box", "scatter"):
        if chart == "box":
            boxes = spec["boxes"]
            summ = []
            for b in boxes:
                if "data" in b:
                    summ.append(_five(sorted(float(v) for v in b["data"])))
                else:
                    summ.append([float(b[k]) for k in ("min", "q1", "median", "q3", "max")])
            lo = float(spec.get("xmin", min(s[0] for s in summ)))
            hi = float(spec.get("xmax", max(s[4] for s in summ)))
        else:
            pts = [[float(a), float(b)] for a, b in spec["points"]]
            lo = float(spec.get("xmin", min(p[0] for p in pts)))
            hi = float(spec.get("xmax", max(p[0] for p in pts)))
        step = float(spec.get("x_tick", 0)) or _nice_step(hi - lo, 6)
        lo, hi = _pad_range(lo, hi, step, chart == "scatter" and "xmin" not in spec,
                            chart == "scatter" and "xmax" not in spec)
        sx = pw / (hi - lo)
        X0, Y0 = left, bottom
        items.append(Line(X0, Y0, X0 + pw, Y0, strokeColor=BLACK, strokeWidth=0.8))
        # 目盛りは step ごと（x_tick）．数字は重ならない間隔で，切りのよい値（step の 1，2，5，10…倍）にだけ付ける
        lab = float(spec.get("x_label_every", 0)) or _label_step(step, sx, size * 2.2)
        v = lo
        while v <= hi + 1e-9:
            x = X0 + (v - lo) * sx
            if spec.get("grid"):
                items.append(Line(x, Y0, x, Y0 + ph, strokeColor=LIGHT, strokeWidth=0.4))
            on_label = abs(v / lab - round(v / lab)) < 1e-6
            tl = 3.5 if on_label else 2.0
            items.append(Line(x, Y0 - tl, x, Y0 + tl, strokeColor=BLACK, strokeWidth=0.6))
            if on_label:
                T(x, Y0 - size * 0.9, _fmt(v))
            v += step
        if chart == "box":
            n = len(summ)
            slot = ph / n
            for i, (s, b) in enumerate(zip(summ, boxes)):
                yc = Y0 + ph - slot * (i + 0.5)
                bh = min(slot * 0.5, size * 2.2)
                X = [X0 + (val - lo) * sx for val in s]
                items.append(Line(X[0], yc, X[1], yc, strokeColor=BLACK, strokeWidth=0.8))
                items.append(Line(X[3], yc, X[4], yc, strokeColor=BLACK, strokeWidth=0.8))
                for xv in (X[0], X[4]):
                    items.append(Line(xv, yc - bh * 0.3, xv, yc + bh * 0.3, strokeColor=BLACK, strokeWidth=0.8))
                items.append(Polygon([X[1], yc - bh / 2, X[3], yc - bh / 2, X[3], yc + bh / 2, X[1], yc + bh / 2],
                                     fillColor=colors.white, strokeColor=BLACK, strokeWidth=0.8))
                items.append(Line(X[2], yc - bh / 2, X[2], yc + bh / 2, strokeColor=BLACK, strokeWidth=1.0))
                if b.get("label"):
                    T(X0 - size * 0.3, yc, b["label"], "end")
        else:
            ylo = float(spec.get("ymin", min(p[1] for p in pts)))
            yhi = float(spec.get("ymax", max(p[1] for p in pts)))
            ystep = float(spec.get("y_tick", 0)) or _nice_step(yhi - ylo, 6)
            ylo, yhi = _pad_range(ylo, yhi, ystep, "ymin" not in spec, "ymax" not in spec)
            sy = ph / (yhi - ylo)
            items.append(Line(X0, Y0, X0, Y0 + ph, strokeColor=BLACK, strokeWidth=0.8))
            v = ylo
            lab = float(spec.get("y_label_every", 0)) or _label_step(ystep, sy, size * 1.3)
            while v <= yhi + 1e-9:
                y = Y0 + (v - ylo) * sy
                if spec.get("grid"):
                    items.append(Line(X0, y, X0 + pw, y, strokeColor=LIGHT, strokeWidth=0.4))
                items.append(Line(X0 - 2.5, y, X0 + 2.5, y, strokeColor=BLACK, strokeWidth=0.6))
                if _on_step(v, lab):
                    T(X0 - size * 0.4, y, _fmt(v), "end")
                v += ystep
            for p in pts:
                items.append(Circle(X0 + (p[0] - lo) * sx, Y0 + (p[1] - ylo) * sy, 2.0,
                                    fillColor=BLACK, strokeColor=BLACK))
    else:
        raise FigureError(f"未対応のグラフ：{chart}（bar，histogram，box，scatter）")
    if spec.get("xlabel"):
        T(left + pw / 2, size * 0.7, spec["xlabel"])
    if spec.get("ylabel"):
        T(left, h - size * 0.6, spec["ylabel"], "start")
    d = Drawing(w, h)
    for it in items:
        d.add(it)
    d.hAlign = "CENTER"
    return d


def _label_step(step, scale, room):
    """数字を付ける間隔：step の 1，2，5，10，20，50…倍のうち，数字どうしが room（pt）以上離れる最小のもの．"""
    m = 1
    while True:
        for f in (1, 2, 5):
            if f * m * step * scale >= room:
                return f * m * step
        m *= 10


def _pad_range(lo, hi, step, pad_lo, pad_hi):
    """目盛りの切りのよい値にそろえる．点が軸の上に乗らないよう，必要なら1目盛り広げる．"""
    a, b = math.floor(lo / step) * step, math.ceil(hi / step) * step
    if pad_lo and abs(a - lo) < 1e-9:
        a -= step
    if pad_hi and abs(b - hi) < 1e-9:
        b += step
    return a, b


def _five(xs):
    """五数要約（最小値，第1四分位数，中央値，第3四分位数，最大値）．
    日本の高校の教科書の決め方（データを半分に分け，それぞれの中央値）にする．"""
    def med(a):
        n = len(a)
        return a[n // 2] if n % 2 else (a[n // 2 - 1] + a[n // 2]) / 2
    n = len(xs)
    lower = xs[: n // 2]
    upper = xs[(n + 1) // 2:]
    return [xs[0], med(lower), med(xs), med(upper), xs[-1]]


# ------------------------------------------------------------------ 立体

K_OBL, A_OBL = 0.5, math.radians(40)


def solid_points(spec):
    """立体の頂点の3D座標（名前 → [x, y, z]）と，面（頂点名のリスト）を返す．
    x：右，y：奥，z：上．面は外から見て反時計回り．"""
    shape = spec.get("shape", "cuboid")
    names = spec.get("labels")
    if shape == "cuboid":
        a, b, cz = [float(v) for v in spec.get("size", [4, 3, 2])]
        # 上の面 ABCD（手前左から反時計回り），下の面 EFGH（A の真下が E）
        P = [[0, 0, cz], [a, 0, cz], [a, b, cz], [0, b, cz], [0, 0, 0], [a, 0, 0], [a, b, 0], [0, b, 0]]
        names = names or list("ABCDEFGH")
        faces = [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    elif shape in ("prism", "pyramid"):
        base = spec.get("base")
        if base:
            base = [[float(x), float(y)] for x, y in base]
        else:
            n = int(spec.get("sides", 3))
            r = float(spec.get("radius", 2))
            rot = math.radians(float(spec.get("rotate", -90)))
            base = [[r * math.cos(rot + 2 * math.pi * k / n), r * math.sin(rot + 2 * math.pi * k / n)]
                    for k in range(n)]
        # 底面を反時計回り（上から見て）にそろえる
        area = sum(base[i][0] * base[(i + 1) % len(base)][1] - base[(i + 1) % len(base)][0] * base[i][1]
                   for i in range(len(base)))
        if area < 0:
            base = base[::-1]
        n = len(base)
        hgt = float(spec.get("height", 3))
        if shape == "prism":
            P = [[x, y, hgt] for x, y in base] + [[x, y, 0] for x, y in base]
            top = list(range(n))
            bot = list(range(n, 2 * n))
            # 側面は外から見て反時計回り（法線が外向き）になる順に並べる
            faces = [top, bot[::-1]] + [[(i + 1) % n, i, n + i, n + (i + 1) % n] for i in range(n)]
            default = [chr(ord("A") + i) for i in range(2 * n)]
        else:
            apex = spec.get("apex")
            cx = sum(p[0] for p in base) / n
            cy = sum(p[1] for p in base) / n
            apex = [float(v) for v in apex] if apex else [cx, cy, hgt]
            P = [apex] + [[x, y, 0] for x, y in base]
            faces = [[k for k in range(n, 0, -1)]] + [[0, i + 1, (i + 1) % n + 1] for i in range(n)]
            default = ["O"] + [chr(ord("A") + i) for i in range(n)]
        names = names or default
    else:
        return {}, []
    pts = {names[i]: P[i] for i in range(len(P))}
    return pts, [[names[i] for i in f] for f in faces]


def _project(p):
    x, y, z = p
    return [x + K_OBL * y * math.cos(A_OBL), z + K_OBL * y * math.sin(A_OBL)]


def render_solid(spec, font, size, max_w, max_h):
    shape = spec.get("shape", "cuboid")
    if shape in ("cylinder", "cone", "sphere"):
        return _render_round(spec, font, size, max_w, max_h)
    pts3, faces = solid_points(spec)
    if not faces:
        raise FigureError(f"未対応の立体：{shape}（cuboid，prism，pyramid，cylinder，cone，sphere）")
    view = [K_OBL * math.cos(A_OBL), -1.0, K_OBL * math.sin(A_OBL)]
    visible = []
    for f in faces:
        p0, p1, p2 = pts3[f[0]], pts3[f[1]], pts3[f[2]]
        u, v = _sub(p1, p0), _sub(p2, p0)
        nrm = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        visible.append(_dot(nrm, view) > 1e-9)
    edges = {}
    for f, vis in zip(faces, visible):
        for i in range(len(f)):
            e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
            edges[e] = edges.get(e, False) or vis
    pts2 = {k: _project(p) for k, p in pts3.items()}
    x0, x1, y0, y1 = _bbox(pts2)
    span = max(x1 - x0, y1 - y0)
    m = span * 0.04
    x0, x1, y0, y1 = x0 - m, x1 + m, y0 - m, y1 + m
    pad = size * 1.8
    w, h = _fit_size(spec, x1 - x0, y1 - y0, pad, max_w, max_h, 60)
    c = Canvas2D(x0, x1, y0, y1, w, h, pad, font, size)
    for (a, b), vis in edges.items():
        c.line(pts2[a], pts2[b], "solid" if vis else "dashed", 0.9)
    # 追加の線（対角線など）は3D座標から投影して描く
    extra = spec.get("draw", [])
    center = [(x0 + x1) / 2, (y0 + y1) / 2]
    draw_items(c, pts2, extra, center)
    if shape == "cuboid":
        # 直方体の内側にくる頂点（手前の上の右 B と，奥の下の左 H）は，
        # B は上の面の中（頂点のすぐ上の少し左），H は手前の面の中（頂点の右下）に置く（label_pos で変えられる）
        names = spec.get("labels") or list("ABCDEFGH")
        spec = dict(spec)
        spec["label_pos"] = dict({names[1]: "nnw", names[7]: "se"}, **spec.get("label_pos", {}))
        spec["label_offset"] = dict({names[1]: [0, -5], names[7]: [-3, 0]}, **spec.get("label_offset", {}))
    _labels(c, pts2, spec, center, neighbors(pts2, extra, edges.keys()))
    return c.drawing()


def _render_round(spec, font, size, max_w, max_h):
    shape = spec["shape"]
    r = float(spec.get("radius", 2))
    hgt = float(spec.get("height", 3)) if shape != "sphere" else 2 * r
    ry = r * float(spec.get("ellipse", 0.32))
    x0, x1 = -r, r
    y0 = -ry if shape != "sphere" else -r
    y1 = hgt + (ry if shape == "cylinder" else 0) if shape != "sphere" else r
    span = max(x1 - x0, y1 - y0)
    m = span * 0.05
    x0, x1, y0, y1 = x0 - m, x1 + m, y0 - m, y1 + m
    pad = size * 1.3
    w, h = _fit_size(spec, x1 - x0, y1 - y0, pad, max_w, max_h, 55)
    c = Canvas2D(x0, x1, y0, y1, w, h, pad, font, size)

    def ell(cy, a0, a1, style):
        n = 60
        pts = [[r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))] for k in range(n + 1)]
        c.poly(pts, False, style, 0.9)

    if shape == "sphere":
        c.poly([[r * math.cos(t / 60 * 2 * math.pi), r * math.sin(t / 60 * 2 * math.pi)] for t in range(61)])
        ell(0, 180, 360, "solid")
        ell(0, 0, 180, "dashed")
        pts = {"O": [0, 0]}
    else:
        ell(0, 180, 360, "solid")
        ell(0, 0, 180, "dashed")
        if shape == "cylinder":
            ell(hgt, 0, 360, "solid")
            c.line([-r, 0], [-r, hgt])
            c.line([r, 0], [r, hgt])
            pts = {"O": [0, 0], "O'": [0, hgt]}
        else:
            c.line([-r, 0], [0, hgt])
            c.line([r, 0], [0, hgt])
            pts = {"O": [0, 0], "A": [0, hgt]}
    extra_pts = {k: [float(v) for v in p] for k, p in spec.get("points", {}).items()}
    pts.update(extra_pts)
    if spec.get("show_center", True):
        c.dot(pts["O"], r=1.4)
    center = [0.0, (y0 + y1) / 2]
    draw_items(c, pts, spec.get("draw", []), center)
    if spec.get("point_labels", True):
        names = [n for n in pts if n in (spec.get("labels") or pts.keys())]
        dflt = {"O": "se"} if shape == "sphere" else {"O": "s", "O'": "n", "A": "n"}
        for n in names:
            _point_label(c, n, pts[n], center, spec.get("label_pos", {}).get(n, dflt.get(n)))
    return c.drawing()


# ------------------------------------------------------------------ 読み取れるかのチェック

def _on_step(v, step):
    return abs(v / step - round(v / step)) < 1e-6


def readability(spec):
    """統計のグラフで，問題を解くのに読み取る値が目盛り（方眼）の上に乗っているかを調べ，
    乗っていない値の説明のリストを返す．値を問題文や図に書いてある場合は "values_given": true にする．"""
    if spec.get("kind") != "stats" or spec.get("values_given"):
        return []
    chart = spec.get("chart", "bar")
    bad = []
    if chart in ("bar", "histogram"):
        vals = [float(v) for v in (spec.get("values") if chart == "bar" else spec.get("counts", []))]
        if not vals:
            return []
        ymax = float(spec.get("ymax", 0)) or max(vals) * 1.15 or 1
        step = float(spec.get("y_tick", 0)) or _nice_step(ymax, 6)
        off = [_fmt(v) for v in vals if not _on_step(v, step)]
        if off:
            bad.append(f"度数・値 {off} が縦の目盛り（{_fmt(step)}ごと）の上にない．y_tick を細かくする")
    elif chart == "box":
        summ = []
        for b in spec.get("boxes", []):
            if "data" in b:
                summ += _five(sorted(float(v) for v in b["data"]))
            else:
                summ += [float(b[k]) for k in ("min", "q1", "median", "q3", "max")]
        if summ:
            lo = float(spec.get("xmin", min(summ)))
            hi = float(spec.get("xmax", max(summ)))
            step = float(spec.get("x_tick", 0)) or _nice_step(hi - lo, 6)
            off = sorted({_fmt(v) for v in summ if not _on_step(v, step)})
            if off:
                bad.append(f"箱ひげ図の値（最小値・四分位数・中央値・最大値）{off} が目盛り（{_fmt(step)}ごと）の上にない．"
                           "x_tick を細かくし grid を付けるか，データを変える")
    elif chart == "scatter":
        pts = [[float(a), float(b)] for a, b in spec.get("points", [])]
        if pts:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            xstep = float(spec.get("x_tick", 0)) or _nice_step(max(xs) - min(xs), 6)
            ystep = float(spec.get("y_tick", 0)) or _nice_step(max(ys) - min(ys), 6)
            off = [f"({_fmt(x)}, {_fmt(y)})" for x, y in pts if not (_on_step(x, xstep) and _on_step(y, ystep))]
            if off:
                bad.append(f"散布図の点 {off} が目盛りの上にない．x_tick・y_tick を細かくする")
    return bad


# ------------------------------------------------------------------ 入口

RENDER = {"plane": render_plane, "graph": render_graph, "numberline": render_numberline,
          "stats": render_stats, "solid": render_solid}


def resolve(spec, registry):
    """"extends" を使った図（解説で補助線を足すなど）を，元の図と合わせた1つの図にする．"""
    if "extends" not in spec:
        return spec
    base_id = spec["extends"]
    if base_id not in registry:
        raise FigureError(f"extends の図 {base_id} が見つからない（問題JSONを figures_from で指定したか確認）")
    base = copy.deepcopy(resolve(registry[base_id], registry))
    for k, v in spec.items():
        if k in ("extends", "add", "add_points", "add_functions", "add_checks", "id"):
            continue
        base[k] = copy.deepcopy(v)
    base.setdefault("draw", [])
    base["draw"] += copy.deepcopy(spec.get("add", []))
    if spec.get("add_points"):
        base.setdefault("points", {}).update(copy.deepcopy(spec["add_points"]))
    if spec.get("add_functions"):
        base.setdefault("functions", []).extend(copy.deepcopy(spec["add_functions"]))
    if spec.get("add_checks"):
        base.setdefault("checks", []).extend(copy.deepcopy(spec["add_checks"]))
    base["id"] = spec.get("id", base_id + "+")
    return base


def render(spec, font, size, max_w, max_h):
    kind = spec.get("kind")
    if kind not in RENDER:
        raise FigureError(f"未対応の図の種類：{kind}（plane，graph，numberline，stats，solid）")
    return RENDER[kind](spec, font, size, max_w, max_h)
