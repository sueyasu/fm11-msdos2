# 総合検証・リリース準備（Stage 6）

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

Stage 5-Dは利用者の判断により完了。HLT導入・エミュレータのPTM最適化後、
MS-DOSのコマンド待機時CPU負荷は102.58%から2.00%に低下した。
CP/M-86も同程度。リセット時の断続的黒画面は再現しなくなったが、原因未確定。
再発時はリセット前にデバッグモニタで regs を採取する。

## ホスト側

```sh
make check
make test-build
make
make verify-images
```

verify-imagesは実際の5成果物（2D/2HD RAW・D88とHDD IMG）について、
BPB、予約領域のIO.SYS/MSDOS.SYS、2HD特殊起動面、FAT複製、
全ルートファイルの属性・サイズ・内容、クラスタ重複・孤立、
D88の物理セクタとRAWの一致を検査しSHA256を表示する。
新規生成直後のイメージ専用であり、ゲストで使用済みのイメージは対象外。

## ゲスト検証

すでに確認済みの機能も、最終ビルドで再確認する。使い捨てコピーを使用。

| 項目 | 操作 | 期待結果 |
|---|---|---|
| 起動 | 2D/2HD/HDD、8088/V20、128/256/1024 KiB | プロンプト、A/E/I、CHKDSKのRAM量 |
| ディスク | A～I、異媒体6方向のCOPY、4 KiB超ファイル、FC /B | 内容一致、CHKDSKで異常なし |
| FORMAT/SYS | 空の2D/2HD/HDD、非起動ドライブ、/Sあり/なし | 正しい容量、転送先から起動 |
| バッファ | CONFIG.SYSのBUFFERS=2/16 | 再起動後RAM差、正常I/O |
| コンソール | EDLIN、Ctrl+C、Ctrl+S、連続入力 | 停止/再開、編集、入力正常 |
| AUX | PTY/実シリアルで送受信 | 欠落や停止なし |
| リダイレクト | DIR > LIST.TXT、SORT < LIST.TXT | ファイル入出力正常 |
| 外部コマンド | EDLIN/DEBUG/MORE/FC/FIND/SORT/EXE2BIN | 各用途で正常動作 |
| 時間制御 | fast/timedで起動・コピー・FORMAT | 正常完了 |
| リセット | 冷間起動、通常Reset、CPU変更+Apply+Reset | 初回から正常起動 |
| 負荷 | プロンプト待機、thread-load.py | HLT待機、以前の約2%と同程度 |

すべての組み合わせを過去に実測したという意味ではない。
未実測のV20、AUX、実機などは検証済みと記載しない。

## リリース条件

- ホスト検証の成功とゲスト検証結果の記録。
- Elliott氏のMIT同梱原本への切り替え後にビルド・実行を再検証する。ライセンス判断と配布時の注意は licenses.md を参照。
- 原本のMITライセンスとFM-11ライセンスを保持する。
- 利用者向けREADMEから開発段階名と過去の障害記述を分離する。
- 検証後にタグ・リリース文案を作成する。現時点ではタグやバイナリを公開しない。

## CLOCK-1 regression

See [clock.md](clock.md) for timer, midnight, leap day, FAT timestamps,
media transfers and idle CPU checks. JP-3 guest API and shell tests
accepted by the maintainer; CLOCK-1 guest verification pending.

## 日本語化の確認結果

利用者による日本語表示・入力、辞書変換、ANSI・外部コマンド・統合検証、
JP7標準API、MASM 1.10/LINK 2.00の対話式アセンブル・リンク・EXE実行が完了。
辞書専用2D/2HD FDについても利用者が動作を確認した。
JP-7Cの追加ROM比較は利用者の判断で省略した。
前期標準ROM・実機、Kermit/Small-Cは未検証。過去の個別テストを全構成での
実測と解釈しない。最終ビルドのホスト検証と配布準備は release.md を参照。
