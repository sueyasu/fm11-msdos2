# リリース準備

日本語化開発および辞書専用FDの利用者確認は完了。
タグ名・公開日時はまだ確定しない。

## 配布構成

GitHub ReleasesにFDのD88ファイルを直接掲載する。ZIPへの
一括格納は必須ではない。英語版、日本語版、辞書専用FDをファイル名
またはリリース説明で区別する。日本語版の配布用イメージはファイル名に
_ja を含むため、アップロード時の改名は不要。RAWとHDD IMGはビルド可能だが、
配布対象に含めるかは管理者が決める。

| 区分 | 対象 |
|---|---|
| 英語版 | build/images/ 直下の2D/2HD D88 |
| 日本語版 | build/images/ja-skk/fm11_msdos2_ja_2d.d88、fm11_msdos2_ja_2hd.d88 |
| 辞書専用FD | build/images/skk/ の2D/2HD D88 |
| ライセンス | Microsoft LICENSE、LICENSE.FM11、Elliott COPYING.TXT/README.TXT、SKK原本の通知・GPL v2全文 |
| 対応ソース | リリースタグのソース、固定S/M/L原本、辞書変換・イメージ生成ソース |

[ライセンス一覧](licenses.md) に従って、ライセンス全文と出典・変更内容の説明を同じリリースで明示的に提供し、配布物との対応を
説明する。MITの通知はコピーに伴わせる必要があるため、D88だけを
切り離して再配布する場合にも通知を添えるよう案内する。
GPL v2第3条の同じ配布場所からの対応ソース提供を利用する。
ライセンス文書と固定版SKK原本をリポジトリ内で管理し、タグの
ソースアーカイブに収録する。S/M/L原本は登録済み。タグ付与前に make check-vendored-skk を実行し、
対応する原本・変換ソースがタグに含まれることを確認する。
単なる上流URLや最新ブランチへのリンクに依存しない。
ソースやライセンスをD88内に格納する必要はない。
公開時はリリース説明に辞書のGPL-2.0-or-laterと、同じリリースの
Source code (zip / tar.gz) が対応ソースであることを明記する。
MIT等の著作権・ライセンス通知も同じリリースで提供する。

試験辞書版、診断・アプリケーション試験用イメージ、任意のAPP_DIR
ファイル、MASM、作業ディレクトリ、ROMは通常配布に含めない。
make japanese-skk は確認用JPAPI.COM、JPTEST.BAT、JPTEST.TXT、
JPTOOLS.BAT、ANSITEST.TXTを収録しない。
make japanese / japanese-compat / japanese-apps は開発用のまま維持する。

## 最終ホスト検証

使用中のディスクを退避してから実行する。

```sh
make check-vendored-skk
make check
make test-build
make
make verify-images
make japanese-skk
make verify-japanese-skk
make skk-floppy
make verify-skk-floppy
```

必要に応じ make japanese / make verify-japanese も実施。
生成直後のファイルのSHA256と対象コミットを記録する。
配布対象を明示してコピーし、使用済みイメージを混入させない。
対応する辞書原本・ライセンス・タグのソースを確認する。

HDD-4のパーティション形式イメージを配布する場合は [HDD-4](hdd4.md) の生成・検証手順を使用する。FDISK.COMは英語版・日本語版とも2D/2HD/HDDに含める。HDDTEST.COMは配布しない。

## ゲスト確認

既に実施済みの網羅テストを繰り返す必要はない。
最終配布候補のコピーで代表構成の起動・日本語入力・辞書利用を
短時間確認する。前期ROMと実機は未検証。JP-7Cは省略済み。

## 公開

最終成果物の確認後、バージョンとリリース文案を確定し、
管理者がタグ・公開を行う。現時点ではタグやリリースは作成しない。
