# HDD-3 ディスク管理

FDISKは引数なしで起動する。m=ヘルプ、p=一覧、n=作成、d=削除、a=アクティブ切替、o=空のMBR、w=書込終了、q=破棄終了。変更はwまでメモリ上のみ。番号1～4はI:～L:固定。nは番号と1～16 MiB（Enterで最大）を入力する。最大の連続空き領域（16 MiB上限、同容量なら低LBA優先）を使用する。任意のスロットを削除できる。空のHDDや旧形式からの移行はoで明示的に初期化する。wはFD起動・FDカレント時のみ許可し、確認後に書き込む。新規VBRだけをゼロにし、FATとルートはFORMATに任せる。書込後はFDから再起動するまでHDD通常I/Oを拒否する。未フォーマットのドライブはFORMATするまで通常利用しない。

make fdisk で build/system/FDISK.COM を生成する。HDD-4以降は2HD/HDDに自動収録する。2Dには手動で収録可能。

## 確認
make; make japanese; make test-build; make fdisk
空HDDでFDISKを起動し、o/y、n/1/Enter、n/2/Enter、p、q。ディスクが変わらないことを確認。
再度同様に作成し、a/2、w/y。FDから再起動して FORMAT I:、FORMAT J: /S。HDD起動でJ:を確認する。
既存パーティションを保持してd/n/a/wの動作、空き領域再利用、FORMAT/SYSの従来媒体回帰を確認する。
