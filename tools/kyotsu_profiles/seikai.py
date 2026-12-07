"""正解表PDF（大学入試センター）から，大問ごとの配点・設問数・解答数・全部正解型の数を取り出す．"""
import re, unicodedata, pdfplumber

def N(s):
    return unicodedata.normalize("NFKC", s or "").replace(" ", "").replace("\n", "")

def count_answers(cell):
    c = N(cell)
    if not c:
        return 0
    m = re.fullmatch(r"(\d+)-(\d+)", c)
    if m:  # 「24-25」＝解答番号2つ（順序を問わない）
        return int(m.group(2)) - int(m.group(1)) + 1
    return len([x for x in re.split(r"[,，、]", c) if x])  # 「ア,イ,ウ」＝3つ

def parse(path):
    """{範囲名: {"full": 満点, "sections": [{name, points, questions, answers, all_or_nothing}]}}"""
    out = {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = N(page.extract_text())
            m = re.search(r"出題範囲:(.+?)\((\d+)点満点\)", text) or re.search(r"^Ⓛ?(.+?)\((\d+)点満点\)", text)
            name, full = (m.group(1), int(m.group(2))) if m else ("", 0)
            secs = {}
            order = []
            for t in page.extract_tables():
                head = [N(c) for c in t[0]]
                starts = [i for i, h in enumerate(head) if h.startswith("問題")]
                for bi, s in enumerate(starts):
                    e = starts[bi + 1] if bi + 1 < len(starts) else len(head)
                    cols = head[s:e]
                    ia = next(i for i, h in enumerate(cols) if h.startswith("解答"))
                    ip = next(i for i, h in enumerate(cols) if h.startswith("配点"))
                    ic = next((i for i, h in enumerate(cols) if h.startswith("正解")), None)
                    iq = next((i for i, h in enumerate(cols) if h.startswith("設問")), None)
                    cur = None; qkey = None
                    for row in t[1:]:
                        cells = (list(row) + [None] * len(head))[s:e]
                        c0 = N(cells[0])
                        mm = re.match(r"第(\d+)問\((\d+)\)", c0)
                        if mm:
                            cur = "第%s問" % mm.group(1)
                            if cur not in secs:
                                secs[cur] = {"name": cur, "points": int(mm.group(2)), "questions": set(), "answers": 0, "all_or_nothing": 0,
                                             "keys": []}
                                order.append(cur)
                        if cur is None:
                            continue
                        sec = secs[cur]
                        if iq is not None:
                            parts = [N(x) for x in cells[iq:ia] if N(x)]
                            if parts:
                                # 「A」「1」のように分かれているときは，前の部分を引き継ぐ
                                if len(parts) == 1 and iq + 1 < ia and N(cells[iq]) == "" and qkey:
                                    qkey = (qkey[0], parts[0])
                                elif len(parts) == 1 and iq + 1 < ia and not parts[0].isdigit():
                                    qkey = (parts[0], "")
                                else:
                                    qkey = tuple(parts) if len(parts) > 1 else ((qkey[0] if qkey and iq + 1 < ia else ""), parts[0])
                                sec["questions"].add(qkey)
                        n = count_answers(cells[ia])
                        if n and ic is not None:  # 解答番号と正解（選択肢と突き合わせる）
                            sec["keys"].append((N(cells[ia]), N(cells[ic])))
                        sec["answers"] += n
                        if "*" in N(cells[ip]) and n:
                            sec["all_or_nothing"] += 1
            for k in order:
                secs[k]["questions"] = len(secs[k]["questions"])
            if name in out:  # 2ページにまたがる正解表
                out[name]["sections"] += [secs[k] for k in order]
            else:
                out[name] = {"full": full, "sections": [secs[k] for k in order]}
    return out

if __name__ == "__main__":
    import sys, json
    for p in sys.argv[1:]:
        r = parse(p)
        for name, v in r.items():
            tot = sum(s["points"] for s in v["sections"])
            print(p.split("/")[-1], name, v["full"], "合計", tot, "OK" if tot == v["full"] else "NG",
                  [(s["name"], s["points"], s["questions"], s["answers"], s["all_or_nothing"]) for s in v["sections"]])
