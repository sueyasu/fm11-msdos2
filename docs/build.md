# ビルド手順（Linux）

The DOS 2.11 kernel and command interpreter are rebuilt from the immutable
upstream snapshot; FM-11-specific code and image generation are separate.

On Ubuntu 24.04:

    sudo apt install python3 make dosbox xvfb xauth nasm
    make check
    make test-build
    make

The build runs original Microsoft MASM 1.25 (from neozeed/dos211, pinned revision
07303a0fa9566a9e5dda371925c2bdb040478371), LINK 2.00 and EXE2BIN in DOSBox. Dependencies are downloaded into
build/deps with pinned Git blob hashes. No DOS installation is required.
The missing kernel IO.ASM and IO2.ASM are John Elliott reconstructions from
his October 2018 msdos211.zip, vendored unchanged with its COPYING.TXT and
README.TXT. The archive and original blob hashes are recorded in licenses.md.
The build verifies the originals and adapts only generated copies; no PCjs
source download is needed.

Generated sources, logs, objects and map files are under build/core.
Successful output is build/system/MSDOS.SYS and build/system/COMMAND.COM.
The original DOSLINK and COMLINK determine object ordering. OEM switches,
2.11 includes, ISSPEC alias, trailing source padding and missing STDIO
includes are adjusted only in the generated copy. The WAIT constant is renamed
DWAIT, matching neozeed/dos211. The MASM 1.25 executable is fetched separately;
its redistribution terms are not established.

References:
- https://github.com/neozeed/dos211/tree/07303a0fa9566a9e5dda371925c2bdb040478371
- https://www.os2museum.com/wp/dos-2-11-from-scratch/
- https://www.pcjs.org/blog/2018/11/21/
- https://www.seasip.info/DOS/index.html

The original 2.x binaries under upstream/bin are not substituted for the
rebuilt 2.11 kernel and shell. Some external commands use the original
binaries; Japanese variants are rebuilt separately.

## Incremental builds

`make boot-2d`, `make boot-2hd`, `make boot-hdd` or `make` reuses existing DOS kernel and shell binaries
unless their build inputs have changed or required outputs are missing.
Changes under `fm11/io/` rebuild IO.SYS and the disk images, without
reassembling MSDOS.SYS or COMMAND.COM. Changes to the IPL or image builder
only rebuild the affected boot artifacts. GNU make 4.3 or newer is required
for grouped output targets (available on Ubuntu 24.04).

Use `make core` to build or update just the DOS kernel and shell,
`make io` to build or update IO.SYS, and `make rebuild-core` to force
reassembly of the kernel and shell. `make clean && make` rebuilds all
components. `make prepare` explicitly regenerates the core work directory.

## Link validation

The build checks LINK's ERRORLEVEL and requires a map for each linked
MSDOS, COMMAND and IO image. An `Unresolved Externals:` section is fatal,
even if LINK produces an EXE and EXE2BIN succeeds. Both core binaries
are validated before either is published in build/system. A missing or
malformed map also fails validation. No STACK segment warnings are not
fatal for these flat binaries. The original MAP and LOG files remain in
the work directories for investigation. A failed build must not be used
to generate a new boot image; previously generated disk images may
still exist and are not evidence of a successful current build.

Run `make test-build` for the host-side linker map validation tests.

Source preparation also normalizes the four CR/8Ah line endings in the
original TDATA.ASM before ordinary CR/LF conversion. This preserves the
COPIED_PRE definition and other affected lines without modifying the
upstream snapshot or message contents. Other high-bit bytes are preserved.

## CHKDSK utility

`make chkdsk` builds CHKDSK, CHKPROC and CHKMES in the original documented
link order, using the prepared 2.11 DOSSYM and existing tools. Its workdir
is build/chkdsk; it publishes build/system/CHKDSK.COM only after LINK map
and MZ/COM validation. No core rebuild is needed if the prepared core
outputs are current. All boot targets include the utility as a normal
FAT12 root file, not in the reserved boot payload. Existing image files
are regenerated when the utility changes; preserve any modified disks
before running make. The image generator's --chkdsk option is optional
for direct invocations.

## Final image verification

After make, run make verify-images on freshly generated, unmodified images.
This read-only check compares all three boot volumes against the actual
build/system binaries and IPLs, checks FAT chains and D88/raw equality,
and prints SHA256 for all five image files. It does not rebuild images
or substitute for guest execution. A modified guest disk is not expected
to pass this fresh-image check.

## 現行システム配置

IO.SYSは17 KiB、MSDOS.SYSの予約領域は19 KiB。
IPLは物理04000h～0CFFFhをロードします。
ドライバ/SYSINITは04000h～079FFh（14.5 KiB）、
ハードウェア処理は07A00h～083FFh（2.5 KiB）、
DOSカーネルは08400h～0CFFFh（19 KiB）です。
ハードウェアABIは07A0h、署名FM11SYS5。予約論理セクタ数は2D/HDDで73、2HDで74。
57セクタ形式の旧版イメージは互換性がありません。データを退避し
新しいイメージに復元してください。2HDは全トラックMFM（77×2×8×1024）で、旧2HDとは互換性がありません。2D/HDDの形式は維持しています。SYS/FORMATも新仕様に対応し、すべての起動イメージに収録されます。旧版のユーティリティやIO.SYSとは混用できません。

日本語版では辞書キャッシュをRAM末尾から確保します。
128/256/512/1024 KiB構成で1/8/16/32 KiB。
英語版にはこの確保はありません。

## 日本語版・辞書の生成と検査

```sh
make japanese
make verify-japanese
make japanese-skk
make verify-japanese-skk
make skk-floppy
make verify-skk-floppy
```

make japanese は試験辞書と確認用ファイルを含む開発用、
make japanese-skk はSKK辞書を含む配布用イメージを生成します。
生成先は build/images/ja-skk/ で、ファイル名は
fm11_msdos2_ja_2d.d88/.raw、fm11_msdos2_ja_2hd.d88/.raw、
fm11_msdos2_ja_hdd.img です。旧名のイメージは自動削除しません。
後者はJPAPI.COM、JPTEST.BAT/TXT、JPTOOLS.BAT、ANSITEST.TXTを
収録せず、JPAPI.COMのビルドにも依存しません。
skk-floppy はPythonのみで動作し、2D/2HD辞書専用FDと辞書単体を
生成します。SKK原本はbuild/skk/source/に固定ハッシュで保持します。
個別に skk-floppy-2d / skk-floppy-2hd も指定できます。
各検査は生成直後のイメージに対して行ってください。

## 開発用イメージ

- make boot-2d-diag：COPY診断用の英語版2D。
- make japanese-compat / verify-japanese-compat：JP7.COMを含む2HD。
- make japanese-apps / verify-japanese-apps：MASM 1.10、LINK 2.00と
  アプリケーション試験用2HD。APTEST.BATではMASMの対話プロンプトに
  APTEST、APRUN、NUL、NUL（拡張子なし）を入力します。
  手動の場合もMASM、LINK APRUN.OBJ;、APRUN.EXEの順です。
  期待表示は MASM/LINK 表ヂ。
  APP_DIR=/path/to/files を両ターゲットに指定すると任意の8.3ファイルを追加可能です。

通常の配布物に開発用イメージやMASMを含めないでください。
これらは利用者が明示的に生成するためのものです。

## SKK原本の管理

ライセンス文書は third_party/skk/ に収録。make vendor-skk は
固定S/M/L原本を同ディレクトリに取得し、SHAを検証します。
取得後に3ファイルをgit add/commitしてください。タグ付与前に
make check-vendored-skk を実行します。通常ビルドでは登録済み原本を
優先し、未登録時は従来のbuild/skk/source/を使用します。
