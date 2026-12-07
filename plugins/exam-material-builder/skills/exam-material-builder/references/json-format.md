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
| blank_box | | false で ［ア］ を枠付きにしない（既定は枠付き．数式の「解答の枠」を参照） |
| page_break | | `section`（大問ごとに改ページ，既定）または `none`（大問を続けて詰める．A4のみ．単元モードの既定．ページをまたぐ大問はその前で改ページし，それでも収まらない大問だけ設問の切れ目でページをまたぐ） |
| font_size | | `page_break: none` のときの文字の大きさ（既定12） |
| name_field | | true で題名の下に「　年　組　番　名前＿＿」の欄を入れる．文字列を入れるとその文言にする（例：小学生向けに "　ねん　くみ　なまえ＿＿＿"） |
| show_level | | true で設問番号の前に【基礎】などの難易度を出す |
| coverage | | 単元モードの予定の問題数．`{"topics": {"学習項目": 問題数, …}, "levels": {"基礎": 問題数, …}}`．`check_pair.py` が照合する |
| score_table | | 解答JSONで true にすると，解答・解説PDFの1ページ目に**解答・配点表**（採点表）を入れる．すべての `answer` に `points` が必要．A4のみ |
| total_points | | 満点（例：100）．`points` の合計と合わないとエラーになる |
| score_table_title | | 採点表の見出し．既定は「解答・配点（〇点満点）」 |
| score_table_notes | | 採点表の下の（注）に足す文の配列（例：`["＊は，解答記号キが正解の場合のみ 1，0 を正解とし，点を与える．"]`） |
| optional_count | | 選択問題（大問に `"optional": true`）のうち解答する数．満点は必答の大問と，配点の大きい選択問題をこの数だけ足した点．（注）に「第1問～第3問は必答．第4問～第7問のうちから3問選択．」が自動で入る |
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
| passage | text, title, blocks | 枠で囲んだ本文．空行（`\n\n`）で段落を分ける．blocks に text・note・table・image・figure・space を入れると，text の後に続けて同じ枠の中に組む（英語の長文で，見出し・表・図まで含めて本文全体を1つの枠で囲むときに使う）．title は枠の1行目に太字で出る |
| question | number, text, choices, answer_lines, topic, level | 設問．choices は選択肢の配列，answer_lines は解答欄の行数．topic は学習項目，level は難易度（単元モードでは必須） |
| answer | number, correct, text, points | 解答・解説．correct が正答，text が解説，points が配点（採点表を作るとき必須） |
| choices | items, title | 解答群（⓪ …，① … のように番号から始まる選択肢の一覧）．設問に付かない選択肢（複数の空欄で共通の解答群など）に使う．title は一覧の前の1行（例：「［カ］，［キ］の解答群」）．直前の設問と同じページ（面）に置かれる．共通テストと同じく枠で囲み，選択肢が5つ以上なら2列（⓪①／②③…の順）に並べる |
| table | rows, header, col_widths_ratio | 表．rows は2次元配列，header=true で1行目に色を付ける |
| figure | kind，id ほか | 図（平面図形・関数のグラフ・数直線・統計のグラフ・立体）．下の「図（figure）」を参照 |
| image | path, width_mm | 画像．path はJSONファイルからの相対パス．`figure` で描けない図に使う |
| space | lines | 空白（行数） |

## 数式

文中の `$…$` の部分を数式として組む（`text`，`question`，`answer`，選択肢，表のセル，`correct` など，文字を書くところならどこでも使える）．書き方はLaTeXと同じ．Typst（`pip install typst`）で組んだ画像を文中に入れるので，縦の分数，根号の線，累乗などが教科書と同じ形になる．

```json
{ "type": "question", "number": "(1)", "text": "外接円の半径は $\\dfrac{［ス］\\sqrt{［セ］}}{［ソ］}$ である．" }
```

- **使える命令**：`\frac` `\dfrac`（分数），`\sqrt{x}` `\sqrt[3]{x}`（根号），`^` `_`（累乗・添え字．2文字以上は `x^{10}` のように `{ }` で囲む），`\times` `\div` `\cdot` `\pm`，`\le` `\leqq` `\ge` `\geqq`（≦ ≧ になる），`\ne` `\fallingdotseq` `\equiv`，`\angle` `\triangle` `\perp` `\parallel`，`^\circ`（度），`\in` `\subset` `\cap` `\cup` `\emptyset`，`\Rightarrow` `\Leftrightarrow`，`\sin` `\cos` `\tan` `\log`，ギリシャ文字（`\alpha` `\theta` `\pi` など），`\overline{AB}` `\vec{a}`，`\left( … \right)`，`\text{…}` `\mathrm{…}`，`{}_n\mathrm{C}_r`，`\binom{n}{r}`．使えない命令があると，`build_pdf.py` がPDFを作る前に止まって数式を示すので，書き直す．
- **JSONの中の書き方**：JSONの文字列では `\` を2つ重ねて書く（`\dfrac` → `"$\\dfrac{1}{2}$"`）．
- **文字の扱い**：小文字（変数）は斜体で組む．大文字は，2文字以上続くもの（点の名前 AB，△ABC など）と ∠A・△A の点の名前は立体，1文字だけのもの（角の大きさ $A$，面積 $S$，$\sin P$ など）は斜体で組む．点の名前を1文字だけ式の中に書くときは `\mathrm{A}`（添え字付きは `\mathrm{P}_1`）と書く．数式の中に日本語を書いてもよい．
- **解答の枠**：［ア］［イウ］のように，カタカナだけを全角の角かっこで囲むと，数式の中でも外でも1文字ずつ枠の付いた □ア□イ になる（共通テストの形）．分数や根号の中にも書ける（`$\dfrac{［ア］}{［イ］}$`）．枠を付けたくないときはJSONの全体に `"blank_box": false`．
- **フォントにない文字**：⓪ など本文のフォントにない文字は，その文字だけTypstで組む（⓪ がないフォントでは，見た目をそろえるため丸数字をすべてTypstで組む）．
- **使い分け**：「AB＝5」「x は 0 以上」のような短い文は，ふつうの文字のままでもよい．分数・根号・累乗・不等式など，式として読ませたいところは `$…$` にする．
- **Typstが使えないとき**：止まらずに，数式を √ や ／，² を使った簡易表示にして組む．結果に `"math": "fallback"` が出るので，講師への報告に「数式は簡易表示」と書く．
- **文中に $ を書きたいとき**：`\$`（JSONの中では `\\$`）と書く．
- 背の高い数式（分数など）がある行は，前後の行と重ならないよう，行の間隔が自動で広がる．

## 解答・配点表（採点表）

解答JSONに `"score_table": true` を入れると，解答・解説PDFの1ページ目に，大問ごとの「設問・解答番号・正解・配点・正否」の表と，大問ごとの小計，合計の行を入れる．正否の欄は空欄で，採点するときに設問の行には○×を，小計と合計の行には点数を書き込む．解説は2ページ目から始まる．表は必ず1ページに収める．まず解説と同じ文字の大きさで組み，収まらないときは左右2列に分け，それでも収まらないときは表と注記の文字だけを小さくする（下限8pt．解説の文字の大きさは変えない）．8ptでも収まらないときだけ，解説と同じ大きさで大問の切れ目から次のページに続ける．

`answer` ブロックに付けられるキー：

| キー | 内容 |
|---|---|
| points | 配点（数）．必須 |
| answer_no | 解答番号（マークシートの番号など）．1つでもあれば「解答番号」の列ができる．2つにまたがるときは `"28-29"` |
| table_correct | 採点表に出す正解（`correct` が長いときの短い書き方）．なければ `correct` を使い，14文字より長いときは「解説参照」と出す |
| all_or_nothing | true で配点に＊を付け，表の下に「＊は，全部正解の場合のみ点を与える．」と注記する |
| order_free | true で「－（ハイフン）でつながれた正解は，順序を問わない．」と注記する．正解は `"2-4"` のようにハイフンでつなぐ |
| mark | 配点のあとに付ける記号（例：`"＊"`）．意味は `score_table_notes` に書く（共通テストの「解答記号キが正解の場合のみ…」のような注記） |

`number`（設問）がどの解答にもなければ「設問」の列を出さない（共通テストの数学のように，解答記号だけで並べる表）．

```json
{ "type": "answer", "number": "問5", "answer_no": "28-29", "correct": "2-4", "points": 4,
  "all_or_nothing": true, "order_free": true, "text": "根拠：…" }
```

## 図（figure）

`figure` ブロックは，スクリプトが線で描く図（拡大しても荒れない）．図の中の文字は本文と同じ大きさになる．

- **置き場所**：ブロックの順のとおり．設問（`question`）のすぐ後ろに置くと，**その設問の問題文の下（解答欄の上）**に入り，設問と同じページ（B4では同じ面）に置かれる．指示文の下に置きたいときは，大問の最初のブロックにする．
- **「図は正確とは限らない」の注記**：図のある問題冊子には，題名の下に「※問題の図は，必ずしも正確ではない．」が自動で入る．文言を変えるときはJSONの全体に `"figure_note": "…"`，入れないときは `false`（`"title_on_first_page": false` で題名を出さないときは入らないので，指示文などに書く）．
- **共通のキー**：`kind`（図の種類），`id`（解説で使い回すときの名前），`width_mm`（図の幅．既定は種類によって55〜100mm．縦が長い図はページに収まるよう自動で小さくなる），`checks`（図の条件）．

### 種類ごとの書き方

**plane（平面図形）**：`points` に点の座標，`draw` に描く部品を並べる．

```json
{ "type": "figure", "id": "fig1", "kind": "plane", "width_mm": 55,
  "points": {"A": [0, 0], "B": [6, 0], "C": [0, 8]},
  "draw": [{"polygon": ["A", "B", "C"]}, {"right_angle": ["B", "A", "C"]},
           {"segment_label": ["A", "B"], "text": "6cm"}],
  "checks": [{"length": ["A", "B"], "equals": 6}, {"angle": ["B", "A", "C"], "equals": 90}] }
```

`draw` に使える部品：

| 部品 | 書き方 | 内容 |
|---|---|---|
| segment | `{"segment": ["A", "B"]}` | 線分 |
| line／ray | `{"line": ["A", "B"]}` | 直線／半直線（図の端まで） |
| polygon | `{"polygon": ["A", "B", "C"], "fill": "#EEEEEE"}` | 多角形（fill は塗りの色．なくてよい） |
| circle | `{"circle": {"center": "O", "radius": 3}}` | 円（`"through": "A"` でAを通る円） |
| arc | `{"arc": {"center": "O", "radius": 3, "from": 0, "to": 90}}` | 弧（角度は度，反時計回り） |
| angle | `{"angle": ["B", "A", "C"], "label": "θ", "arcs": 1}` | ∠BAC の角の印（arcs は弧の数） |
| right_angle | `{"right_angle": ["B", "A", "C"]}` | ∠BAC の直角の印 |
| tick | `{"tick": ["A", "B"], "count": 1}` | 等しい長さの印（count は線の本数） |
| segment_label | `{"segment_label": ["A", "B"], "text": "6cm"}` | 辺の長さなどの文字（図の外側に置く．`"side": "in"` で内側） |
| point | `{"point": ["P", "Q"]}` | 点の印（`"open": true` で白丸） |
| label | `{"label": {"at": [1, 2], "text": "S"}}` | 好きな位置に文字 |

どの部品にも `"style": "dashed"`（破線）／`"dotted"`（点線），`"width"`（線の太さ）を付けられる．点の名前は自動で線に重ならない向きに置く．向きを決めたいときは `"label_pos": {"A": "sw"}`（n，s，e，w，ne，nw，se，sw，nne，nnw，sse，ssw），細かく決めたいときは `{"A": [-0.5, 0.8]}`（[右へ，上へ]．文字の大きさを1とした量），最後に少しだけずらしたいときは `"label_offset": {"A": [0, -5]}`（[右へ，上へ]．pt），出さない点は `"hide_labels": ["H"]`，名前を全部出さないときは `"point_labels": false`．

**graph（関数のグラフ・座標平面）**：

```json
{ "type": "figure", "id": "fig2", "kind": "graph", "width_mm": 70,
  "xrange": [-3, 5], "yrange": [-5, 6], "grid": true,
  "functions": [{"expr": "x**2-2*x-3", "label": "y＝x²－2x－3"}],
  "fill_between": [{"upper": "x**2-2*x-3", "lower": "0", "domain": [-1, 3]}],
  "points": {"V": [1, -4]}, "label_pos": {"V": "s"},
  "checks": [{"on_function": {"expr": "x**2-2*x-3", "points": ["V"]}}] }
```

- `functions` の `expr` は x の式（`+ - * / **`，`sin cos tan exp log sqrt abs`，`pi e`）．`domain`（xの範囲），`style`，`label` も付けられる．範囲の外に出た部分は描かない．
- **図の中に式を入れない**決まりにしている．`label`（グラフの名前．例：`"y＝x²"`）は，グラフが複数あるときだけ書く．書くと，そのグラフが図の枠から出る所のすぐ外（上・下・右・左）に自動で置かれる．置く辺を決めたいときは `"label_side": "right"` など．グラフが1つなら `label` は書かず，式は問題文に書く．
- `grid`（方眼），`grid_step`，`x_tick`・`y_tick`（目盛りの間隔．なければ自動），`ticks: false`（目盛りと目盛りの数字なし．問題の図で答えが読み取れないようにするときに使う），`axes: false`（軸なし），`xlabel`・`ylabel`，`origin_label: false`（原点のOを出さない）．
- 縦横の目盛りは同じ長さにする（関数の形が正しく見える）．縦横を別にしたいときは `"aspect": "auto"` と `height_mm`．
- `points` の点には黒丸が付く（付けない点は `"hide_points": ["A"]`）．`draw` の部品も使える．

**numberline（数直線）**：

```json
{ "type": "figure", "kind": "numberline", "range": [-3, 5], "tick": 1, "label_every": 1,
  "intervals": [{"from": -1, "to": 3, "from_open": true, "to_open": false}],
  "points": [{"x": 2, "label": "A"}] }
```

範囲の端を `null` にすると，その向きに限りなく続く範囲になる．複数の範囲は `"level": 2` で段を分ける．端の丸は `*_open: true` で白丸（その数を含まない）．

**stats（統計のグラフ）**：`chart` で種類を決める．

| chart | 書き方 |
|---|---|
| bar（棒グラフ） | `"categories": ["A", "B"], "values": [3, 5]` |
| histogram（ヒストグラム） | `"bins": [0, 10, 20, 30], "counts": [2, 5, 3]`（bins は counts より1つ多い） |
| box（箱ひげ図） | `"boxes": [{"data": [2, 4, 5, 7, 8], "label": "A組"}]`（data の代わりに min，q1，median，q3，max でもよい．四分位数は教科書の決め方：データを半分に分けたそれぞれの中央値） |
| scatter（散布図） | `"points": [[1, 2], [3, 4]]` |

`xlabel`，`ylabel`，`xmin`・`xmax`・`ymin`・`ymax`，`x_tick`・`y_tick`（目盛りの間隔），`x_label_every`・`y_label_every`（数字を付ける間隔．なければ重ならない切りのよい間隔を自動で選ぶ），`grid`（箱ひげ図・散布図に目盛りの線を引く），`width_mm`，`height_mm` も付けられる．

**読み取れるかのチェック**：問題を解くのに図から読む値（棒・ヒストグラムの度数，箱ひげ図の最小値・四分位数・中央値・最大値，散布図の点）が目盛りの上に乗っていないと，`build_pdf.py` が止まる．`x_tick`・`y_tick` を細かくする（箱ひげ図は `grid: true` も），またはデータを変える．値を問題文や図に数で書いてある場合だけ `"values_given": true` にする．

```json
{ "type": "figure", "kind": "stats", "chart": "box", "x_tick": 1, "grid": true, "xmin": 0, "xmax": 16,
  "boxes": [{"data": [2, 3, 5, 7, 8, 9, 11, 13, 15]}] }
```

**solid（立体の見取図）**：見えない辺は自動で破線になる．

| shape | 書き方 | 頂点の名前（labels で変えられる） |
|---|---|---|
| cuboid（直方体） | `"size": [横, 奥行き, 高さ]` | 上の面 ABCD（手前左から），下の面 EFGH（Aの真下がE）．内側にくる B は上の面の中，H は手前の面の中に名前を置く |
| prism（角柱） | `"sides": 3, "radius": 2, "height": 3`（正多角形の底面）または `"base": [[x, y], …]` | 上の面 A，B，C…，続けて下の面 |
| pyramid（角錐） | prism と同じ．`"apex": [x, y, z]` で頂点の位置 | 頂点 O，底面 A，B，C… |
| cylinder（円柱） | `"radius": 2, "height": 3` | 下の中心 O，上の中心 O' |
| cone（円錐） | `"radius": 3, "height": 4` | 底面の中心 O，頂点 A |
| sphere（球） | `"radius": 2` | 中心 O |

対角線などは `"draw": [{"segment": ["A", "G"]}]` のように頂点の名前で足せる．`checks` は3Dの座標で計算する（例：直方体の対角線 AG の長さ）．

### 図の条件（checks）

問題文に書いた条件を `checks` に書くと，`build_pdf.py` が座標から計算して確かめ，合わなければPDFを作らずに止まる（許す誤差は `"tolerance"`，既定0.1%）．

| 条件 | 書き方 |
|---|---|
| 長さ | `{"length": ["A", "B"], "equals": 6}` |
| 角度（度） | `{"angle": ["B", "A", "C"], "equals": 90}` |
| 長さの比 | `{"ratio": [["A", "B"], ["B", "C"]], "equals": 2}` |
| 等しい長さ | `{"equal_length": [["A", "B"], ["C", "D"]]}` |
| 平行／垂直 | `{"parallel": [["A", "B"], ["C", "D"]]}`，`{"perpendicular": …}` |
| 一直線上 | `{"collinear": ["B", "H", "C"]}` |
| 円の上 | `{"on_circle": {"center": "O", "radius": 3, "points": ["A", "B"]}}` |
| グラフの上 | `{"on_function": {"expr": "x**2", "points": ["P"]}}` |

### 解説で使い回す（extends）

解答JSONに `"figures_from": "問題.json"`（解答JSONから見た問題JSONの場所）を書くと，問題の図を `id` で呼び出せる．`extends` に元の図の `id` を書き，足すものだけを書く．

```json
{ "type": "figure", "extends": "fig1", "id": "fig1_ans",
  "add_points": {"H": [3.84, 2.88]},
  "add": [{"segment": ["A", "H"], "style": "dashed"}, {"right_angle": ["A", "H", "C"]}],
  "add_checks": [{"collinear": ["B", "H", "C"]}] }
```

`add`（部品），`add_points`（点），`add_functions`（グラフの曲線），`add_checks`（条件）で足す．ほかのキー（`width_mm`，`label_pos` など）を書くと上書きになる．見本は `assets/sample_figures.json` と `assets/sample_figures_answer.json`．

## 文字の装飾

- `**太字**` → 太字
- `__下線__` → 下線（下線部和訳など）
- 改行は `\n`

## 約束ごと

- 問題JSONの `question.number` と解答JSONの `answer.number` は，大問ごとに同じ順・同じ表記にする（`check_pair.py` で照合する）．1つの設問に空欄が複数あるときは，解答を空欄ごとに分けて同じ `number` を続けて並べてよい（`answer_no` に空欄の記号を書く．解説はどれか1つに書けばよい）．
- 選択肢は `"1. 本文"` のように記号から始める．正答 `correct` は記号（`"1"`）で書く．
- 単元モードの見本は `assets/sample_unit_problem.json`，`assets/sample_unit_answer.json`．
- 英文だけのブロック（日本語の文字を含まないもの）は欧文書体で組まれる．日本語が1文字でも入ると日本語書体になる．
