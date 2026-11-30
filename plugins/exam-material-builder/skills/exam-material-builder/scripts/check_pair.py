#!/usr/bin/env python3
"""問題JSONと解答JSONの対応を検証する．

使い方:
    python check_pair.py 問題.json 解答.json

調べること:
  * 大問の数が一致するか
  * 大問ごとに，問題の設問番号（question.number）と解答の番号（answer.number）が同じ順で揃っているか
  * 解答の各ブロックに正答（correct）と解説（text）が入っているか
  * 選択肢つきの設問で，選択肢の重複がないか．正答が選択肢の記号に含まれるか
  * 空の本文がないか
  * 単元モード：問題JSONに "coverage"（学習項目ごと・難易度ごとの予定の問題数）があるとき，
    各設問の "topic"（学習項目）と "level"（難易度）を数え，予定どおりか，抜け・偏り・
    予定にない項目がないかを調べる．coverage がなくても topic/level があれば配分を報告する．

終了コード: すべて合格なら0，不合格があれば1．
"""
import collections
import json
import re
import sys


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def blocks(sec, kind):
    return [b for b in sec.get("blocks", []) if b.get("type") == kind]


def choice_label(c):
    m = re.match(r"\s*([（(]?[0-9０-９A-Za-zＡ-Ｚａ-ｚア-ンあ-んⅠ-Ⅻ①-⑳]+[）)．.]?)", c)
    return re.sub(r"[（()）．.\s]", "", m.group(1)) if m else None


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    prob, ans = load(sys.argv[1]), load(sys.argv[2])
    problems = []
    ps, as_ = prob.get("sections", []), ans.get("sections", [])
    if len(ps) != len(as_):
        problems.append(f"大問の数が違う：問題{len(ps)}，解答{len(as_)}")
    total_q = 0
    for i, (p, a) in enumerate(zip(ps, as_), 1):
        qs, ass = blocks(p, "question"), blocks(a, "answer")
        qn = [q.get("number", "") for q in qs]
        an = [x.get("number", "") for x in ass]
        total_q += len(qs)
        if qn != an:
            problems.append(f"大問{i}：設問番号が一致しない．問題{qn}／解答{an}")
        for b in p.get("blocks", []):
            if b.get("type") in ("text", "passage", "question") and not str(b.get("text", "")).strip():
                problems.append(f"大問{i}：本文が空のブロックがある（{b.get('type')} {b.get('number', '')}）")
        amap = {x.get("number"): x for x in ass}
        for q in qs:
            ch = q.get("choices", [])
            if ch:
                bodies = [re.sub(r"^\s*\S+\s*", "", c) for c in ch]
                if len(set(bodies)) != len(bodies):
                    problems.append(f"大問{i} {q.get('number')}：選択肢に重複がある")
                labels = [choice_label(c) for c in ch]
                x = amap.get(q.get("number"))
                if x and x.get("correct") is not None:
                    corr = re.sub(r"[（()）．.\s]", "", str(x["correct"]))
                    if labels and all(labels) and corr not in labels:
                        problems.append(f"大問{i} {q.get('number')}：正答「{x['correct']}」が選択肢の記号{labels}にない")
        for x in ass:
            if x.get("correct") in (None, ""):
                problems.append(f"大問{i} {x.get('number')}：正答（correct）がない")
            if not str(x.get("text", "")).strip():
                problems.append(f"大問{i} {x.get('number')}：解説（text）がない")
    # ---- 単元モード：学習項目と難易度の配分 ----
    allq = [q for p in ps for q in blocks(p, "question")]
    cov = prob.get("coverage")
    distribution = None
    if cov or any(q.get("topic") or q.get("level") for q in allq):
        topics = collections.Counter(q.get("topic") for q in allq if q.get("topic"))
        levels = collections.Counter(q.get("level") for q in allq if q.get("level"))
        distribution = {"topics": dict(topics), "levels": dict(levels)}
        if cov:
            untagged = [q.get("number", "?") for q in allq if not q.get("topic") or not q.get("level")]
            if untagged:
                problems.append(f"学習項目（topic）か難易度（level）がない設問がある：{untagged}")
            for key, label, actual in (("topics", "学習項目", topics), ("levels", "難易度", levels)):
                plan = cov.get(key) or {}
                for name, n in plan.items():
                    if actual.get(name, 0) != n:
                        problems.append(f"{label}「{name}」の問題数が予定と違う：予定{n}，実際{actual.get(name, 0)}")
                extra = [k for k in actual if plan and k not in plan]
                if extra:
                    problems.append(f"予定にない{label}がある：{extra}（仕様書にない内容が入っていないか確認）")

    result = {"sections": len(ps), "questions": total_q,
              "status": "PASS" if not problems else "FAIL", "problems": problems}
    if distribution is not None:
        result["distribution"] = distribution
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()
