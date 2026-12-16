# Noto Sans CJK JP に欠けている文字を足す

`Noto Sans CJK JP Regular` / `Noto Sans CJK JP Bold` のグリフPBFに、Noto Sans CJK JP が持っていない文字を、他の Noto フォントから足すためのスクリプトです。

## なぜ必要か

Noto Sans CJK JP は、日本語・英数・一部の記号しか持っていません。タイ語などの範囲は「中身が空のPBF」になっていて、ラテン拡張・キリル・ギリシャも一部の文字しかありません。

MapLibre GL JS 5系は、PBFの取得に成功すると、その中に文字がなくても端末のフォントに切り替えません。そのため、海外の地名のうち Noto Sans CJK JP にない文字は表示されません（6系はタイ語などを端末のフォントで描くので表示されます）。

## 方針

- 既存のグリフ（Noto Sans CJK JP）を必ず優先し、バイト列を変えない。足すのは、既存のPBFにない文字だけ。
- 足すのは、文字を1つずつ並べるだけで読める文字に限る。
  - 足す：ラテン拡張、IPA、ギリシャ、キリル、タイ、ラオ、アルメニア、ジョージア、エチオピア、句読点・通貨など
  - 足さない：アラビア、ヘブライ（右から左に書く）、インド系、チベット、ミャンマー、クメール、モンゴル（結合や並べ替えが必要）
- 足すグリフの基線は Noto Sans CJK JP に合わせる。フォントごとにアセンダーが違うため、`top` を補正している（Noto Sans は -2px、Noto Sans Lao は +1px。24px組みでの値）。

## 元にしたフォント

すべて SIL Open Font License 1.1。Copyright The Noto Project Authors（https://github.com/notofonts ）。
`notofonts/notofonts.github.io` の `fonts/<ファミリー>/unhinted/ttf/` から取得した Regular と Bold を使った。

| フォント | 版 |
|---|---|
| Noto Sans | 2.015 |
| Noto Sans Thai | 2.002 |
| Noto Sans Lao | 2.003 |
| Noto Sans Armenian | 2.008 |
| Noto Sans Georgian | 2.005 |
| Noto Sans Ethiopic | 2.102 |

## 結果（Regular / Bold とも同じ）

- 既存の 42,188 グリフは変更なし
- 3,159 グリフを追加
- 256 ファイルのうち 21 ファイルを変更、235 ファイルは変更なし

## 再生成の手順

```bash
# 1. グリフPBFを作るツール（Rust）
cargo install build_pbf_glyphs

# 2. 元のフォントを src/ に置く（<ファミリー>-Regular.ttf と <ファミリー>-Bold.ttf）
#    NotoSans, NotoSansThai, NotoSansLao, NotoSansArmenian, NotoSansGeorgian, NotoSansEthiopic

# 3. フォントごとにPBFを作る
build_pbf_glyphs src built

# 4. 既存のPBFに、欠けている文字だけを足す（fonttools が必要）
#    <既存フォントのルート> には、変更前の Noto Sans CJK JP Regular / Bold を置く
python3 merge.py <既存フォントのルート> built src out
```

`out/` に、256 ファイルそろった `Noto Sans CJK JP Regular` と `Noto Sans CJK JP Bold`、および集計の `merge_report.json` ができます。

- `pbf.py`：グリフPBF（glyphs.proto）の読み書き。グリフはバイト列のまま扱う。
- `merge.py`：足す文字ブロックの一覧、優先順、基線の補正を定義し、合成する。

## 既知の制限

- 5系では文字を並べるだけなので、タイ語で母音記号と声調記号が同じ子音に付くと重なる（例：ที่）。
- 1語の中で書体が混ざることがある（例：Łódź の Ł と ź は Noto Sans、ó と d は Noto Sans CJK JP）。
