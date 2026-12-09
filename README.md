# MS-DOS 2.11 for FM-11

富士通 FM-11（8088 / NEC V20）向けの MS-DOS 2.11 移植です。
英語版と日本語版を提供し、2D・2HDフロッピーディスクおよびHDDから起動できます。

## 特徴

- 128 KiB以上のRAMを自動認識（エミュレータの最大設定は1 MiB）。
- 2D/2HD FDD各4台、HDD 1台（MDC対応9モデル、最大4個のFAT12パーティション）。
- CON/AUX入出力、割り込み駆動のキー入力、待機時のHLT。
- DMAによる最大4 KiBの連続ディスク転送、DOS標準セクタバッファ。
- PTMによる50 Hzの時刻更新。
- 標準DOS API、基本的なANSIコンソール制御。
- 日本語版：Shift-JIS表示、日本語ファイル名、SKK方式のかな漢字変換、DBCS対応外部ユーティリティ。
- SYS、FORMAT、CHKDSK、EDLIN、DEBUG、MORE、FC、FIND、SORT、EXE2BINを収録。

主な動作確認は [fm11-emulator](https://github.com/sueyasu/fm11-emulator) 上で実施しています。
実機での動作確認は未実施です。

## ビルド

Ubuntu 24.04（GNU make 4.3以上）を使用します。

```sh
sudo apt install python3 make dosbox xvfb xauth nasm
make check
make test-build
```

初回は固定リビジョンのビルド依存物を取得します。
MS-DOSを別途インストールする必要はありません。

| ビルド対象 | コマンド | 生成先 |
|---|---|---|
| 英語版 | `make` | `build/images/` |
| 日本語版（開発・試験辞書） | `make japanese` | `build/images/ja/` |
| 日本語版（配布用・実用SKK辞書） | `make japanese-skk` | `build/images/ja-skk/` |
| 辞書専用FD | `make skk-floppy` | `build/images/skk/` |

各OSビルドは2D・2HD（D88/RAW）、HDD（IMG）を生成します。
日本語版を実用する場合は `make japanese-skk` を使用してください。
配布用イメージに確認用のJPAPI、JPTEST、JPTOOLS、ANSITEST等は含めません。
これらは `make japanese` で生成する開発用イメージに収録します。
FDDのみの環境では、併せて `make skk-floppy` を実行してください。

英語版は `make boot-2d`、`make boot-2hd`、`make boot-hdd` で媒体別にも生成できます。
新規生成直後のイメージを検査するには、対応する `make verify-images`、
`make verify-japanese`、`make verify-japanese-skk`、`make verify-skk-floppy` を実行してください。

詳細は [ビルド手順](docs/build.md) を参照してください。
再ビルドでイメージが上書きされるため、使用中のディスクは別の場所にコピーしてください。

## 起動と利用

メインCPUに8088またはV20、RAMに128 KiB以上を設定します。
FDDにはD88を推奨します。2HDのRAWは先頭面だけ物理セクタ長128バイトの特殊形式です。
従来の非パーティション形式HDDイメージにはM2233Bを選択します。新形式ではイメージ生成時のモデルと一致させます。
起動対象の物理ドライブ0にイメージをマウントし、対応する起動DIPを設定してリセットしてください。

| DOSドライブ | 物理ドライブ |
|---|---|
| A:～D: | 2D FDD 0～3 |
| E:～H: | 2HD FDD 0～3 |
| I:～L: | HDDのMBRスロット1～4（旧形式M2233BはI:のみ） |

起動時のカレントドライブはA:、E:、またはHDDの起動パーティション（I:～L:）です。
未マウントのドライブも文字を保持します。
FDD交換前にはゲスト側の書き込みを完了させてください。HDDの交換はリセットを伴います。

### システムコマンド

- `CHKDSK`：ディスク使用状況、認識RAM量と空きRAM量を表示。通常の確認では /F を付けないでください。
- `SYS B:`：現在のドライブから既存のFM-11 FAT12媒体へシステム3ファイルを転送。
- `FORMAT B:`：媒体を初期化。/S を指定すると起動可能なディスクを作成。全データが失われるため対象を確認してください。

FDISKは2HDおよびHDDイメージに収録します。2Dでは空き容量確保のため省略し、必要なら `make fdisk` で生成したFDISK.COMを別のFDに格納してください。

### HDDのパーティション管理

FDから起動し、`FDISK` を引数なしで実行します。`m` ヘルプ、`p` 一覧、`o` 空のMBR、`n` 作成、`d` 削除、`a` アクティブ切替、`w` 保存、`q` 破棄。変更を保存したらFDから再起動し、新規領域をFORMATします。起動対象はFORMAT /SまたはSYSでシステムを転送してください。

パーティション済みHDDの生成・検証については [HDD-4](docs/hdd4.md) を参照してください。

SYSとFORMAT /S は外部コマンドや辞書を転送しません。必要なファイルはCOPYしてください。
IO.SYS、SYS.COM、FORMAT.COM、FDISK.COMは同じビルドのものを使用してください。旧16 KiB IO.SYSと現行17 KiB IO.SYSは混用できません。

### CONFIG.SYS

`BUFFERS=nn`（1～99）でDOS標準ディスクバッファ数を設定できます。
初期値は128 KiBで8個、256 KiB以上で16個です。

時計はPTMで更新します。起動時にDATE/TIMEを設定してください。
RTCとの同期は行いません。

## 日本語版

漢字ROMを設定し、80桁25行・400ラインで起動してください。
標準ではコンソールの24行をアプリケーション、最下行をFEPステータス行として使用します。

Ctrl+\\ で英数とひらがなを切り替えます。
ひらがなモードで `Nihongo` と入力してSpaceを押すと漢字候補を検索し、
Spaceで次候補、Enterで確定します（対応する辞書が必要です）。
`KaKu` のような入力で送り仮名付き変換も利用できます。
FEPSTATUS=OFFにすると80×25表示に戻り、直接かな入力のみとなります。

### 辞書の選択

実用版の起動FDにはSKK-L由来の単漢字辞書 KANJI.DIC、
HDDには通常辞書 SKK.DIC と単漢字辞書 KANJI.DIC を収録します。
FDDだけで通常辞書を使用する場合は、辞書専用FDを追加してください。

| 辞書ディスク | イメージ名 | 辞書容量上限 |
|---|---|---:|
| 2D | fm11_skk_2d.d88 / .raw | 279.5 KiB |
| 2HD | fm11_skk_2hd.d88 / .raw | 950 KiB |

起動FDがA:、辞書FDがB:の場合のCONFIG.SYS：

```ini
FEPDICT=B:SKK.DIC,A:KANJI.DIC
```

2HDで起動FDがE:、辞書FDがF:の場合：

```ini
FEPDICT=F:SKK.DIC,E:KANJI.DIC
```

2Dと2HD、HDDを混在させることもできます。
辞書の設定、全角英数・記号・区点入力、候補操作などは [日本語版の利用方法](docs/japanese-usage.md) を参照してください。

### ANSIコンソール

英語版・日本語版ともにCON出力で次のANSI機能に対応します。

- CSI A/B/C/D、H/f：カーソル移動。
- CSI J/K：画面・行の消去（0/1/2、2Jはホーム移動）。
- CSI s/u、ESC 7/8：カーソル保存・復帰（後者は属性も保存）。
- SGR 0、1/22、7/27、30～37/39：属性リセット、高輝度、反転、前景色。
- CSI ?25h/l：カーソル表示・非表示。
- CSI 5n/6n：端末状態・カーソル位置応答。

AUXおよびファイルへの出力は変換しません。
独立した背景色、下線、点滅、キー再定義は未対応です。

## 制限事項

- 標準DOS 2.11 APIと上記ANSI機能を対象とします。富士通独自の日本語拡張API、IBM PC/PC-98 BIOS、DOS/V、DOS 3以降のAPIには対応しません。
- 日本語表示は利用可能な漢字ROMの字形に依存し、CP932拡張文字すべてをサポートするものではありません。
- FEPはゲスト側で動作します。ホストIME連携、連文節変換、厳密なSKK送り仮名別候補ブロックには対応しません。
- HDDは1台、最大4個の基本FAT12パーティション（各16 MiB以下）。拡張パーティション、FAT16、他機種のMBR形式は対象外です。DISKCOPY、RECOVER、PRINTは未収録。
- 後期標準サブシステムROMおよび互換ROMで日本語表示を確認しています。前期標準ROMと実機は未検証です。全構成の互換性を保証するものではありません。
- 現行ディスクは73論理セクタの予約領域を使用します。旧57セクタ形式のイメージは直接使用せず、旧版でファイルを退避して新規イメージに復元してください。

## ソースとライセンス

Microsoft公式 [MS-DOS](https://github.com/microsoft/MS-DOS) の v2.0 ディレクトリに含まれる2.11系ソース
（コミット `2d04cacc5322951f187bb17e017c12920ac8ebe2`）を基準とし、
上流ファイルを原本のまま保持しています。上流はMIT、FM-11独自コードは [LICENSE.FM11](LICENSE.FM11) を参照してください。

欠落していたIO.ASM/IO2.ASMはJohn Elliott氏の [msdos211.zip](https://www.seasip.info/DOS/msdos211.zip) から取得した原本を同梱しています。
ビルド用MASM 1.25は別途取得し、通常の配布物には含めません。

実用SKK辞書と辞書専用FDに収録する辞書データはGPL-2.0-or-laterです。
配布時には対応する原本、ライセンス、変換ソースを保持してください。
SKKの固定版原本（S/M/L）とライセンス文書は [third_party/skk/](third_party/skk/) に収録しています。
リリースに対応する原本と変換ソースは、同じリリースの Source code (zip / tar.gz) から取得できます。
原本の検証には `make check-vendored-skk` を使用してください。
詳細は [第三者ソースの出典とライセンス](docs/licenses.md) を参照してください。

## 開発者向け

開発経緯・検証手順は [docs/](docs/) に保存しています。
アプリケーションテスト用イメージや診断ビルドは [ビルド手順](docs/build.md) を参照してください。

### HDD下位ドライバの開発用テスト

`make hdd-test` で `build/system/HDDTEST.COM` を生成します。通常配布イメージには含めません。詳細は [HDD-1検証手順](docs/hdd1.md) を参照してください。
