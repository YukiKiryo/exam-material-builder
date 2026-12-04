"""OCRした大問のページから本文だけを取り出す：最初の英文の行から (Source / (Adapted の直前まで．"""
import re, sys
def cut(text):
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if len(re.findall(r"[A-Za-z]+", l)) >= 8)
    out = []
    for l in lines[start:]:
        if re.match(r"\s*\((Source|Adapted)", l): break
        letters = len(re.findall(r"[A-Za-z]", l))
        if letters == 0 or letters < 0.6 * len(re.sub(r"\s", "", l)): continue  # ページ番号・日本語の誤認識
        out.append(l)
    return "\n".join(out)
if __name__ == "__main__":
    assert cut("XX YY\nOne two three four five six seven eight.\n—~5—\nend.\n(Source: x)\nafter") == "One two three four five six seven eight.\nend."
    print(cut(sys.stdin.read()))
