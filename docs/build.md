# Core build (Linux)

The first target is the Microsoft-style DOS 2.11 kernel and command interpreter,
not a bootable FM-11 image. The original snapshot is immutable.

On Ubuntu 24.04:

    sudo apt install python3 make dosbox xvfb xauth
    make core

The build runs original Microsoft MASM 5.10 (from the MIT-licensed MS-DOS 4
archive), LINK 2.00 and EXE2BIN in DOSBox. Dependencies are downloaded into
build/deps with pinned Git blob hashes. No DOS installation is required.
The missing kernel IO.ASM and IO2.ASM are John Elliott reconstructions obtained
from PCjs at a fixed revision; these are not redistributed in this repository.
Their redistribution terms have not been established. Review those terms
before distributing derived binaries.

Generated sources, logs, objects and map files are under build/core.
Successful output is build/system/MSDOS.SYS and build/system/COMMAND.COM.
The original DOSLINK and COMLINK determine object ordering. OEM switches,
2.11 includes, ISSPEC alias, trailing source padding and missing STDIO
includes are adjusted only in the generated copy.

References:
- https://www.os2museum.com/wp/dos-2-11-from-scratch/
- https://www.pcjs.org/blog/2018/11/21/
- https://www.seasip.info/DOS/index.html

The original 2.0 binaries under upstream/bin are not substituted for the
rebuilt 2.11 binaries. Runtime testing and FM-11 IO.SYS/IPL remain separate.
