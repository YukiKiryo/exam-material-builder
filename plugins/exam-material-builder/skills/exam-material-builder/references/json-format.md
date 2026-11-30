# 教材JSONの書式

`scripts/build_pdf.py` に渡すJSONの書式．見本は `assets/sample_problem.json`，`assets/sample_answer.json`．

## 全体

```json
{
  "title": "〇〇対策問題集　第1回",
  "subtitle": "英語　大問3（試験時間 15分）",
  "footer": "〇〇塾",
  "title_on_first_page": true,
  "layout": "a4",
  "sections": [ 大問, 大問, ... ]
}
```

| キー | 必須 | 内容 |
|---|---|---|
| title | ○ | 1ページ目の上に大きく出る題名 |
| subtitle | | 題名の下の小見出し |
| footer | | 各ページ右下の文字（塾名など） |
| title_on_first_page | | false で題名を出さない（既定 true） |
| layout | | 判型．`a4`（A4に1ページずつ，既定），`b4-2up`（B4横にB5を2面，順番どおり），`b4-booklet`（B4横にB5を2面，中とじ冊子）．`--layout` を指定するとそちらが優先 |
| sections | ○ | 大問の配列．**1要素＝1ページ**（B4ではB5の1面） |

## 大問（sections の要素）

```json
{ "heading": "大問1　長文読解", "instruction": "次の英文を読み，設問に答えなさい．", "blocks": [ ... ] }
```

## ブロック（blocks の要素）

| type | 主なキー | 用途 |
|---|---|---|
| text | text | 普通の文章 |
| note | text | 小さめの注記（語注など） |
| passage | text, title | 枠で囲んだ本文．空行（`\n\n`）で段落を分ける |
| question | number, text, choices, answer_lines | 設問．choices は選択肢の配列，answer_lines は解答欄の行数 |
| answer | number, correct, text | 解答・解説．correct が正答，text が解説 |
| table | rows, header, col_widths_ratio | 表．rows は2次元配列，header=true で1行目に色を付ける |
| image | path, width_mm | 図．path はJSONファイルからの相対パス |
| space | lines | 空白（行数） |

## 文字の装飾

- `**太字**` → 太字
- `__下線__` → 下線（下線部和訳など）
- 改行は `\n`

## 約束ごと

- 問題JSONの `question.number` と解答JSONの `answer.number` は，大問ごとに同じ順・同じ表記にする（`check_pair.py` で照合する）．
- 選択肢は `"1. 本文"` のように記号から始める．正答 `correct` は記号（`"1"`）で書く．
- 英文だけのブロック（日本語の文字を含まないもの）は欧文書体で組まれる．日本語が1文字でも入ると日本語書体になる．
