# homepage

[researchmap](https://researchmap.jp/Mabuchi-Shinya) の公開データから生成する個人サイトです。
公開先: https://shinya3333.github.io/homepage/

## 公開の設定（1回だけ）

**Settings → Pages → Build and deployment → Source** を **Deploy from a branch** にし、`main` ブランチの `/docs` を選びます。
**Actions → Build and deploy** は無効（Disable workflow）にします。

## 内容の更新

`docs/` の生成済みHTMLをそのまま公開しています。自動更新はありません。

```bash
python3 build.py
```

生成できたら `docs/` を commit して push します。
researchmap の API が 403 を返す場合は生成できず、`docs/` は前のまま残ります。

### API が使えないとき: 保存した HTML から更新する

```bash
python3 update_from_html.py --open
```

researchmap のページがブラウザで開きます。各タブで `Ctrl+S`（Webページ、HTMLのみ）を押して「ダウンロード」に保存し、次を実行します。

```bash
python3 update_from_html.py --push
```

- 追加と「投稿中・採録決定 → 掲載」の変化だけを反映します。削除や内容の修正は `docs/` を手で直します。
- 自動で反映するのは論文・MISC・講演発表・その他です。ほかの区分は件数が合わないときに知らせます。
- push せずに確かめたいときは `--push` を付けずに実行します。

## 手元で確認

```bash
python3 -m http.server -d docs 8000
```

## 数値の数え方

- 論文: researchmap の「論文」の全件（内訳として掲載済と投稿中・採録決定を表示します）
- 年度は4月〜翌3月です。掲載月がない論文は掲載年を年度とします
- 題名の末尾に `(投稿中)` `(accepted)` がある論文は、現在の年度に数えます

## 変更する場所

| 内容 | 場所 |
| --- | --- |
| researchmap にないリンク | `build.py` の `EXTRA_LINKS` |
| 章の順番・最初に表示する件数 | `build.py` の `LAYOUT` と `FOLD` |
| 冒頭の業績の数値・年度別グラフ | `build.py` の `stats` と `chart` |
| 色・レイアウト | `style.css` |
