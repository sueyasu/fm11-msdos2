# MS-DOS 2.11 for FM-11

富士通 FM-11（8088 / NEC V20）への MS-DOS 2.11 移植プロジェクトです。

## 現状

Microsoft公式公開ソース（上流の全156ファイルとライセンス）を原本どおりに取り込み済みです。Stage 1の2D起動とCOPYをエミュレータで確認済みです。Stage 2の2HD起動・異媒体間読み書きも確認済みです。Stage 3でM2233B HDD起動とRAM自動認識を実装しました。HDD起動・異媒体間コピー・CHKDSKによるRAM自動認識をエミュレータで確認済み。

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

`make boot-2d` で build/images/fm11_msdos2_2d.d88 と .raw を生成します。
128 KiB以上のRAM、8088またはV20、2D drive 0を使用します。RAMは128 KiB以上を自動認識し、ポーリングコンソール、時計はソフトウェア保持、書き込み検証とメディア交換は未完成です。

## Stage 2: 2HD起動イメージ

`make boot-2hd` で同じ build/images/ に fm11_msdos2_2hd.d88 と .raw を生成します。`make` は2D・2HD・HDDイメージを生成します。2HD FDD0を有効にしてD88をマウントしてください。ドライブ文字は固定です（A:～D:が2D、E:～H:が2HD、I:がHDD）。両イメージは同一のIO.SYSとDOS本体を使用します。詳細は [docs/stage2.md](docs/stage2.md) を参照してください。

## Stage 3: HDD起動とRAM自動認識

`make boot-hdd` で `build/images/fm11_msdos2_hdd.img` を生成します。M2233B (315 cylinders, 4 heads, 32 sectors of 256 bytes) を選択し、HDD起動を有効にしてください。HDD起動時の初期カレントドライブはI:です。現時点で他のHDDモデルには対応しません。詳細は [docs/stage3.md](docs/stage3.md) を参照してください。

## CHKDSK

`make chkdsk` は Microsoft 公式ソースの CHKDSK 2.30（DOS 2.11対応）から `build/system/CHKDSK.COM` を生成します。通常の `make` および各 boot ターゲットで全媒体のルートディレクトリに自動収録されます。起動後 `CHKDSK` を実行すると、ディスク使用量に続いて `bytes total memory` と `bytes free` が表示されます。検証時には修復オプション `/F` を付けないでください。

## Stage 4-A: SYS

`make sys` で `build/system/SYS.COM` を生成し、通常の起動イメージにも収録します。現在のドライブを転送元として `SYS drive:`（A:～I:） を実行します。転送先は既存のFM-11 FAT12形式に限ります。詳細は [docs/stage4.md](docs/stage4.md) を参照してください。

## Stage 4-B: FORMAT

`make format` で `build/system/FORMAT.COM` を生成します。`FORMAT drive:`（A:～I:） でデータ用に初期化し、`/S` を追加すると起動可能なシステムディスクを作成します。実際の起動ドライブと現在のドライブは保護します。2D/2HDは物理フォーマット、M2233Bは論理フォーマットです。対象の全ファイルが失われるため、テスト用の媒体を使用してください。

## Stage 5-A: FDD転送の高速化

2D/2HDの512バイト論理セクタを、2つの256バイト物理セクタのマルチセクタDMA転送に変更しました。HDD、IPL、2HD特殊ブート面、WRITE TRACKは従来の方式を維持します。詳細は [docs/stage5.md](docs/stage5.md) を参照してください。

## Stage 5-B: 連続セクタ転送

DOSの複数セクタ要求を最大4 KiB単位でまとめ、FDDは面境界で分割し、M2233B HDDもMDCの連続DMA転送を使用します。IPLとFORMATの物理フォーマットは変更しません。

## 固定ドライブ割り当て

A:～D: = 2D FDD 0～3、E:～H: = 2HD FDD 0～3、I: = M2233B。起動時の初期カレントドライブはA:/E:/I:です。未マウントでもドライブ文字は変わりません。IO.SYS・SYS.COM・FORMAT.COMを同時に更新してください。

## Stage 5-C: DOSディスクバッファ

DOS標準のセクタバッファを、128 KiB RAMでは8個、256 KiB以上では16個を初期値とするようにしました。起動ドライブの `CONFIG.SYS` に `BUFFERS=nn`（1～99）を記述すると変更できます。独自のトラックキャッシュや遅延書き込みは追加していません。キャッシュを保持するHDDの交換はエミュレータのResetで行い、FDDの交換前にはゲスト側の書き込みが完了していることを確認してください。

## 標準外部コマンド

通常の `make` で、Microsoft公式公開スナップショット（MIT）の EDLIN.COM、DEBUG.COM、MORE.COM、FC.EXE、FIND.EXE、SORT.EXE、EXE2BIN.EXE を原本のまま `build/system/` にコピーし、2D・2HD・HDDの全起動イメージのルートに収録します。`make utilities` はコピーのみ実行します。これらは公開資料の2.x用バイナリであり、2.11専用ビルドではありません。DOSバージョン判定が2.11を許容することを確認済みですが、FM-11上での実行確認は未実施です。CHKDSKは従来どおりソースからビルドし、SYS・FORMATはFM-11専用版を使用します。DISKCOPY・RECOVER・PRINTは媒体構成や割り込み、周辺機器との互換性を確認するまで収録しません。SYS/FORMAT /Sは従来どおり起動に必要な3ファイルのみ転送します。

## Stage 5-D: 割り込み駆動の入力

CONはSUB EVENT（IRQ3）、AUXは8251A受信（IRQ4）で入力をバッファリングし、ブロッキング入力の待機時はSTI/HLTを使用します。非ブロッキング入力・リダイレクト・出力処理は従来の意味を維持します。CON通知設定失敗時はポーリングにフォールバックします。入力FIFOは各63バイトです。

Stage 5-Dの起動障害切り分け中は、IRQ初期化をRE_INITに移し、DOSカーネルの待機処理・スタック拡張を保留しています。IRQ FIFOは維持しますが、コマンド待ち受け時のCPU負荷低減は未完了です。

BPB修正後の正常起動確認を受け、DOSカーネルのブロッキング入力待機と作業用スタック拡張を復活しました。IRQ初期化はRE_INITのままです。
