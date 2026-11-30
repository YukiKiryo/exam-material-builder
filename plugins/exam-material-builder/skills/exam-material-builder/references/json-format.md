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
| score_table | | 解答JSONで true にすると，解答・解説PDFの1ページ目に**解答・配点表**（採点表）を入れる．すべての `answer` に `points` が必要．A4のみ |
| total_points | | 満点（例：100）．`points` の合計と合わないとエラーになる |
| score_table_title | | 採点表の見出し．既定は「解答・配点（〇点満点）」 |
| sections | ○ | 大問の配列．`page_break` が `section` なら**1要素＝1ページ**（B4ではB5の1面） |

## 大問（sections の要素）

```json
{ "heading": "大問1　長文読解", "instruction": "次の英文を読み，設問に答えなさい．", "blocks": [ ... ] }
```

`score_label` を入れると，採点表の「問題番号」欄の文字になる（例：`"第1問"`）．なければ見出しの最初の語（例：「大問1」）を使う．

## ブロック（blocks の要素）

| type | 主なキー | 用途 |
|---|---|---|
| text | text | 普通の文章 |
| note | text | 小さめの注記（語注など） |
| passage | text, title | 枠で囲んだ本文．空行（`\n\n`）で段落を分ける |
| question | number, text, choices, answer_lines, topic, level | 設問．choices は選択肢の配列，answer_lines は解答欄の行数．topic は学習項目，level は難易度（単元モードでは必須） |
| answer | number, correct, text, points | 解答・解説．correct が正答，text が解説，points が配点（採点表を作るとき必須） |
| table | rows, header, col_widths_ratio | 表．rows は2次元配列，header=true で1行目に色を付ける |
| image | path, width_mm | 図．path はJSONファイルからの相対パス |
| space | lines | 空白（行数） |

## 解答・配点表（採点表）

解答JSONに `"score_table": true` を入れると，解答・解説PDFの1ページ目に，大問ごとの「設問・解答番号・正解・配点・正否・得点」の表と，大問ごとの小計，合計の欄を入れる．正否と得点の欄は空欄で，採点するときに○×と点数を書き込む．解説は2ページ目から始まる．表が1ページに収まらないときは左右2列に分けて1ページに収め，それでも収まらないときだけ大問の切れ目で次のページに続ける（文字の大きさは解説と同じで，全体で1つの大きさを選ぶ）．

`answer` ブロックに付けられるキー：

| キー | 内容 |
|---|---|
| points | 配点（数）．必須 |
| answer_no | 解答番号（マークシートの番号など）．1つでもあれば「解答番号」の列ができる．2つにまたがるときは `"28-29"` |
| table_correct | 採点表に出す正解（`correct` が長いときの短い書き方）．なければ `correct` を使い，14文字より長いときは「解説参照」と出す |
| all_or_nothing | true で配点に＊を付け，表の下に「＊は，全部正解の場合のみ点を与える．」と注記する |
| order_free | true で「－（ハイフン）でつながれた正解は，順序を問わない．」と注記する．正解は `"2-4"` のようにハイフンでつなぐ |

```json
{ "type": "answer", "number": "問5", "answer_no": "28-29", "correct": "2-4", "points": 4,
  "all_or_nothing": true, "order_free": true, "text": "根拠：…" }
```

## 文字の装飾

- `**太字**` → 太字
- `__下線__` → 下線（下線部和訳など）
- 改行は `\n`

## 約束ごと

- 問題JSONの `question.number` と解答JSONの `answer.number` は，大問ごとに同じ順・同じ表記にする（`check_pair.py` で照合する）．
- 選択肢は `"1. 本文"` のように記号から始める．正答 `correct` は記号（`"1"`）で書く．
- 単元モードの見本は `assets/sample_unit_problem.json`，`assets/sample_unit_answer.json`．
- 英文だけのブロック（日本語の文字を含まないもの）は欧文書体で組まれる．日本語が1文字でも入ると日本語書体になる．
