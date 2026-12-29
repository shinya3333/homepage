# homepage

[researchmap](https://researchmap.jp/Mabuchi-Shinya) の公開データから生成する個人サイトです。
公開先: https://shinya3333.github.io/homepage/

## 初回の設定（1回だけ）

GitHub のリポジトリで **Settings → Pages → Build and deployment → Source** を **GitHub Actions** にします。
その後、**Actions → Build and deploy → Run workflow** を実行します。

## 内容の更新

researchmap を編集すれば、毎日 03:00（JST）ごろに自動で反映されます。すぐ反映したいときは Run workflow を実行します。
リポジトリが60日間更新されないと、GitHub が定期実行を停止します。その場合は Actions の画面から有効化し直してください。

## 手元で確認

```bash
python3 build.py && python3 -m http.server -d _site 8000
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
