# MS-DOS 2.11 for FM-11

富士通 FM-11（8088 / NEC V20）への MS-DOS 2.11 移植です。2D・2HD・M2233B HDDからの起動に対応します。

## 対応機能

- RAM 128 KiB以上の自動認識（エミュレータの最大設定は1 MiB）。
- 2D/2HD FDD各4台、M2233B HDD 1台、固定ドライブ文字。
- CON/AUX入出力、割り込み駆動入力とブロッキング入力時のHLT待機。
- 512バイト論理セクタ、最大4 KiBの連続DMA転送、DOS標準セクタバッファ。
- SYS、FORMAT、CHKDSK、COMMAND.COM、EDLIN、DEBUG、MORE、FC、FIND、SORT、EXE2BIN。

主な動作確認は [fm11-emulator](https://github.com/sueyasu/fm11-emulator) 上で実施しています。実機での検証は未実施です。

## ビルド

Ubuntu 24.04、GNU make 4.3以上を使用します。

```sh
sudo apt install python3 make dosbox xvfb xauth nasm
make check
make test-build
make
make verify-images
```

初回は固定リビジョンのビルド依存物を取得します。詳しくは [ビルド手順](docs/build.md) を参照してください。再ビルドで生成イメージが上書きされることがあります。使用中のディスクは別の場所にコピーしてください。

| ターゲット | build/images/ に生成されるファイル |
|---|---|
| make boot-2d | fm11_msdos2_2d.d88 / .raw |
| make boot-2hd | fm11_msdos2_2hd.d88 / .raw |
| make boot-hdd | fm11_msdos2_hdd.img |
| make | 上記すべて |

`make verify-images` は新規生成イメージを読み取り専用で検証します。ゲストで変更したディスクを検査するものではありません。

## 起動と利用

メインCPUに8088またはV20を選び、128 KiB以上のRAMを設定します。FDDからの起動にはD88を推奨します。2HDのRAWは先頭面の物理セクタ長が128バイトの特殊形式です。HDDはM2233B（315シリンダ、4ヘッド、32セクタ、256バイト/セクタ）を選択します。起動対象の物理ドライブ0にイメージをマウントし、対応する起動DIPを設定してリセットしてください。

| DOSドライブ | 物理ドライブ |
|---|---|
| A:～D: | 2D FDD 0～3 |
| E:～H: | 2HD FDD 0～3 |
| I: | M2233B HDD |

起動時のカレントドライブはA:、E:、I:のいずれかです。未マウントのドライブも文字を保持します。HDDの交換はリセットを伴います。FDD交換前にはゲスト側の書き込みを完了させてください。

### コマンド

- `CHKDSK`：ディスク使用状況と認識RAM量（bytes total memory）、空きRAM（bytes free）。通常の確認では /F を付けないでください。
- `SYS B:`：現在のドライブを転送元とし、既存のFM-11 FAT12媒体にシステム3ファイルを転送します。
- `FORMAT B:`：対象を初期化します。`FORMAT B: /S` は起動可能なディスクを作成します。全データが失われるので、対象を確認してください。起動ドライブとカレントドライブは保護します。FDDは物理フォーマット、HDDは論理フォーマットです。

SYS/FORMAT /S は標準外部コマンドを転送しません。必要に応じてCOPYしてください。IO.SYS、SYS.COM、FORMAT.COMは同じビルドのものを使用してください。

### CONFIG.SYS

DOS標準のディスクバッファは128 KiBで8個、256 KiB以上で16個が初期値です。起動ドライブのCONFIG.SYSに `BUFFERS=nn`（1～99）を記述して変更できます。独自の遅延書き込みキャッシュは追加していません。

## 制限事項

- HDDはM2233Bのみ。DISKCOPY、RECOVER、PRINTは未収録。
- 標準外部コマンドの一部はMicrosoft公開の2.xバイナリをそのまま収録しています。2.11専用ビルドではありません。
- CONの通知設定に失敗した場合はポーリングにフォールバックします。AUX、リダイレクト、実機等の検証範囲は [総合検証](docs/validation.md) を参照してください。
- 時計はソフトウェア保持です。

## ソースとライセンス

Microsoft公式 [MS-DOS](https://github.com/microsoft/MS-DOS) の v2.0 ディレクトリ（コミット 2d04cacc5322951f187bb17e017c12920ac8ebe2）の2.11系ソースを基準とし、上流156ファイルとライセンスを原本のまま保持しています。上流はMIT、FM-11独自コードは LICENSE.FM11 を参照してください。

`upstream-manifest.json` で上流ファイルのSHAとサイズを固定しています。ビルド時の修正は生成作業ディレクトリのみで行います。欠落していたIO.ASM/IO2.ASMはJohn Elliott氏の [msdos211.zip](https://www.seasip.info/DOS/msdos211.zip) から取得した原本を同梱しています。付属のMITライセンスと著作者のREADMEを保持しています。詳細は [第三者ソースの出典とライセンス](docs/licenses.md) を参照してください。MASMはビルド時のみ取得し、リリースには含めません。

開発経緯は [docs/](docs/) に保存しています。

## 日本語対応の試験ビルド（JP-3）

`make japanese` は日本語表示用IO.SYSを使用したイメージを
`build/images/ja/` に生成します。通常の英語版とは別です。
`make verify-japanese` で生成直後のイメージを検証できます。
漢字ROM・80桁25行・400ラインの設定で起動し、`TYPE JPTEST.TXT`
を実行してください。JP-3ではDOSカーネルとCOMMAND.COMも日本語対応版を生成します。JPTEST.BATとJPAPI.COMで日本語ファイル名を試験できます。日本語入力FEP・ANSI・外部コマンドのDBCS対応は未完成です。
後期型標準ROMと互換ROMでJP-2の表示・スクロールを確認済みです。前期型標準ROMは共通コマンドを使用しますが実動作未確認です。

## 時刻の自動更新

英語版・日本語版ともPTMの50 Hz割り込みでDOS時刻を更新します。起動時のDATE/TIME設定は従来通り必要です。RTCとの同期は行いません。詳細は [CLOCK-1](docs/clock.md) を参照してください。

### ローマ字かな入力（JP-4試験版）

日本語版では Ctrl+\\ で英数→ひらがな→カタカナ→英数を切り替えます。起動時は英数です。かなは音節ごとに確定し、未確定ローマ字は表示しません。`nn` または `n'` で「ん」を入力できます。かな漢字変換は未実装です。

日本語版は標準で80×24のコンソールと25行目の青背景・白文字のFEPステータス行を使用します。CONFIG.SYSに `FEPSTATUS=OFF` を指定すると80×25に戻り、ステータス行を表示しません。`FEPSTATUS=ON` または指定なしで表示します。カーソル形状は変更しません。未確定ローマ字はカーソル位置の空白セルに限り一時表示します。かなモードでは `, . - [ ]` が `、 。 ー 「 」` になります。拡張子のピリオドは英数モードで入力してください。

日本語版のステータス行が有効な場合、かな入力は最下行で未確定文字列として保持します。EnterまたはSpaceで確定（次のEnter/Spaceは通常入力）、Escで取消、BSで末尾削除します。FEPSTATUS=OFFでは従来どおり即時確定です。Spaceでかな漢字変換・次候補、Enterで確定します。

### システム領域の変更（JP-5）
IO.SYSは16 KiB（非圧縮）、予約領域は73論理セクタです。英語版・日本語版共通です。旧57セクタ形式のイメージは新しいDOSでは使用しないでください。旧版でファイルを退避し、新規イメージに復元してください。SYS/FORMATも同じ版を使用してください。日本語版は将来のSKK辞書キャッシュ用にRAM末尾から1/8/16/32 KiB（128/256/512/1024 KiB設定時）を確保します。CHKDSKの認識RAM量はこの確保分を除いた値になります。辞書検索にはこの領域を使用します。

### SKK辞書によるかな漢字変換（JP-5B）
通常の make japanese は独自の小規模テスト辞書を収録します。実際のSKK辞書を使う場合は make japanese-skk を実行してください。固定リビジョンの辞書を取得し、2DにはS、2HDにはM、HDDにはLを変換して収録します。生成先は build/images/ja-skk/、検証は make verify-japanese-skk です。辞書は起動ドライブの SKK.DIC から検索します。SYS/FORMAT /Sでは辞書は転送しないので、必要に応じてCOPYしてください。送り仮名なしの単語変換を対象とし、連文節変換は未実装です。SKK辞書のライセンスはGPL-2.0-or-laterです（docs/licenses.md）。
