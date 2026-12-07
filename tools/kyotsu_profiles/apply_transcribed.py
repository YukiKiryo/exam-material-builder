#!/usr/bin/env python3
"""ページ画像を読んで書き起こした問題文から指標を出し，プロファイルJSONの metrics を置き換える．

使い方:
    python3 apply_transcribed.py <書き起こしのフォルダ> <プロファイルのフォルダ> [slug ...] [--basis <基準データのフォルダ>]

--basis を付けると，基準データの問題JSON（共テ_R8_数学IA_第1問_問題.json など）がある大問はそれで測る
（作った問題と同じ形・同じ数え方になる）．なければ書き起こしで測る．

書き起こしのファイル名は <slug>_r<年度>_<大問番号>.txt（例 math1a_r7_1.txt）．
書式は difficulty_stats.py の reference と同じ（#本文／#設問，小問は「(1)」で始める，
式は $…$，選択肢の行は「① 」で始める，図表は［図…］［表…］と要約）．
書き起こしは試験問題の本文なので，リポジトリには入れない．数値だけをJSONに残す．
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "plugins", "exam-material-builder", "skills",
                                "exam-material-builder", "scripts"))
import difficulty_stats as ds  # noqa: E402
import mathrender  # noqa: E402

YEARS = [7, 8]


BASIS_NAME = {"math1a": "数学IA", "math1": "数学I", "math2bc": "数学IIBC"}  # 基準データのファイル名


def measure(path, subject, k=None):
    """書き起こし（.txt）か基準データの問題JSON（.json）を，作った問題と同じ数え方で測る．"""
    if path.endswith(".json"):
        doc = ds._plain(json.load(open(path, encoding="utf-8")))
        secs = [x for x in doc["sections"] if x.get("score_label") == f"第{k}問"] or doc["sections"]
        merged = {"instruction": "\n".join(x.get("instruction", "") for x in secs),
                  "blocks": [b for x in secs for b in x.get("blocks", [])]}
        return ds.metrics(subject, ds.parse_problem_section(merged))
    t = mathrender.plain_text(open(path, encoding="utf-8").read())
    sets = ds.choice_groups(t)  # 解答群のまとまり（選択肢の数・長さを測る）
    # 解答群は compare（作った問題）では問題文として数えるので，書き起こしでも選択肢の行を問題文にする
    t = re.sub(r"(?m)^[⓪①-⑳] ", "", t)
    d = ds.parse_reference(t)
    d["choice_sets"] = sets
    return ds.metrics(subject, d)


def apply(txt_dir, prof_dir, slug, basis_dir=None):
    path = os.path.join(prof_dir, f"{slug}.json")
    prof = json.load(open(path, encoding="utf-8"))
    subject = prof["metric_subject"]
    for name, sec in prof["sections"].items():
        k = re.search(r"\d+", name).group()
        files = []
        for y in YEARS:
            j = basis_dir and os.path.join(basis_dir, f"共テ_R{y}_{BASIS_NAME.get(slug, slug)}_第{k}問_問題.json")
            files.append(j if j and os.path.exists(j) else os.path.join(txt_dir, f"{slug}_r{y}_{k}.txt"))
        missing = [f for f in files if not os.path.exists(f)]
        if missing:
            raise SystemExit(f"書き起こしがない: {missing}")
        per = [measure(f, subject, k) for f in files]
        metrics = {}
        for m in per[0][0]:
            vs = [p[0][m] for p in per]
            metrics[m] = {"kind": per[0][1][m], "min": min(vs), "max": max(vs),
                          "mean": round(sum(vs) / len(vs), 2), "values": vs}
        sec["metrics"] = metrics
        sec["measured_from"] = "basis_json" if all(f.endswith(".json") for f in files) else "page_images"
    json.dump(prof, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")
    return prof


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    args = sys.argv[1:]
    basis = None
    if "--basis" in args:
        i = args.index("--basis")
        basis = args[i + 1]
        del args[i:i + 2]
    txt_dir, prof_dir = args[0], args[1]
    slugs = args[2:] or sorted({os.path.basename(f).rsplit("_r", 1)[0]
                                    for f in glob.glob(os.path.join(txt_dir, "*_r*_*.txt"))})
    for s in slugs:
        apply(txt_dir, prof_dir, s, basis)
        print("updated", s)


if __name__ == "__main__":
    main()
