# HDD-2 第一段階: FD起動時のパーティション認識

HDD-1の物理転送ABIを維持。DOSユニット8～11をMBRのスロット0～3に固定対応させる。
MBRは512バイト単位、物理MDCは256バイト単位。タイプ01のみ、開始LBA非ゼロ、
容量113～32768論理セクタ、重複なし、物理容量以内。全エントリの検証に失敗すると全HDDを非公開。
VBRは512 B/sector、8 sectors/cluster、73 reserved、2 FATs、128 root entries、
F8 media、12 sectors/FAT、MBRと同じ16bit総セクタ数、55AA署名を要求。
未割当スロットはDOSINIT用の仮BPBを返すが全I/Oを拒否する。
旧M2233BはOEM名と従来BPB一致で従来通りI:に公開。
DOSとSKKは共通VOLREAD/VOLWRITEで物理LBAへ変換する。
同一ビルドのSYS/FORMATは新形式HDDを拒否する。旧版ユーティリティは使用しない。
今回はFD起動時の認識/アクセスのみ。パーティション起動IPL、生成ツール、実機検証は次の作業。

署名のないM2233Bは従来のFORMAT用にI:を公開する。署名ありで不正な表は拒否。
