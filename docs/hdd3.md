# HDD-3 ディスク管理

FDISK.COM は開発用に make fdisk で生成する（配布イメージへの収録は後続）。
FDISK または FDISK /LIST は読み取り専用で、開始LBA・長さを16進論理セクタで表示する。
FDISK /INIT は全HDDを破棄して、論理LBA16から最大32768セクタずつ最大4個のFAT12を自動作成する。
各ボリュームは空のFAT・ルートディレクトリ・非起動VBRを持つ。I:をアクティブにする。
FDISK /ACTIVE 1～4 は既存のネイティブMBRのアクティブフラグを切り替える。
個別サイズ指定や個別パーティションの追加・削除は未実装。
変更はFD起動かつカレントドライブがFDのときに限り、確認後に行う。
変更後はHDDの通常I/Oを拒否するので、FDからリセットして再認識させる。
FORMAT I:～L: は対象のボリュームだけを初期化し、MBRと他ボリュームには触れない。
SYS I:～L: と FORMAT /S は予約領域へシステム転送し、起動可能マーカーを最後に設定する。
FDISKのアクティブ設定は別途行う。
旧M2233B非パーティション形式も引き続き利用可能。
旧版のユーティリティは混用しない。

## 確認

    make
    make japanese
    make test-build
    make fdisk

FDISK.COMをFDに追加し、使い捨ての空HDD（truncateで生成）をマウントしてFD起動。
FDISK /LIST、FDISK /INIT、リセット、FDISK /LIST、DIR I:～L:、CHKDSKを確認。
次に FORMAT J:、SYS J:、FDISK /ACTIVE 2、リセットしてHDDから起動しJ:を確認。
FORMAT K: /S、他パーティションのファイル保持、従来媒体のFORMAT/SYSも確認する。
