# HDD-1 下位ドライバ検証

HDDTEST.COM は 0760:0055 の HDD1 ABI 署名を確認し、0051 のモデル/容量問い合わせと 0049 の物理読み込みのみを使う。書き込み API は呼ばない。DOS 2.11 の通常の I: マッピングは M2233B のまま。HDD-2 のパーティション対応とは独立。

## 手順

1. make、make test-build、make hdd-test を実行。
2. 新しい英語版 FD から起動する。HDDTEST.COM は build/system から mtools 等で起動 FD のコピーのルートへ追加する（例: 2D raw に mcopy -i build/images/fm11_msdos2_2d.raw build/system/HDDTEST.COM ::HDDTEST.COM）。D88 ではなく RAW に追加してその RAW をマウントする。
3. エミュレータで対象モデルとサイズが一致する HDD イメージを設定し、FD 起動する。既存 HDD の変更は不要。HDDTEST を実行。
4. モデルコードと物理レコード数（16進）、HDD-1 RAW READ PASS を確認する。モデル変更時はリセットする。

モデルごとの空イメージは truncate -s <bytes> <new-file> で生成可能。既存ファイルに対して実行しない。読み出し結果の比較は繰り返し一致と転送末尾の番兵を検査するが、ゼロ充填イメージだけではアドレスの取り違えを識別できない。別途内容既知のイメージと比較する必要がある。

FAIL stage: 0 ABI、1 モデル/容量、2 先頭4KiB、3 末尾4KiB、4 末尾512B、5 16MiB境界、6 範囲外/個数拒否、7 拒否後の正常転送。

この診断は読み出しのみ。書き込み実機検証、既知パターンとの照合、HDD-2 のパーティションマッピングは未実施。
