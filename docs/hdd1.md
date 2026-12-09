# HDD-1 下位ドライバ検証

HDDTEST.COM は 07A0:0055 の HDD1 ABI 署名を確認し、0051 のモデル/容量問い合わせと 0049 の物理読み込みのみを使う。引数なしでは書き込み API は呼ばない。DOS 2.11 の通常の I: マッピングは M2233B のまま。HDD-2 のパーティション対応とは独立。

## 手順

1. make、make test-build、make hdd-test を実行。
2. 新しい英語版 FD から起動する。HDDTEST.COM は build/system から mtools 等で起動 FD のコピーのルートへ追加する（例: 2D raw に mcopy -i build/images/fm11_msdos2_2d.raw build/system/HDDTEST.COM ::HDDTEST.COM）。D88 ではなく RAW に追加してその RAW をマウントする。
3. エミュレータで対象モデルとサイズが一致する HDD イメージを設定し、FD 起動する。既存 HDD の変更は不要。HDDTEST を実行。
4. モデルコードと物理レコード数（16進）、HDD-1 RAW READ PASS を確認する。モデル変更時はリセットする。

モデルごとの空イメージは truncate -s <bytes> <new-file> で生成可能。既存ファイルに対して実行しない。読み出し結果の比較は繰り返し一致と転送末尾の番兵を検査するが、ゼロ充填イメージだけではアドレスの取り違えを識別できない。別途内容既知のイメージと比較する必要がある。

FAIL stage: 0 ABI、1 モデル/容量、2 先頭4KiB、3 末尾4KiB、4 末尾512B、5 16MiB境界、6 範囲外/個数拒否、7 拒否後の正常転送。

## 既知パターンと書き込みの検証

専用の使い捨て HDD イメージのみを使用する。既存の HDD を接続しない。
生成ツールは既存ファイルを上書きしない。全256バイト物理レコードに32ビット LBA の反復を格納し、先頭16バイトは専用署名とする。

    python3 tools/mk_hdd_test.py create 16 /tmp/M2243B-test.img
    python3 tools/mk_hdd_test.py verify 16 /tmp/M2243B-test.img

モデル引数は16進 MDC コード（09, 0c, 15, 16 等）。FDから起動し HDDTEST /RW を実行する。通常の読み出し試験の後、署名と全書き込み対象の初期パターンを検査してから Y/N を尋ねる。Y でのみ書き込みする。低位 LBA、末尾4KiB、16MiB境界をまたぐ2KiB、高位 LBA にビット反転したパターンを書き、読み戻す。再実行時は新規イメージを生成する。エミュレータを終了してから：

    python3 tools/mk_hdd_test.py verify 16 /tmp/M2243B-test.img --written

ホスト側検証は全レコードを照合するので、対象外領域への誤書き込みも検出する。FAIL stage 8: 署名/先頭パターン、9: 書き込み前照合、10: 書き込み/読み戻し。HDD-2 は未実装。
