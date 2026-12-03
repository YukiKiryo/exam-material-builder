import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seikai import count_answers
assert count_answers("１") == 1
assert count_answers("24－25") == 2      # 順序を問わない2つ
assert count_answers("ア，イ，ウ") == 3
assert count_answers(None) == 0
print("ok")
