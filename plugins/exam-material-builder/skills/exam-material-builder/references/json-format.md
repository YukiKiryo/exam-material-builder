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
| page_break | | `section`（大問ごとに改ページ，既定）または `none`（大問を続けて詰める．A4のみ．単元モードの既定．ページをまたぐ大問はその前で改ページし，それでも収まらない大問だけ設問の切れ目でページをまたぐ） |
| font_size | | `page_break: none` のときの文字の大きさ（既定12） |
| name_field | | true で題名の下に「　年　組　番　名前＿＿」の欄を入れる．文字列を入れるとその文言にする（例：小学生向けに "　ねん　くみ　なまえ＿＿＿"） |
| show_level | | true で設問番号の前に【基礎】などの難易度を出す |
| coverage | | 単元モードの予定の問題数．`{"topics": {"学習項目": 問題数, …}, "levels": {"基礎": 問題数, …}}`．`check_pair.py` が照合する |
| sections | ○ | 大問の配列．`page_break` が `section` なら**1要素＝1ページ**（B4ではB5の1面） |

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
| question | number, text, choices, answer_lines, topic, level | 設問．choices は選択肢の配列，answer_lines は解答欄の行数．topic は学習項目，level は難易度（単元モードでは必須） |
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
- 単元モードの見本は `assets/sample_unit_problem.json`，`assets/sample_unit_answer.json`．
- 英文だけのブロック（日本語の文字を含まないもの）は欧文書体で組まれる．日本語が1文字でも入ると日本語書体になる．
