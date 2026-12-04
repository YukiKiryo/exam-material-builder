#!/usr/bin/env python3
"""ページ画像を読んで書き起こした問題文から指標を出し，プロファイルJSONの metrics を置き換える．

使い方:
    python3 apply_transcribed.py <書き起こしのフォルダ> <プロファイルのフォルダ> [slug ...]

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


def measure(path, subject):
    t = mathrender.plain_text(open(path, encoding="utf-8").read())
    return ds.metrics(subject, ds.parse_reference(t))


def apply(txt_dir, prof_dir, slug):
    path = os.path.join(prof_dir, f"{slug}.json")
    prof = json.load(open(path, encoding="utf-8"))
    subject = prof["metric_subject"]
    for name, sec in prof["sections"].items():
        k = re.search(r"\d+", name).group()
        files = [os.path.join(txt_dir, f"{slug}_r{y}_{k}.txt") for y in YEARS]
        missing = [f for f in files if not os.path.exists(f)]
        if missing:
            raise SystemExit(f"書き起こしがない: {missing}")
        per = [measure(f, subject) for f in files]
        metrics = {}
        for m in per[0][0]:
            vs = [p[0][m] for p in per]
            metrics[m] = {"kind": per[0][1][m], "min": min(vs), "max": max(vs),
                          "mean": round(sum(vs) / len(vs), 2), "values": vs}
        sec["metrics"] = metrics
        sec["measured_from"] = "page_images"
    json.dump(prof, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")
    return prof


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    txt_dir, prof_dir = sys.argv[1], sys.argv[2]
    slugs = sys.argv[3:] or sorted({os.path.basename(f).rsplit("_r", 1)[0]
                                    for f in glob.glob(os.path.join(txt_dir, "*_r*_*.txt"))})
    for s in slugs:
        apply(txt_dir, prof_dir, s)
        print("updated", s)


if __name__ == "__main__":
    main()
