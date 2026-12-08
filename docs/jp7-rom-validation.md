# JP-7C サブシステムROM間の互換性確認

**利用者の判断によりJP-7Cはスキップ。** 以下は参考用の未実施の検証計画。
互換ROM・後期標準ROMでの過去の動作確認は有効とするが、今回の比較は
実施していない。前期標準ROM・実機は未検証。日本語化開発は完了とする。

JP-7BはMASM 1.10/LINK 2.00によるアセンブル・リンク・EXE実行と
日本語表示の利用者確認をもって完了。Kermit/Small-Cは未検証。
JP-7Cは同一ビルド・同一設定でサブシステムROMだけを切り替える。
OSやROMに追加の機種固有APIを導入する段階ではない。

## 準備

```sh
make test-build
make japanese-compat
make verify-japanese-compat
```

build/images/ja-compat/fm11_msdos2_2hd.d88 の未変更コピーを
ROMごとに使用する。メインCPUは8088、RAMは256 KiB、2HDはE:、
漢字ROMは同じもの、FEPSTATUSはデフォルトON。起動ROMなどの
他の条件も固定する。必要な場合だけRAM/CPU/媒体を追加検証する。
検証はローカルCONで実施する。ROM名・版・可能ならSHA256を記録する。

## 実行手順（各ROMで同じ）

| 操作 | 合格条件 |
|---|---|
| 起動 | 日本語起動表示・日付時刻入力・プロンプト正常 |
| JPAPI | JP-3 API PASS / JP-6D ANSI PASS（実行中にキーを押さない） |
| TYPE JPTEST.TXT | 半角カナ・全角漢字、右端折返し、スクロール正常 |
| TYPE ANSITEST.TXT | 赤・高輝度・反転・消去・位置復帰、予約行維持 |
| JPTEST | 日本語ファイル名COPY/REN/DIR/DEL、JPAPI正常 |
| JP7 | JP-7 PORTABLE API PASS |
| FEP | Ctrl-\\でひらがな、Nihongo + Space + Enterで日本語、KaKuで書く、候補移動・取消・BS正常 |
| EDLIN | 日本語入力・保存・再読込・TYPEで一致 |
| FEPSTATUS=OFF | 必要に応じて別コピーで再起動、25行表示・直接かな入力 |

FEPテストはja-compatの独自辞書を前提とする。
前期標準ROMで文字表示が異なる場合は具体的な文字と位置を記録。
フォント収録字形の差異はDOSプロトコル不具合と区別する。
ROMの無断配布は行わない。

## 結果

| ROM | JP-7C結果 |
|---|---|
| 互換サブシステムROM | 今回の比較未確認 |
| 後期標準サブシステムROM | 今回の比較未確認 |
| 前期標準サブシステムROM | 利用者の既報では未所持。未検証 |

過去の日本語表示の確認と、今回の同一ビルド比較は区別する。
互換・後期標準ROMで合格し、前期ROMを入手できない場合は
前期ROM未検証を明記してJP-7を完了可能とする。
実機での動作確認を実施したとは記載しない。
