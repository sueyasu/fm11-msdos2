# リリース準備

日本語化開発および辞書専用FDの利用者確認は完了。
ここでは通常利用者向け配布物を整理する。タグ名・公開日時はまだ確定しない。

## 配布物の構成案

| 区分 | 収録対象 |
|---|---|
| 英語版 | build/images/ 直下の2D/2HD D88・RAW、HDD IMG |
| 日本語版 | build/images/ja-skk/ の2D/2HD D88・RAW、HDD IMG |
| 辞書専用FD | build/images/skk/ の2D/2HD D88・RAW、必要に応じ辞書単体 |
| 共通文書 | README.md、docs/japanese-usage.md、LICENSE、LICENSE.FM11、Elliott原本のCOPYING.TXT/README.TXT、docs/licenses.md |
| SKK対応ソース | 固定S/M/L原本（配布辞書に対応するもの）、原本の著作権・ライセンス通知、GPL v2全文、変換およびイメージ生成に必要なソース |

英語版・日本語版・辞書FDは分けて配布可能。
試験辞書版、診断・アプリケーション試験用イメージ、任意のAPP_DIRファイル、
MASM、作業ディレクトリ、ROMは通常配布に含めない。
日本語版の現行イメージにはJPAPI、JPTEST、JPTOOLS、ANSITEST等の確認用
ファイルが残る。削除する場合は別途イメージ生成・検証の変更が必要で、
READMEの整理だけでは削除されない。

## 最終ホスト検証

使用中のディスクを退避してから実行する。

```sh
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
辞書の対応原本とライセンスを確認し、アーカイブ内容を検査する。
アーカイブ生成の自動化は別途実装する。

## ゲスト確認

既に実施済みの網羅テストを繰り返す必要はない。
最終配布候補のコピーで代表構成の起動・日本語入力・辞書利用を
短時間確認する。未確認の前期ROMと実機を検証済みとしない。
JP-7Cは省略済み。

## 公開

利用者向けREADMEの整理後、最終成果物の確認と配布用アーカイブの生成を行う。
バージョンとリリース文案を確定し、管理者がタグ・公開を行う。
現時点ではタグやリリースは作成しない。
