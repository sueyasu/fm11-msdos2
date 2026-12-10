# 日本語版の利用方法

## 日本語入力

起動時は英数モードです。Ctrl+\\ で英数とひらがなを切り替えます。
ひらがなモードの小文字ローマ字は直接確定します。nn または n' で「ん」。
大文字から入力すると読みを保持し、Spaceで変換します。

| 操作 | 動作 |
|---|---|
| Nihongo + Space | 「にほんご」の漢字候補を検索 |
| Space（候補表示中） | 次候補 |
| x または Ctrl+P（候補表示中） | 前候補 |
| Enter | 確定 |
| Esc | 変換取消、読みに戻る |
| BS | 未確定文字列の末尾を削除 |
| q | 未確定の読みを全角カタカナとして確定 |
| l | 未確定入力を確定して英数モードへ |
| L | 全角英数モード |
| Ctrl+J または Ctrl+\\（全角英数モード） | ひらがなへ |
| Ctrl+Q | 区点コード入力（区2桁・点2桁、Enterで確定） |

候補選択中に別のローマ字入力を始めると候補を確定します。
送り仮名付き変換は KaKu（書く）、YoMu（読む）など、
読みの先頭と送り仮名の先頭を大文字にします。送り仮名の最初の
かなが完成した時点で検索します。通常辞書が必要です。

ひらがなモードでは , . - [ ] が「、 。 ー 「 」」になります。
zh/zj/zk/zl は左・下・上・右の矢印、z/ z, z. z- z[ z] は
「・ ‥ … 〜 『 』」です。
拡張子のピリオドなどASCII記号は英数モードで入力してください。

区点コード入力は0402で「あ」、1601で「亜」。BSで修正、Escで取消。
区1～83、点1～94の範囲を受け付けます。未割当の区点は使用しないでください。

FEPSTATUS=ON（初期値）は80×24＋最下行ステータス表示。
読み入力中は >、候補選択中は * が表示されます。
候補番号・総数、使用中の辞書名も表示します。
FEPSTATUS=OFFでは80×25表示・直接かな入力となり、辞書変換、
未確定読みのq変換、区点コード入力は利用できません。

## 辞書の設定

```sh
make japanese-skk
make skk-floppy
make verify-japanese-skk
make verify-skk-floppy
```

起動イメージは build/images/ja-skk/ の fm11_msdos2_ja_2d.d88、
fm11_msdos2_ja_2hd.d88、fm11_msdos2_ja_hdd.img、辞書専用FDは build/images/skk/。
辞書単体は build/skk/SKK-2d.DIC、SKK-2hd.DIC、SKKL.DIC、KANJI.DIC。
日本語版の起動FDの単漢字辞書は全件を保持し、16 KiBの空き容量を残せない
場合にはビルドが失敗します。HDDには通常のL辞書と単漢字辞書を収録します。
辞書専用FDにはSKK.DICのみがあり、非起動ディスクです。

| 構成 | CONFIG.SYS |
|---|---|
| 2D起動＋単漢字のみ | FEPDICT=A:KANJI.DIC |
| 2D起動＋2D辞書FD | FEPDICT=B:SKK.DIC,A:KANJI.DIC |
| 2D起動＋2HD辞書FD | FEPDICT=E:SKK.DIC,A:KANJI.DIC |
| 2HD起動＋2HD辞書FD | FEPDICT=F:SKK.DIC,E:KANJI.DIC |
| HDD起動 | FEPDICT=I:SKK.DIC,I:KANJI.DIC |

最大4辞書をカンマまたはセミコロン（空白なし）で区切ります。
A:～I:のルートにある8.3形式のファイルを指定してください。
未指定時は起動ドライブのSKK.DICを検索します。
見つからない辞書・読みをスキップし、設定順に候補を検索します。
候補の重複排除は行いません。辞書専用FDは読み取り専用マウントを推奨します。

辞書専用FDの通常辞書はS/Mの収録読みを優先して、Lを含む候補を
容量内に収録します。送り仮名あり・なしに対応します。
読みごとに候補を保持しますが、Lの全語を収録するわけではありません。
FM11SKK2形式の変換辞書が必要です。生のSKK-JISYOファイルは使えません。

## 日本語版のメモリ

RAM末尾の1/8/16/32 KiB（128/256/512/1024 KiB設定時）を
辞書キャッシュとして確保します。CHKDSKの認識RAM量はこの領域を
除いた値です。FDDは媒体交換に備えて辞書を再検証します。

## 日本語外部コマンド

EDLIN、FIND、MORE、SORT、CHKDSK、FC、DEBUGを日本語向けに再ビルドします。
EDLIN/FINDは文字境界を考慮した検索、MOREは全角表示幅を考慮したページ送り、
SORTはShift-JISバイト順（/+nはバイト位置）、FC /C・/WはASCIIの
大小文字・空白だけを正規化します。DEBUGは日本語ファイル名の
後続バイトを変換しません。EXE2BINは従来版です。

## 確認用ファイル

TYPE JPTEST.TXT、TYPE ANSITEST.TXT、JPAPI、JPTEST、JPTOOLSは
make japanese で生成する開発用イメージに含まれる確認用ファイルです。
配布版（make japanese-skk）には含まれません。JPTESTは一時ファイルを
作成・削除します。書き込み可能な作業用コピーで実行してください。
JPAPIのANSI応答検査はローカルCONでリダイレクトせず、キーを押さずに実行します。

詳しい開発経緯は [japanese.md](japanese.md) を参照してください。
