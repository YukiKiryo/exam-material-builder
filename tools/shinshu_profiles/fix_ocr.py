"""OCRで単語の区切りがずれた英文を直す（難易度の測定用．一字一句の正確さは保証しない）．"""
import re, sys, wordninja
def fix_line(s):
    s = re.sub(r"(\w) ([.,])(\w)", r"\1\2\3", s)          # "toile .tYou" -> "toile.tYou"
    s = re.sub(r"(\w)([.,])([a-z])(?=[A-Z ])", r"\1\3\2", s)  # "toile.tYou" -> "toilet.You"
    s = re.sub(r"(?<=[A-Za-z]) +(?=[A-Za-z])", "", s)  # ずれた空白を一度すべて外す
    out = []
    for tok in re.findall(r"[A-Za-z]+|[^A-Za-z\s]+|\s+", s):
        if tok.isspace(): continue
        if tok.isalpha():
            words = wordninja.split(tok)
            out.append(" ".join(words))
        else:
            out.append(tok)
    t = " ".join(out)
    t = re.sub(r" ([.,;:?!)\]'’”])", r"\1", t)
    t = re.sub(r"([(\[“]) ", r"\1", t)
    t = re.sub(r" ?([—-]) ?", r"\1", t)
    t = re.sub(r"(\w)' (s|t|re|ve|ll|d)\b", r"\1'\2", t)
    return t
if __name__ == "__main__":
    assert fix_line("Whatd oes the word") == "What does the word"
    for line in sys.stdin: print(fix_line(line.rstrip("\n")))
