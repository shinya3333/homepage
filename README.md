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

1. ログアウトした状態のブラウザで researchmap のページを開き、`Ctrl+S`（Webページ、HTMLのみ）で保存します。一覧は URL の末尾に `?limit=100` を付けます。
2. ファイルをこのフォルダに置き、次を実行します。

```bash
python3 update_from_html.py
```

追加と変更だけを `docs/` に反映します（削除はしません）。自動で反映するのは論文・MISC・講演発表・その他で、ほかの区分は件数が合わないときに知らせます。

## 手元で確認

```bash
python3 -m http.server -d docs 8000
```

## 数値の数え方

- 査読付き論文: 掲載済みで「査読有」のもの（投稿中・採録決定は含めません）
- 年度は4月〜翌3月です。掲載月がない論文は掲載年を年度とします
- 題名の末尾に `(投稿中)` `(accepted)` がある論文は、現在の年度に数えます

## 変更する場所

| 内容 | 場所 |
| --- | --- |
| researchmap にないリンク | `build.py` の `EXTRA_LINKS` |
| 章の順番・最初に表示する件数 | `build.py` の `LAYOUT` |
| 冒頭の業績の数値・年度別グラフ | `build.py` の `stats` と `chart` |
| 色・レイアウト | `style.css` |
