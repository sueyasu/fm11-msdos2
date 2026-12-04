# MS-DOS 2.11 for FM-11

富士通 FM-11（8088 / NEC V20）への MS-DOS 2.11 移植プロジェクトです。

## 現状

Microsoft公式公開ソース（上流の全156ファイルとライセンス）を原本どおりに取り込み済みです。FM-11用のIPL、IO.SYS、ディスクイメージ、ビルド環境は未実装です。

## 移植元

Microsoft の公式公開リポジトリ [microsoft/MS-DOS](https://github.com/microsoft/MS-DOS) の `v2.0` ディレクトリ（コミット `2d04cacc5322951f187bb17e017c12920ac8ebe2`）を基準とします。この公開資料には2.0と2.11のファイルが混在しています。移植対象は2.11系のソースです。

上流のライセンスは MIT です（[原文](https://github.com/microsoft/MS-DOS/blob/2d04cacc5322951f187bb17e017c12920ac8ebe2/LICENSE)）。

## 上流スナップショット

`upstream-manifest.json` は公式の `v2.0` 以下の156ファイルとライセンスのGit blob SHA・サイズを固定しています。
原本の取り込みと検証には次のコマンドを使用できます。

```sh
python3 tools/import_upstream.py
python3 tools/import_upstream.py --check
```

既存ファイルが原本と異なる場合は上書きせずに停止します。改行やDOS EOF文字も原本のまま保持します。上流ソースは直接編集せず、ビルド時の修正を別管理します。
