# HDD-2 第一段階: FD起動時のパーティション認識

HDD-1の物理転送ABIを維持。DOSユニット8～11をMBRのスロット0～3に固定対応させる。
MBRは512バイト単位、物理MDCは256バイト単位。タイプ01のみ、開始LBAは2以上、
容量113～32768論理セクタ、重複なし、物理容量以内。全エントリの検証に失敗すると全HDDを非公開。
VBRは512 B/sector、8 sectors/cluster、73 reserved、2 FATs、128 root entries、
F8 media、12 sectors/FAT、MBRと同じ16bit総セクタ数、55AA署名を要求。
未割当スロットはDOSINIT用の仮BPBを返すが全I/Oを拒否する。
旧M2233BはOEM名と従来BPB一致で従来通りI:に公開。
DOSとSKKは共通VOLREAD/VOLWRITEで物理LBAへ変換する。
HDD-2時点のSYS/FORMATは新形式HDDを拒否したが、HDD-3で対応済み。旧版ユーティリティは使用しない。


署名のないM2233Bは従来のFORMAT用にI:を公開する。署名ありで不正な表は拒否。

## パーティション起動

MBRは物理レコード0～1、第二段IPLは2～3に配置。ROMは従来通り先頭512バイトをロードする。
第二段IPLがアクティブなタイプ01のエントリを選び、VBRと予約領域からIO.SYS/MSDOS.SYSを読み込む。
起動スロットをAH=80h～83hで通知する。従来IPLはAX=2のまま。
生成ツールは先頭ボリュームを論理LBA16から配置し、最大32768セクタずつ4個まで作成。
全ボリュームにシステムファイルを配置する開発用イメージ。HDD-4で同一ビルドのSYS/FORMAT/FDISKを収録する。
生成時に既存ファイルを上書きしない。

    make hdd-partition-tools
    python3 tools/mk_hdd_partitioned.py --model 16 --active 4 --output /tmp/m2243b-p4.img

モデルコード09/0c/15/16等、activeは1～4（存在するスロットのみ）。
FD起動からI～LのDIR/COPY/CHKDSKを確認した後、HDD起動でL:になることを確認する。
日本語版はmake japaneseの後 --system build/system-ja を指定できる。
辞書は必要に応じてmcopyのオフセット指定等で追加する。FDISK/FORMAT/SYS対応はHDD-3。

## IO.SYS配置 v4

HDD-2のドライバ/SYSINIT増加に合わせてIO.SYSを17KiB、DOS予約枠を19KiBに変更。HWSEG=07A0h、DOSSEG=0840h。全ロード範囲04000h～0CFFFh、BPB予約73セクタ、IPLは不変。新しいIO.SYS、MSDOS.SYS、SYS/FORMAT/HDDTESTを同じビルドから使用する。旧システムファイルと混在させない。旧システムからは新しい起動媒体を生成し直す。
