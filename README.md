# exam-material-builder（対策問題集づくりSkill）

塾・学校の講師向けのAI用Skillです．生徒の志望校や検定の**過去問・公式サンプルを調べ，その形式と難易度に合わせたオリジナルの対策問題集**を作ります．完成品は**問題冊子PDF**と**解答・解説PDF**の2つです．

- **全科目対応**：英語・国語・数学・理科・社会，英検・TOEICなどの検定
- **3つのAIで使える**：Claude，ChatGPT，Gemini（共通規格の SKILL.md 形式）
- **本番形式に合わせる**：設問形式・設問数・本文量・試験時間を調べてからそろえる
- **過去問を写さない**：過去問は形式と傾向の資料として使い，問題は新しく作る
- **見やすいPDF**：大問1つを1ページに収め，文字の大きさを全ページでそろえる
- **納品前の検証つき**：問題と解答の対応，文字のはみ出し，禁則などを自動チェック

| AI | 入れ方 | 動作確認 |
|---|---|---|
| Claude | ZIPをアップロード | 確認済み |
| Gemini | フォルダをアップロード | 確認済み |
| ChatGPT | デスクトップアプリでマーケットプレイスとして追加 | 確認済み |

---

## はじめに（初回だけ行う設定）

### Claude（claude.ai／デスクトップアプリ）

1. このページの右側にある **Releases** から，最新版の `exam-material-builder.zip` をダウンロードします．
2. Claudeの **設定 → Capabilities（機能）** を開き，**コード実行とファイル作成** をオンにします．
3. **Customize → Skills** を開き，**「＋」→「Create skill」→「Upload a skill」** を選んで，ZIPをそのままアップロードします．
4. 一覧に `exam-material-builder` が出て，スイッチがオンになっていれば完了です．

※ Team／Enterpriseプランでは，組織の管理者がSkillsを有効にしている必要があります．

### Gemini（gemini.google.com／アプリ）

1. **Releases** から `exam-material-builder.zip` をダウンロードし，展開（解凍）します．
2. Geminiの **Skills** ページを開き，**追加（Add／Create）→ アップロード** を選びます．
3. 展開してできた `exam-material-builder` **フォルダ**（中に `SKILL.md` があるもの）を選びます．
4. 一覧に出れば完了です．

※ Geminiアプリのスキル機能は2026年10月から順次提供中のため，アカウントによってはまだ表示されないことがあります．

### ChatGPT（デスクトップアプリ）

ChatGPTでは，このリポジトリを**プラグインのマーケットプレイス**として追加して使います．コマンド操作は不要です．

1. ChatGPTデスクトップアプリを開き，**Plugins（プラグイン）** を開きます．
2. **「＋」（Add）→「Add plugin marketplace」** を選びます．
3. **Source** に `YukiKiryo/exam-material-builder` と入力します．**Git ref** と **Sparse paths** は空欄のままにします．
4. マーケットプレイスの一覧から **「講師向け教材づくり」** を選び，**「対策問題集づくり」** をインストールします．
5. 新しいチャットを開いて使い始めます．

**更新があったとき**：Pluginsの画面でマーケットプレイスを更新（または一度削除して追加し直し）してください．

<details>
<summary>画面に「Add plugin marketplace」が出ない場合（コマンドで追加する方法）</summary>

1. [Node.js](https://nodejs.org/ja) の「LTS」版をインストールします．
2. ターミナル（Macは「ターミナル」，Windowsは「PowerShell」）で次を順に入力します．

   ```bash
   npm install -g @openai/codex
   codex
   ```

   画面の案内に従ってChatGPTのアカウントでサインインし，終わったらウィンドウを閉じます．

3. 次を入力してマーケットプレイスを追加します．

   ```bash
   codex plugin marketplace add YukiKiryo/exam-material-builder
   ```

4. ChatGPTデスクトップアプリを開き直し，Pluginsから上の手順4以降を行います．

</details>

※ ChatGPTのプラグインが使えるかどうかは，プランやワークスペースの設定によって変わります．

### うまく入らないとき

`exam-material-builder.zip` を展開し，`SKILL.md` と `scripts` フォルダの中身をチャットに添付して「この手順に従って教材を作って」と頼めば，同じ流れで進められます．

---

## ふだんの使い方

AIに次のように頼むだけです．Skillは自動で呼び出されます．

> 〇〇大学の一般選抜（英語）の大問3（文挿入）の対策問題を，本番と同じ難易度で5セット作って．生徒は段落のつながりをつかむのが苦手．

AIはこの順番で進めます．

1. **ヒアリング**：足りない情報（セット数，難易度，冊子の分け方など）を質問してきます．
2. **資料調査**：公式の過去問や出題形式を調べます．手元に過去問があれば，ファイルや写真を渡すと正確になります．
3. **出題仕様書の確認**：形式・分量・各回のテーマの案が出るので，OKか修正点を伝えます．
4. **作問 → 解答・解説 → PDF作成 → 検証**
5. **納品**：問題PDF，解答・解説PDF，再編集用のJSONが届きます．

コードを実行できない環境では，PDFの代わりにMarkdownで出力されます．その場合はWordやGoogleドキュメントに貼り付けてPDFで保存してください．

### 気をつけること

- **生徒の個人情報は入れないでください．**「生徒A」などの呼び方で十分です．
- **最終確認は講師が行ってください．** AIは正答や訳を検証しますが，誤りがゼロとは限りません．
- 過去問の本文は複製されませんが，講師が自分で用意した資料をAIに渡すときも，各試験の利用規約を確認してください．

---

## 中身

```
.
├── .agents/plugins/marketplace.json      # ChatGPT用マーケットプレイスの定義
└── plugins/exam-material-builder/
    ├── plugin.json                       # プラグインの定義
    ├── .codex-plugin/plugin.json         # ChatGPT・Codex用の表示設定
    └── skills/exam-material-builder/     # Skill本体（ClaudeとGeminiに入れるのはこのフォルダ）
        ├── SKILL.md                      # AIが読む手順書
        ├── scripts/
        │   ├── build_pdf.py              # JSON → PDF（大問ごとに1ページ，文字サイズ自動調整）
        │   ├── check_pair.py             # 問題と解答の対応チェック
        │   └── validate_pdf.py           # PDFの検証と確認用画像の作成
        ├── references/                   # ヒアリング項目，仕様書の雛形，科目別の注意，JSON書式，確認リスト
        └── assets/                       # 見本のJSON
```

自分のPCで動かす場合（Python 3.9以上）：

```bash
pip install reportlab pdfplumber pypdfium2
cd plugins/exam-material-builder/skills/exam-material-builder
python scripts/build_pdf.py assets/sample_problem.json 問題.pdf
```

## ライセンス

[MIT License](LICENSE)．自由に使用・改変・再配布できます．再配布するときは著作権表示とライセンス文を残してください．

## 不具合・要望

GitHubの **Issues** からお知らせください．
