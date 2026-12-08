# exam-material-builder（対策問題集づくりSkill）

塾・学校の講師向けのAI用Skillです．次の2つの作り方ができます．完成品はどちらも**問題冊子PDF**と**解答・解説PDF**の2つです．

- **試験モード**：生徒の志望校や検定の**過去問・公式サンプルを調べ，その形式と難易度に合わせたオリジナルの対策問題集**を作ります．
- **単元モード**：**学年・教科・単元名**と解かせたい問題の形式を伝えると，**その単元の範囲だけで演習プリント**を作ります．

- **小中高・全科目対応**：英語・国語・数学・理科・社会，英検・TOEICなどの検定
- **単元の範囲を守る**：学習指導要領で単元の内容を確かめ，学習項目の一覧を講師に確認してから作る．範囲外の知識は使わない．学習項目と難易度の配分も自動でチェックする
- **3つのAIで使える**：Claude，ChatGPT，Gemini（共通規格の SKILL.md 形式）
- **本番形式に合わせる**：設問形式・設問数・本文量・試験時間を調べてからそろえる
- **図を描ける**：平面図形，関数のグラフ・座標平面，数直線，統計のグラフ（棒グラフ・ヒストグラム・箱ひげ図・散布図），立体の見取図を，問題文の下に描く．図が問題文の条件（長さ・角度・グラフ上の点など）と合うかを自動で確かめ，解説では同じ図に補助線などを書き足して使える．図のある問題冊子の先頭には「図は必ずしも正確ではない」の注記が入る
- **数式をきれいに組める**：分数は縦の分数，根号は線が中身の上まで伸びる形で，教科書と同じように組む（AIがLaTeXの書き方で書き，Typstで組む）．共通テストのような空欄［ア］［イウ］は自動で枠付きの □ア□イ になり，分数や根号の中にも入れられる．解答群の ⓪〜③ も使える．Typstが入れられない環境でも止まらず，√ や ／ を使った簡易表示で組む
- **難易度を数値で合わせる**：本番の問題PDFが公開されていれば実際に読み，文の長さ・語彙・式の複雑さ・解答の段数などを測って，作った問題が本番の範囲に入るよう自動で直す（全科目．比べた結果は報告に表で出る）
- **共通テストは同梱のデータですぐ合わせられる**：大学入学共通テスト（本試験，令和7・8年度の新課程．外国語は英語だけ）は，大問ごとの配点・設問数と難易度の数値をあらかじめ同梱．AIが本番のPDFを読めない環境でも本番に寄せて作れる（問題文は入っていない）
- **過去問を写さない**：過去問は形式と傾向の資料として使い，問題は新しく作る
- **見やすいPDF**：大問1つを1ページに収め，文字の大きさを全ページでそろえる．両面印刷しても問題の途中でページをめくらずに解けるようにする（収まらないときは文字を小さくしすぎず，A4なら片面印刷をすすめ，B4順番どおりなら白紙の面を挟んで自動で対応する）
- **判型を選べる**：問題冊子は「A4に1ページずつ」か「B4に2ページずつ」を選べる．B4は「順番どおり」か「中とじ冊子（二つ折りで冊子になる順）」を選べる．解答・解説はA4
- **採点しやすい解答・配点表**：解答・解説PDFの1ページ目に，共通テストの解答表のような「正解・配点・正否」の表を入れる．正否は書き込み欄で，大問ごとの小計と合計の行にも点数を書き込める（試験モードでは必ず付け，単元モードでは付けるか確認する．配点は出題仕様書で確認する）
- **段階的に納品**：最初に作成時間の目安を示し，問題冊子（作成→検品→納品）を講師が確認してから，解答・解説（作成→検品→納品）に進む
- **納品前の検証つき**：問題と解答の対応，文字のはみ出し，禁則などを自動チェック

| AI | 入れ方 | かかる時間の目安 | 動作確認 |
|---|---|---|---|
| Claude | このページのアドレスを登録（ZIPのアップロードでも可） | 5分 | 確認済み |
| Gemini | Gemini用のZIPファイルをアップロード | 5分 | 確認済み |
| ChatGPT | デスクトップアプリにこのページのアドレスを登録 | 10分 | 確認済み |

**使っているAIの項目だけ読めば大丈夫です．** 入れるのは最初の1回だけで，そのあとはふつうにAIに頼むだけで使えます．

### 目次

- [ことばの説明](#ことばの説明)
- [準備：ZIPファイルをダウンロードする（Geminiの人）](#準備zipファイルをダウンロードするgeminiの人)
- [Claudeに入れる](#claudeに入れる)
- [Geminiに入れる](#geminiに入れる)
- [ChatGPTに入れる](#chatgptに入れる)
- [ふだんの使い方](#ふだんの使い方)
- [困ったとき](#困ったとき)
- [版の一覧（過去の版のダウンロード）](#版の一覧過去の版のダウンロード)

---

## ことばの説明

| ことば | 意味 |
|---|---|
| Skill（スキル） | AIに「この仕事はこの手順でやってね」と教える手順書のセット．入れておくと，関係する依頼のときにAIが自動で使います． |
| プラグイン | ChatGPTでSkillを入れるときの入れ物の名前です．中身は同じSkillです． |
| マーケットプレイス | プラグインを配っている場所のこと．このページ（GitHubのリポジトリ）がその役目をします． |
| ZIPファイル | 複数のファイルを1つにまとめたファイル．名前が `.zip` で終わります． |

画面の表記は，AIの言語設定やバージョンによって英語だったり日本語だったりします．この説明では，英語表記と日本語表記の両方を書いています．

---

## 準備：ZIPファイルをダウンロードする（Geminiの人）

ClaudeとChatGPTの人はこの準備はいりません（ClaudeでZIPを使う方法を選ぶ人だけ必要です）．

**GeminiとClaudeでは使うZIPが違います．** 使うAIのリンクをクリックしてください．最新版のZIPファイルがダウンロードされます．

- **Gemini** の人：**[exam-material-builder-gemini.zip（Gemini用・最新版）をダウンロード](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-gemini.zip)**
- **Claude** の人：**[exam-material-builder.zip（Claude用・最新版）をダウンロード](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder.zip)**

ダウンロードフォルダにZIPファイルが保存されます．中身は同じで，ZIPの中の並べ方だけが違います（Gemini用は `SKILL.md` などがZIPのいちばん上に直接入っています．GeminiはこうなっていないZIPを受け付けません．Claude用はZIPの中に `exam-material-builder` フォルダが1つ入っています）．

古い版が必要なときは，[版の一覧](#版の一覧過去の版のダウンロード)からダウンロードできます．

> **Macで Safari を使っている人へ**
> Safariは，ダウンロードしたZIPを自動で開いて（展開して）しまうことがあります．ダウンロードフォルダにZIPファイルではなく**フォルダ**ができていたら，次のようにしてください．
> - **Claude** の人：`exam-material-builder` フォルダを右クリック →「"exam-material-builder"を圧縮」を選ぶと，ZIPファイルに戻せます．
> - **Gemini** の人：`exam-material-builder-gemini` フォルダをそのままアップロードできます（下の手順2の3を見てください）．

---

## Claudeに入れる

**必要なもの**：Claudeのアカウント（無料プランでも使えます）

ZIPファイルのダウンロードは不要です．このページのアドレスをClaudeに登録すると，そこから入れられます．入れたものはアカウントに保存されるので，パソコンで入れればスマホのClaudeアプリでも使えます．

### 手順1：ファイルを作る機能をオンにする

1. [claude.ai](https://claude.ai) を開くか，Claudeのデスクトップアプリを開きます．
2. **左下**にある自分の名前をクリックし，出てきたメニューの **設定**（Settings）を選びます．
3. 設定画面の左の一覧から **機能**（Capabilities）を選びます．
4. **コード実行とファイル作成**（Code execution and file creation）のスイッチをオンにします．
   - 画面によっては **ファイルの作成と編集**（Create and edit files）という名前になっています．

### 手順2：このページを登録する

1. 左のサイドバーの **プラグイン**（Plugins）を開きます．
2. 画面の右上にある **追加 ▾**（Add）を押し，出てきたメニューから **マーケットプレイスを追加**（Add marketplace）を選びます．
3. **マーケットプレイスを追加** という画面が開くので，**リポジトリから追加** を選びます．
4. 「信頼できるマーケットプレイスのみを追加してください」という注意が出ます．内容を読んでから，**URL** の欄に `YukiKiryo/exam-material-builder` と入力します（コピーして貼り付けると確実です）．
5. **自動的に同期** はオンのままにします．オンにしておくと，新しい版が出たときに自動で最新になります．
6. **同期** を押します．

### 手順3：プラグインを追加する

1. プラグインの画面に戻ると，**追加したマーケットプレイスから** の欄に **exam-material-builder** が出ています．これを押します（見当たらないときは，その欄の **すべて表示** を押します）．
2. 一覧に **Exam material builder** が出ます．その行にマウスを乗せると **試す** と **＋** のボタンが出るので，**＋**（Exam material builderを追加）を押します．
3. これで使えるようになります．すぐに試したいときは **試す** を押すと，このSkillを使うチャットが開きます．

※ 会社や学校の **Team／Enterprise** プランで使っている場合は，管理者の設定によっては **マーケットプレイスを追加** が出ません．そのときは管理者に相談するか，下のZIPの方法を使ってください．

<details>
<summary>ZIPファイルをアップロードして入れる方法</summary>

1. [準備](#準備zipファイルをダウンロードするgeminiの人)の手順で `exam-material-builder.zip` をダウンロードします．
2. 上の「手順1：ファイルを作る機能をオンにする」を行います．
3. **カスタマイズ → スキル**（Customize → Skills）を開きます．見つからないときは <https://claude.ai/customize/skills> を開きます．
4. **「＋」→「＋ スキルを作成」（Create skill）→「スキルをアップロード」（Upload a skill）** を選び，ZIPをそのままアップロードします．
5. スキルの一覧に **exam-material-builder** が出て，スイッチがオンになっていれば完了です．

</details>

---

## Geminiに入れる

**必要なもの**：Googleアカウント（18歳以上），準備でダウンロードした **Gemini用の** ZIPファイル（`exam-material-builder-gemini.zip`）

### 手順1：スキルの画面を開く

1. パソコンで [gemini.google.com](https://gemini.google.com) を開きます（Macの人はGeminiアプリでもできます）．
2. **左のサイドバー**にある **カスタマイズ**（英語表示では Customize）をクリックします．
   - 見つからないときは，サイドバーの **もっと見る**（More）を押すと出てきます．
3. 画面の上に「見つける」「連携サービス」「スキル」と並んでいるので，**スキル**（Skills）をクリックします．

### 手順2：Skillをアップロードする

1. スキルの画面の右上にある **作成 ▾**（Create）をクリックします．
2. 出てきたメニュー（「Geminiで作成」「手動で作成」「アップロード」）から **アップロード**（Upload）を選びます．
3. **スキルをアップロード** という画面が開きます．ダウンロードした `exam-material-builder-gemini.zip` を，点線の枠の中にドラッグします（画面の説明にZIPは書かれていませんが，ZIPのままで大丈夫です）．
   - ドラッグの代わりに，枠の中の **ファイル** をクリックしてZIPを選んでもかまいません．
   - Claude用の `exam-material-builder.zip` を使うと，作成のときに「アップロードしたアーカイブに SKILL.md ファイルが含まれていません」と出て入りません．
   - Safariが自動で展開して**フォルダ**になっている場合は，枠の中の **フォルダ** をクリックして `exam-material-builder-gemini` フォルダを選んでください．
4. 右下の **続ける** を押します．
5. 次の画面でファイルを追加するよう案内されたら，何も追加せずに進みます．
6. Skillの内容の確認画面が出ます．**何も変えずに**，画面の上にある **作成**（Create）を押します．

> **フォルダでアップロードしてうまくいかないとき（Macの人）**
> Macでフォルダを開くと，`.DS_Store` という見えないファイルが自動で作られることがあり，これが入っているとアップロードに失敗する場合があります．その場合は，ZIPファイルのままアップロードしてください．

### 手順3：インストールする

アップロードしただけでは，まだ使える状態になっていません．

1. **カスタマイズ → スキル** の画面に戻ります．
2. **すべて** の一覧にある **exam-material-builder** の横の **…**（その他）を押します．
3. 出てきたメニューから **インストール** を押します．

### 手順4：入ったか確かめる

- 画面の上の **インストール済み** の一覧に **exam-material-builder** が出ていれば完了です．

※ GeminiのSkills機能は2026年10月から順番に提供されています．**カスタマイズ** や **スキル** が見当たらない場合は，まだ自分のアカウントで使えるようになっていない可能性があります．

---

## ChatGPTに入れる

**必要なもの**：パソコン用の **ChatGPTデスクトップアプリ**（WebブラウザのChatGPTではこの手順はできません），ChatGPTのアカウント

ChatGPTでは，ZIPファイルのダウンロードは不要です．このページのアドレスをChatGPTに登録すると，そこから入れられます．

### 手順1：Pluginsの画面を開く

1. **ChatGPTデスクトップアプリ**を開きます．
2. **Chat** と **Work** を切り替える表示がある場合は，**Work** を選びます．
3. **左のサイドバー**にある **Plugins（プラグイン）** をクリックします．

### 手順2：このページを登録する

1. Pluginsの画面の**右上**にある **Add（追加）**（または **「＋」**／**Create**）をクリックします．
2. 出てきたメニューから **Add a marketplace（マーケットプレイスを追加）** を選びます．
3. **Add plugin marketplace** という小さな画面が開きます．次のように入力します．

   | 欄 | 入力すること |
   |---|---|
   | **Source** | `YukiKiryo/exam-material-builder`（コピーして貼り付けると確実です） |
   | **Git ref** | 何も入れない（空欄のまま） |
   | **Sparse paths** | 何も入れない（空欄のまま） |

4. 「非公式のマーケットプレイスには注意してください」という確認が出たら，内容を読んでチェックを入れます．
5. **Add marketplace（マーケットプレイスを追加）** を押します．

> **Macで「"git"コマンドを実行するにはコマンドライン・デベロッパ・ツールが必要です」と出たとき**
> 表示された **インストール** を押し，終わるまで待ってから（数分かかります），手順2をもう一度やってください．

### 手順3：プラグインをインストールする

1. Pluginsの画面に戻り，**Personal（個人）** の一覧を開きます．
2. **講師向け教材づくり** の中にある **対策問題集づくり** を開きます．
3. **Install（インストール）** を押し，終わるまで待ちます．

### 手順4：使えるか確かめる

- **新しいチャット**を開きます（前から開いていたチャットでは読み込まれないことがあります）．
- 入力欄で **@** を入力すると出てくる一覧に **対策問題集づくり** があれば完了です．

※ ChatGPTのプラグインが使えるかは，プランや会社のワークスペースの設定によって変わります．PluginsやAdd a marketplaceが見当たらない場合は，[困ったとき](#困ったとき)を見てください．

<details>
<summary>上の画面がどうしても見つからない場合（コマンドで登録する方法・パソコンに慣れている人向け）</summary>

1. [Node.js](https://nodejs.org/ja) の「LTS」版をインストールします．
2. ターミナル（Macは「ターミナル」，Windowsは「PowerShell」）で次を順に入力します．

   ```bash
   npm install -g @openai/codex
   codex
   ```

   画面の案内に従ってChatGPTのアカウントでサインインし，終わったらウィンドウを閉じます．

3. 次を入力して登録します．

   ```bash
   codex plugin marketplace add YukiKiryo/exam-material-builder
   ```

4. ChatGPTデスクトップアプリを**いったん終了して開き直し**，上の「手順3：プラグインをインストールする」に進みます．

</details>

---

## ふだんの使い方

入れたあとは，ふつうにAIに頼むだけです．たとえば次のように送ります．

> 〇〇大学の一般選抜（英語）の大問3（文挿入）の対策問題を，本番と同じ難易度で5セット作って．生徒は段落のつながりをつかむのが苦手．

> 中学1年数学「正の数・負の数」の演習プリントを作って．計算問題中心で，最後に文章題を1問．

| AI | 呼び出し方 |
|---|---|
| Claude | そのまま頼むだけで自動で使われます．確実に使いたいときは，入力欄で **/** を入力して **exam-material-builder** を選んでから頼みます． |
| Gemini | そのまま頼めば自動で使われます．確実に使いたいときは，入力欄で **@** を入力して **exam-material-builder** を選んでから頼みます． |
| ChatGPT | そのまま頼めば自動で使われます（インストール後に開いた**新しいチャット**で）．確実に使いたいときは，入力欄で **@** を入力して **対策問題集づくり** を選んでから頼みます． |

AIはこの順番で進めます．

0. **所要時間の目安**：最初に，作成にかかる時間の目安が表で出てきます（返事を待つ時間は含みません）．
1. **ヒアリング**：足りない情報（セット数，難易度，冊子の分け方，問題冊子の判型など）を質問してきます．答えてください．
2. **資料調査**：公式の過去問や出題形式を調べます．公開されている問題PDFがあれば読んで，難易度を数値で測ります．手元に過去問があれば，ファイルや写真を渡すと正確になります．単元モードでは，学習指導要領で単元の内容を調べ，**学習項目の一覧**を見せてくるので，抜けや扱わない項目を伝えてください．
3. **出題仕様書の確認**：形式・分量・各回のテーマの案が出てきます．よければ「OK」，直したいところがあれば伝えてください．
4. **問題冊子（作成 → 検品 → 納品）**：問題冊子のPDFとJSONが届きます．中身とレイアウトを確認して，よければ「OK」，直したいところがあれば伝えてください．
5. **解答・解説（作成 → 検品 → 納品）**：OKを出すと解答・解説を作り，解答・解説のPDFとJSON，最終報告が届きます．解答・解説PDFの1ページ目は**解答・配点表**で，採点するときは「正否」の欄に○×を書き込み，小計と合計の行の「正否」の欄に点数を書き込みます．

> 途中の確認がいらないときは，最初に「確認なしで最後まで作って」と伝えれば，問題冊子のあと続けて解答・解説まで作ります．

### B4で印刷するとき

問題冊子を「B4に2ページずつ」にした場合は，選んだ並べ方によって印刷のしかたが変わります．どちらも用紙は **B4**，向きは **横** です．

**順番どおり**（1枚目に1・2ページ，2枚目に3・4ページ…）

1. 片面印刷もしくは両面印刷します（両面にする場合は **短辺とじ**）．
2. 出てきた順に重ねて，左上などをホチキスで留めます．

大問がB5の1面に収まらないときは，**「（このページは白紙です）」と書かれた白紙の面**が入ることがあります．1つの大問が紙のおもてとうらにかからないようにするためなので，両面印刷のままで大丈夫です（解くときは紙を並べて置けば，めくらずに解けます）．

**中とじ冊子**（二つ折りにすると冊子になる順）

1. **両面印刷** を選び，とじ方を **短辺とじ**（短い辺で裏返す）にします．
2. 出てきた紙をそのまま重ね，真ん中で二つ折りにします．必要なら折り目をホチキスで留めます．

上下の真ん中にある短い線が折り目の目印です．

### 気をつけること

- **生徒の個人情報は入れないでください．**「生徒A」などの呼び方で十分です．
- **最終確認は講師が行ってください．** AIは正答や訳を検証しますが，誤りがゼロとは限りません．
- 過去問の本文は複製されませんが，講師が自分で用意した資料をAIに渡すときも，各試験の利用規約を確認してください．

---

## 困ったとき

| 困ったこと | やること |
|---|---|
| ダウンロードしたのがZIPではなくフォルダになっている | [準備](#準備zipファイルをダウンロードするgeminiの人)の「Macで Safari を使っている人へ」を見てください． |
| Claudeで「アップロードに失敗」と出る | ZIPを展開していないか確認してください．[準備](#準備zipファイルをダウンロードするgeminiの人)のリンクからダウンロードした `exam-material-builder.zip` を使っているかも確認してください（GitHubの緑の「Code」ボタンから落としたZIPは中身が違います）． |
| Claudeで マーケットプレイスを追加 が見つからない | 会社や学校のプランでは管理者が止めている場合があります．[ZIPファイルをアップロードして入れる方法](#claudeに入れる)を使ってください． |
| Geminiで「アップロードしたアーカイブに SKILL.md ファイルが含まれていません」と出る | Claude用のZIPを使っています．[準備](#準備zipファイルをダウンロードするgeminiの人)のリンクから **Gemini用の** `exam-material-builder-gemini.zip` をダウンロードして使ってください． |
| Claudeで頼んでもSkillが使われない | **プラグイン**（またはスキル）の一覧で有効になっているか，**設定 → 機能** でファイル作成の機能がオンか確認してください． |
| Geminiで頼んでもSkillが使われない | **カスタマイズ → スキル** の **インストール済み** に入っているか確認してください．**すべて** の欄にしかない場合は，横の **…** から **インストール** を押します． |
| Geminiで カスタマイズ や スキル が見つからない | サイドバーの **もっと見る** の中も見てください．それでもなければ，アカウントでまだ提供されていない可能性があります． |
| ChatGPTで Plugins が見つからない | WebブラウザではなくデスクトップアプリのWorkモードで開いているか確認してください．それでもなければ，プランやワークスペースの設定で使えない可能性があります． |
| ChatGPTで頼んでもSkillが使われない | インストール前から開いていたチャットでは使われません．**新しいチャット**を開いてください．それでも使われないときは，**@** で **対策問題集づくり** を選んでから頼んでください． |
| PDFではなく文章で出てきた | そのAIの環境ではPDFを作れなかったということです．出てきた文章をWordやGoogleドキュメントに貼り付けて，PDFで保存してください． |
| どの方法でも入らない | `exam-material-builder.zip` を展開し，中の `SKILL.md` と `scripts` フォルダの中身をチャットに添付して，「この手順に従って教材を作って」と頼めば，同じ流れで進められます． |

### 新しい版が出たとき

- **Claude**：手順2で **自動的に同期** をオンにしていれば，自動で最新になります（ZIPで入れた人は，古いスキルを削除してから，[準備](#準備zipファイルをダウンロードするgeminiの人)のリンクで最新のZIPをダウンロードして入れ直します）．
- **Gemini**：古いスキルを一覧から削除してから，[準備](#準備zipファイルをダウンロードするgeminiの人)のリンクで最新の **Gemini用の** ZIPをダウンロードし，同じ手順をやり直します．
- **ChatGPT**：Pluginsの画面でマーケットプレイスを更新し，**対策問題集づくり** の更新が出たら更新します．

---

## 版の一覧（過去の版のダウンロード）

ふだんは最新版（[Gemini用](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-gemini.zip)／[Claude用](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder.zip)）を使ってください．古い版は，前の動きに戻したいときなどに使います．Geminiの人は「Gemini用」，Claudeの人は「Claude用」の列からダウンロードしてください．入れ方は最新版と同じです．

| 版 | 主な変更 | Gemini用 | Claude用 |
|---|---|---|---|
| v1.20.1（最新） | 国語・数学・地理の設問の型のメモを本番の冊子と見比べて直した（国語と数学はページ画像の文字認識で読んだ．地理は令和8年度の冊子も読んだ）．国語は第1問が評論1つ・問1が漢字，古文・漢文の設問の並び，地理は選択肢の組合せ表の形と大問の並びなど | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.20.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.20.1.zip) |
| v1.20.0 | 設問の型と難しさの出どころのメモを，共通テストの数学Ⅰを除く全科目（外国語は英語だけ）に広げた（国語，数学Ⅰ・Ａ，数学Ⅱ・Ｂ・Ｃ，理科8科目，地理歴史・公民8科目，情報Ⅰ，英語リスニング）．各メモの冒頭に大問ごとの配点・解答数を載せた．講師の頼み方は変えない | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.20.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.20.0.zip) |
| v1.19.0 | 共通テストの英語（リーディング）に，本番（令和7・8年度）の設問の型と難しさの出どころのメモを同梱した（場面設定，資料の組み合わせ，問い方，選択肢の番号と数，根拠の数・推論の段数・誤答の作り方）．講師の頼み方は変えずに，仕様書・作問・検品で自動で使う | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.19.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.19.0.zip) |
| v1.18.1 | 共通テストのリーディングの出来事の並べ替えは，本番と同じく選択肢を空欄より1つ多くし（5つから4つ），1つを順序に入らないダミーにする決まりを追加した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.18.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.18.1.zip) |
| v1.18.0 | B4（順番どおり）で，問題の途中でめくらずに済むよう白紙の面を挟む処理をやめた．大問は次の面に続け，同じ紙のおもてとうらにかかるときは片面印刷をすすめる文を出す | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.18.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.18.0.zip) |
| v1.17.0 | 選択肢の難しさを難易度プロファイルの対象にした．英語は選択肢の3音節以上の語の割合と CEFR-J で B2以上の語の割合，日本語の科目は選択肢の字数と漢字の割合，全科目で正答・誤答と本文の重なり（言い換えの強さ・誤答の紛らわしさ），数学は解答群の選択肢の数・字数・式や数値だけの選択肢の割合．共通テストのプロファイルを測り直した（本番の正解表と選択肢を突き合わせた） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.17.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.17.0.zip) |
| v1.16.0 | 英語の読解の本文（記事・掲示・ウェブページなど）を，本番と同じく題名・見出し・表・図・語注まで含めて1つの枠で囲めるようにした（`passage` に `blocks` を入れる）．英語の題名は欧文書体で組む．解答・配点表を必ず1ページに収めるようにした（左右2列でも収まらなければ表の文字だけを小さくする．下限8pt．解説の文字の大きさは変えない）．選択問題（`optional`，`optional_count`），配点に付ける記号（`mark`）と独自の注記（`score_table_notes`）に対応し，設問番号のない表は「設問」の列を省くようにした（共通テストの数学の解答表の形） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.16.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.16.0.zip) |
| v1.15.0 | 解答群を枠で囲み，選択肢が5つ以上なら2列に並べるようにした．日本語の文を文節の途中（「とするこ／と」など）で改行しないようにした（`budoux` を使う．入れられない環境では今までどおり）．数学の共通テストのプロファイルを，作った問題と同じ数え方（解答群も問題文に数える）で測り直した（数学Ⅰ，数学Ａは問題JSONの形の基準データで測った）．式の中の1文字だけの大文字（角の大きさ $A$，面積 $S$ など）を斜体にした（点の名前 AB，∠A の A は立体のまま） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.15.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.15.0.zip) |
| v1.14.0 | 問題文の書き方のルールを追加した．解き方（定理・公式の名前や式，次の一手）を問題文や会話に書かない．会話文は1か所2〜4行で枠に入れて導入だけに使い，字数合わせの文で埋めない．ヒアリングで「問題文の分量」（本番と同じ／約半分など）を聞く．検品の項目に追加．`difficulty_stats.py` で解答群（`choices` ブロック）も問題文として数えるようにした（本番の書き起こしと同じ数え方） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.14.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.14.0.zip) |
| v1.13.1 | 解答を空欄ごとに分けたとき（同じ設問番号が続くとき）に `check_pair.py` が「設問番号が一致しない」と誤って出す不具合を直した．⓪ で始まる解答群の正答も調べるようにした．`difficulty_stats.py` で，`profile` に渡した書き起こしの `$…$` を数える前に √ や ／ に直し，`$` の外の `\dfrac` `\sqrt` なども式として数えるようにした（`mathrender.py` を読めない環境で式の複雑さが小さく出ていた）．`mathrender.py` を読めないときは警告を出す | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.13.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.13.1.zip) |
| v1.13.0 | 信州大学 前期日程・英語（令和4〜7年度）の試験プロファイルを同梱（`references/exams/shinshu/`）．英文の本文に「ア」などの記号が少し入っても欧文書体で組むようにした．どの大問も1ページ（面）に収まらないときは文字を最小の大きさにして，面が増えすぎないようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.13.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.13.0.zip) |
| v1.12.1 | 数学（数学Ⅰ，数学Ａ／数学Ⅰ／数学Ⅱ，数学Ｂ，数学Ｃ）の共通テストのプロファイルに，小問の数と式の複雑さを追加した（問題のページ画像を読んで測り直した） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.12.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.12.1.zip) |
| v1.12.0 | 共通テスト（本試験）の試験プロファイルを同梱（`references/exams/kyotsu/`．全科目，外国語は英語だけ．リスニングはスクリプトで測定） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.12.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.12.0.zip) |
| v1.11.0 | 数式に対応した．文中の `$…$` をLaTeXの書き方で書くとTypstで組む（縦の分数・根号など）．空欄［ア］を枠付きの □ア にする．本文のフォントにない文字（⓪ など）も組めるようにした．解答群の `choices` ブロックを追加．背の高い数式の行が重ならないよう行の間隔を自動で調整．PDFの検証で数式の画像を考えに入れるようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.11.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.11.0.zip) |
| v1.10.5 | 直方体の頂点Hの名前をさらに2pt左に移した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.5-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.5.zip) |
| v1.10.4 | 直方体の頂点Hの名前をさらに1pt左に移した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.4-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.4.zip) |
| v1.10.3 | 直方体の頂点Hの名前をさらに1pt左に移した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.3-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.3.zip) |
| v1.10.2 | 直方体の頂点Bの名前を5pt下に，Hの名前を2pt左に移した．点の名前を pt 単位で微調整できる label_offset を追加 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.2-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.2.zip) |
| v1.10.1 | 直方体の頂点Bの名前を上の面の中（頂点のすぐ上），Hの名前を手前の面の中（頂点の右下）に置くようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.1.zip) |
| v1.10.0 | 図の中に式を入れない決まりにした（複数のグラフがあるときだけ，図の外のそのグラフのそばに式を置く）．問題の図から答えが読み取れないかを確認するようにした（読み取りが主旨の問題は除く）．直方体の頂点BとHの名前の位置を直した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.10.0.zip) |
| v1.9.3 | 図の見本の大問2で，グラフの中に式（y＝… の文字）を入れないようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.3-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.3.zip) |
| v1.9.2 | 図から読み取る値（箱ひげ図の四分位数，度数など）が目盛りの上にあるかを調べるようにした．箱ひげ図・散布図に細かい目盛りと方眼を付けられるようにした．図の見本の大問4を，四分位数が読み取れる図に直した | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.2-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.2.zip) |
| v1.9.1 | 解答・配点表の「得点」の列をなくし，「正否」の列だけにした．小計と合計の行の「正否」の欄に点数を書き込めるようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.1.zip) |
| v1.9.0 | 図（平面図形・関数のグラフ・数直線・統計のグラフ・立体）を描く `figure` ブロックを追加．図の条件チェック，解説での使い回し，問題冊子の先頭の注記 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.9.0.zip) |
| v1.8.0 | 本番の問題PDFを読んで難易度を数値で測り，作った問題を本番の範囲に合わせて自動で直す（`difficulty_stats.py`） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.8.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.8.0.zip) |
| v1.7.0 | 解答・解説PDFの1ページ目に解答・配点表（正解・配点・正否・得点，小計・合計）を追加 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.7.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.7.0.zip) |
| v1.6.0 | 最初に作成時間の目安を示す．問題冊子と解答・解説をそれぞれ作成→検品→納品の段階で進める．B4順番どおりで大問が1面に収まらないときは白紙の面を挟む | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.6.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.6.0.zip) |
| v1.5.2 | 文字の最小サイズをA4・B4とも12ptにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.2-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.2.zip) |
| v1.5.1 | 大問が収まらないときに本文を減らす案を出さないようにした．下の不具合を修正 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.1.zip) |
| v1.5.0 ⚠ | 両面印刷でページをめくりながら解かせないことをページの基本ルールにした（**不具合あり**．下を参照） | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.5.0.zip) |
| v1.4.1 ⚠ | 単元モードは大問を続けて詰めるのを既定にし，難易度の配分は必ず講師に聞く | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.4.1-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.4.1.zip) |
| v1.4.0 ⚠ | 単元モード（学年・教科・単元名で範囲を決めて演習プリントを作る）を追加 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.4.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.4.0.zip) |
| v1.3.0 ⚠ | 資料が見つからないときの進め方を追加 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.3.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.3.0.zip) |
| v1.2.0 ⚠ | B4に2ページずつのとき，ページの並べ方（順番どおり／中とじ冊子）を講師に聞く | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.2.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.2.0.zip) |
| v1.1.0 ⚠ | 問題冊子の判型（A4／B4中とじ冊子）を選べるようにした | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.1.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.1.0.zip) |
| v1.0.0 ⚠ | 初版 | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.0.0-gemini.zip) | [ZIP](https://github.com/YukiKiryo/exam-material-builder/raw/main/releases/exam-material-builder-v1.0.0.zip) |

### 確認されている不具合

- **v1.0.0〜v1.5.0（⚠の版）**：PDFの検証スクリプト（`validate_pdf.py`）が，ページ番号やフッターの小さい文字（9pt）を本文の文字として数えてしまいます．そのため，本文が少ないページがあると「本文の文字の大きさがページによって違う」と**誤って不合格**になることがあります．作られるPDFそのものには問題ありません．v1.5.1で直しました．

---

## 中身（作りを知りたい人向け）

```
.
├── .agents/plugins/marketplace.json      # ChatGPT用マーケットプレイスの定義
├── .claude-plugin/marketplace.json       # Claude用マーケットプレイスの定義
├── releases/                             # ZIPで入れる人向けのZIP（最新版と各版．Gemini用は名前に -gemini が付く）
├── time-logs/                            # 作成時間の記録（目安を見直すための参照用．ZIPには含めない）
├── tools/                                # Skillの外で使う道具（講師やメンテナンスする人のパソコンで実行）
│   ├── download_kyotsu.py                # 共通テストの問題・正解PDFを大学入試センターからまとめてダウンロード
│   ├── kyotsu_profiles/build.py          # ダウンロードしたPDFから試験プロファイルを作る
│   └── kyotsu_profiles/apply_transcribed.py # ページ画像から書き起こした問題文で指標を測り直す
└── plugins/exam-material-builder/
    ├── plugin.json                       # プラグインの定義
    ├── .codex-plugin/plugin.json         # ChatGPT・Codex用の表示設定
    ├── .claude-plugin/plugin.json        # Claude用のプラグイン定義
    └── skills/exam-material-builder/     # Skill本体（ZIPで入れるときはこのフォルダ）
        ├── SKILL.md                      # AIが読む手順書
        ├── scripts/
        │   ├── build_pdf.py              # JSON → PDF（大問ごとに1ページ，文字サイズ自動調整）
        │   ├── check_pair.py             # 問題と解答の対応チェック
        │   ├── difficulty_stats.py       # 本番と作った問題の難易度を数値で比べる
        │   ├── figures.py                # 図を描く（build_pdf.py から使う）
        │   ├── mathrender.py             # 数式（$…$）・解答の枠をTypstで組む（build_pdf.py から使う）
        │   └── validate_pdf.py           # PDFの検証と確認用画像の作成
        ├── references/                   # ヒアリング項目，仕様書の雛形，科目別の注意，JSON書式，確認リスト，難易度の測り方
        │   ├── exams/kyotsu/             # 共通テストの試験プロファイル（数値だけ．README.md に一覧と注意）
        │   └── exams/shinshu/            # 信州大学前期日程・英語の試験プロファイル（数値だけ）
        └── assets/                       # 見本のJSON（図の見本は sample_figures.json）
```

自分のPCで動かす場合（Python 3.9以上）：

```bash
pip install reportlab pdfplumber pypdfium2 typst
cd plugins/exam-material-builder/skills/exam-material-builder
python scripts/build_pdf.py assets/sample_problem.json 問題.pdf
```

## ライセンス

[MIT License](LICENSE)．自由に使用・改変・再配布できます．再配布するときは著作権表示とライセンス文を残してください．

ただし `references/cefrj_wordlist.tsv` は，CEFR-J Wordlist Version 1.5（東京外国語大学 投野由紀夫研究室．著作権は同研究室）から語とレベルを取り出したもので，MIT License の対象外です．研究・商用とも無償で使えますが，使うときは出典を明記してください（Tono, Y. (Ed.) (2020). The CEFR-J Wordlist Version 1.5. Tokyo University of Foreign Studies. http://www.cefr-j.org/download.html）．

## 不具合・要望

GitHubの **Issues** からお知らせください．
