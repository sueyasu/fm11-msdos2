# HDD-4 配布・検証

HDD-1～3の利用者動作確認済み。通常の2D/2HD/旧M2233Bイメージの生成先・名前は変更しない。
FDISK.COMは英語版、日本語版とも2HD/HDDに自動収録する。2Dは容量と辞書の空き容量を優先し省略する。
HDDTEST.COMは開発用のまま。

## 対応モデル

モデルコードは16進数。物理レコード長256バイト、論理セクタ長512バイト。
モデルコード04,05,08,09,0a,0c,14,15,16に対応する。
代表モデルは09=M2233B、0c=M2235B、15=M2242B、16=M2243B。
HDDは1台、最大4個のFAT12基本パーティション、クラスタ4KiB、最大16MiB/区画。
非パーティション形式は16 MiB未満の5モデル（04,05,08,09,0a）に対応。FATは12セクタに統一し、旧8セクタFAT形式との互換性は維持しない。
他機種のMBR、拡張パーティション、FAT16は対象外。

## 生成と検証

    make
    make japanese-skk
    make hdd-partition-tools
    mkdir -p build/images/partitioned build/images/ja-skk/partitioned
    python3 tools/mk_hdd_partitioned.py --model 16 --output build/images/partitioned/fm11_msdos2_m2243b.img
    python3 tools/mk_hdd_partitioned.py --model 16 --verify --output build/images/partitioned/fm11_msdos2_m2243b.img
    python3 tools/mk_hdd_partitioned.py --model 16 --system build/system-ja --skk --output build/images/ja-skk/partitioned/fm11_msdos2_m2243b.img
    python3 tools/mk_hdd_partitioned.py --model 16 --system build/system-ja --skk --verify --output build/images/ja-skk/partitioned/fm11_msdos2_m2243b.img

モデル・active(1～4、存在する番号のみ)を変更可能。
生成ツールは最大16MiBずつ最大4個、先頭LBA16から配置。
各パーティションに同一ビルドのシステムと管理・標準コマンドを収録する。
日本語実用版は指定したactiveパーティションに完全なSKK-L由来の通常辞書と単漢字辞書を置き、全パーティションのCONFIG.SYSから参照する。
指定区画に全ファイルが収まらない場合はエラーとし、辞書の切り詰めはしない。
既存イメージを上書きしない。--verifyは読み取り専用、生成直後の未使用イメージ専用。
MBR、IPL、エントリ、BPB、予約領域、FATの一致、全ファイルのチェーン・属性・内容、未使用領域、SHA256を検査する。
実際に使用するイメージは別の場所へコピーする。

## 最終確認

    make test-build
    make verify-images
    make verify-japanese-skk

2HDからFDISKを実行できること、生成したパーティション形式英語版・日本語版HDDの起動、I～LのDIR/CHKDSK、日本語辞書変換を代表構成で確認。
前期ROM・実機は未検証。リリースタグや公開は管理者が決定する。
