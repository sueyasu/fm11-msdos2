# MS-DOS 2.11 for FM-11

富士通 FM-11（8088 / NEC V20）への MS-DOS 2.11 移植プロジェクトです。

## 現状

Microsoft公式公開ソース（上流の全156ファイルとライセンス）を原本どおりに取り込み済みです。Stage 1: FM-11用2D IPL・IO.SYS・FAT12イメージ生成を実装中です。起動動作は未確認です。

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

## Stage 1: 2D起動イメージ

Ubuntu 24.04: `sudo apt install python3 make dosbox xvfb xauth nasm`

`make boot-2d` (または `make`) で build/images/fm11_msdos2_2d.d88 と .raw を生成します。
128 KiB以上のRAM、8088またはV20、2D drive 0を使用します。Stage 1は128 KiB固定、A:のみ、ポーリングコンソール、時計はソフトウェア保持、書き込み検証とメディア交換は未完成です。実機・エミュレータ起動確認前の開発版です。
