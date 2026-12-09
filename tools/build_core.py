#!/usr/bin/env python3
"""Build the MS-DOS 2.11 OEM kernel and shell on Linux using DOSBox."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import urllib.request
from patch_japanese import patch_japanese
from boot_layout import DOS_LIMIT

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "upstream"
WORK = ROOT / "build" / "core"
DEPS = ROOT / "build" / "deps"
OUT = ROOT / "build" / "system"
DOS211_PIN = "07303a0fa9566a9e5dda371925c2bdb040478371"
ELLIOTT = ROOT / "third_party" / "elliott-msdos211"
ELLIOTT_ORIGINALS = {
    "IO.ASM": (3380, "734d2e5707a52c37a47e25b6464db9f1c999c311"),
    "IO2.ASM": (720, "f104db8cf87bc1f101aa48522efcd3381543d78d"),
    "COPYING.TXT": (1159, "7b069951b870f693cc2f40c08401fd4ed1394812"),
    "README.TXT": (1253, "212e435762a1e6e0523cb5e4d8d28616082fbaec"),
}

def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def dependency(name, url, sha):
    DEPS.mkdir(parents=True, exist_ok=True)
    p = DEPS / name
    if not p.exists():
        data = urllib.request.urlopen(url, timeout=60).read()
        if blob_sha(data) != sha:
            raise RuntimeError("Dependency SHA mismatch: " + name)
        p.write_bytes(data)
    if blob_sha(p.read_bytes()) != sha:
        raise RuntimeError("Dependency SHA mismatch: " + name)
    return p

def clean(data):
    # DOS EOF/padding; preserve embedded bytes, including form feeds.
    # TDATA.ASM contains four CR/8Ah line endings in the original snapshot.
    # Normalize them before splitting CR/LF; otherwise 8Ah becomes the
    # first byte of the next source line and COPIED_PRE is not exported.
    data = data.replace(b"\r\x8a", b"\r\n")
    data = data.split(b"\x1a", 1)[0]
    data = data.rstrip(b"\0\r\n\x1b ")
    # Some originals end in NUL padding followed by CR/LF/ESC.
    data = data.rstrip(b"\0\r\n\x1b ")
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n") + b"\n"

def write_text(path, data):
    path.write_bytes(data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))

def edit(path, pattern, replacement, count=1):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    data, n = re.subn(pattern, replacement, data, flags=re.M | re.I)
    if n != count:
        raise RuntimeError(f"{path.name}: expected {count} replacements, got {n}")
    write_text(path, data)

def modules(name):
    data = clean((UP / "source" / name).read_bytes()).decode("ascii")
    return re.findall(r"[A-Za-z0-9]+", data.split(";")[0].upper())

def patch_blocking_input(work):
    """Keep status calls nonblocking; sleep only at DOS blocking wait sites."""
    # DS:SI is the FCB returned by GET_IO_FCB / STATCHK. Only character
    # devices have a device header pointer in fcb_FIRCLUS. The OEM gateway
    # checks its exact header identity (CON/AUX) and rechecks the FIFO.
    wrapper = b"""
        PUBLIC FM11_WAIT_INPUT
FM11_WAIT_INPUT PROC NEAR
        PUSHF
        TEST BYTE PTR [SI.fcb_DEVID],80H
        JZ FM11_WAIT_DONE
        PUSH DS
        PUSH SI
        LDS SI,DWORD PTR [SI.fcb_FIRCLUS]
        DB 9AH
        DW 0003H,0400H
        POP SI
        POP DS
FM11_WAIT_DONE:
        POPF
        RET
FM11_WAIT_INPUT ENDP
"""
    edit(work / "IO.ASM", rb"(?m)^conin1:[ \t]*call[ \t]+STATCHK[^\n]*\n[ \t]*jz[ \t]+conin1[^\n]*", b"conin1: call STATCHK\n        jnz FM11_CON_READY\n        call FM11_WAIT_INPUT\n        jmp conin1\nFM11_CON_READY:")
    edit(work / "IO.ASM", rb"^auxin1:[ \t]*call[ \t]+SPOOLINT[^\n]*", b"auxin1: call SPOOLINT\n        call FM11_WAIT_INPUT")
    # Append inside STDIO's CODE segment, after all original procedures.
    edit(work / "STDIO.ASM", rb"^INCLUDE IO2\.ASM$", b"INCLUDE IO2.ASM\n"+wrapper)
    edit(work / "MISC.ASM", rb"^RILP:[ \t]*\n[ \t]*invoke[ \t]+SPOOLINT[^\n]*", b"RILP:\n        invoke SPOOLINT\n        invoke FM11_WAIT_INPUT")
    edit(work / "CTRLC.ASM", rb"^PAUSOLP:[ \t]*\n[ \t]*CALL[ \t]+SPOOLINT[^\n]*", b"PAUSOLP:\n        CALL SPOOLINT\n        invoke FM11_WAIT_INPUT")


def check_elliott():
    for name, (size, sha) in ELLIOTT_ORIGINALS.items():
        data = (ELLIOTT / name).read_bytes()
        if len(data) != size or blob_sha(data) != sha:
            raise RuntimeError("Elliott original differs from pinned archive: " + name)


def prepare_reconstructed_io(work):
    check_elliott()
    for name in ("IO.ASM", "IO2.ASM"):
        write_text(work / name, clean((ELLIOTT / name).read_bytes()))
    # MASM 1.25 cannot expand explicitly short jumps. These two
    # reconstructed IO paths cross conditional code in the generic build.
    edit(work / "IO.ASM", rb"(\bjmp[ \t]+)short([ \t]+out_(?:rawout2|finish)\b)", rb"\1near ptr\2", count=2)
    # Elliott's IO.ASM owns the CODE segment and includes STRIN/IO2.
    # The FM-11 wait gateway lives in the generated STDIO wrapper;
    # make IO.ASM a fragment without changing its actual instructions.
    edit(work / "IO.ASM", rb"^CODE[ \t]+SEGMENT[ \t]+BYTE[ \t]+PUBLIC[ \t]+'CODE'[ \t]*\n", b"")
    edit(work / "IO.ASM", rb"^[ \t]*include[ \t]+STRIN\.ASM[ \t]*\n[ \t]*include[ \t]+IO2\.ASM[ \t]*\n[ \t\n]*CODE[ \t]+ENDS[ \t]*\n[ \t]*END[ \t]*\n\Z", b"")
    edit(work / "STDIO.ASM", rb"^INCLUDE IO\.ASM$", b"CODE SEGMENT BYTE PUBLIC 'CODE'\nINCLUDE IO.ASM\nINCLUDE STRIN.ASM\nINCLUDE IO2.ASM\nCODE ENDS\nEND")


def prepare(japanese=False):
    subprocess.run([sys.executable, str(ROOT / "tools/import_upstream.py"), "--check"], check=True)
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    for p in (UP / "source").glob("*.ASM"):
        if "_v211" not in p.name:
            write_text(WORK / p.name, clean(p.read_bytes()))
    for name in ("DOSMAC", "DOSSYM"):
        write_text(WORK / (name + ".ASM"), clean((UP / "source" / (name + "_v211.ASM")).read_bytes()))
    # The original listing directive has one extra closing angle bracket.
    edit(WORK / "MSCODE.ASM", rb"^(BREAK <AbsDRD, AbsDWRT -- INT int_disk_read, int_disk_write handlers>)>$", rb"\1")
    # Match the working neozeed/dos211 OEM source: WAIT is an opcode.
    edit(WORK / "DOSSYM.ASM", rb"^Wait([ \t]+EQU[ \t]+77\b)", rb"DWAIT\1")
    edit(WORK / "COMMAND.ASM", rb"^([ \t]*MOV[ \t]+AH,)WAIT\b", rb"\1DWAIT")
    # Retain both spellings because the OEM sources use ISIBM.
    edit(WORK / "DEVSYM.ASM", rb"^(ISIBM[ \t]+EQU[^\n]*)$", rb"\1\nISSPEC EQU ISIBM")
    for name in ("STDSW.ASM", "COMSW.ASM"):
        p = WORK / name
        edit(p, rb"^(MSVER[ \t]+EQU[ \t]+)false\b", rb"\1TRUE")
        if name == "STDSW.ASM":
            edit(p, rb"^(IBM[ \t]+EQU[ \t]+)true\b", rb"\1FALSE")
        else:
            edit(p, rb"^(IBMVER[ \t]+EQU[ \t]+)true\b", rb"\1FALSE")
    # MS style MSCODE already receives IBM from STDSW; its fallback is guarded.
    # Direct author's archive; no PCjs reconstruction or key tables.
    prepare_reconstructed_io(WORK)
    patch_blocking_input(WORK)
    if japanese:
        patch_japanese(WORK, edit)
    # Hardware IRQs can interrupt any DOS stack, including deep disk calls.
    edit(WORK / "MSDATA.ASM", rb"^([ \t]*DB[ \t]+)0A0H([ \t]+DUP[^\n]*)$", rb"\g<1>100H\2")
    edit(WORK / "MSDATA.ASM", rb"^([ \t]*I_am[ \t]+AuxStack,)0A0h\b", rb"\g<1>100h")
    edit(WORK / "MSDATA.ASM", rb"^([ \t]*I_AM[ \t]+DSKSTACK,)0A0h\b", rb"\g<1>100h")
    masm = dependency("MASM125.EXE", "https://raw.githubusercontent.com/neozeed/dos211/" + DOS211_PIN + "/tools/masm.exe", "71e2ee88e414e15770797e76c67d1c56592a9134")
    shutil.copyfile(masm, WORK / "MASM.EXE")
    for name in ("LINK.EXE", "EXE2BIN.EXE"):
        shutil.copyfile(UP / "bin" / name, WORK / name)
    kernel, shell = modules("DOSLINK"), modules("COMLINK")
    commands = ["@echo off"]
    for name in kernel + shell:
        commands += [f"MASM {name}.ASM,{name}.OBJ,{name}.LST,NUL > {name}.LOG",
                     "if errorlevel 1 goto fail"]
    for name, objs, ext in (("MSDOS", kernel, "SYS"), ("COMMAND", shell, "COM")):
        # Response file avoids DOS's 127-character command-tail limit.
        groups = [objs[i:i+6] for i in range(0, len(objs), 6)]
        response = " +\n".join(" ".join(x + ".OBJ" for x in group) for group in groups)
        write_text(WORK / (name + ".LRF"), (response + "\n" + name + ".EXE\n" + name + ".MAP\n;\n").encode("ascii"))
        commands += [f"LINK @{name}.LRF > {name}L.LOG",
                     "if errorlevel 1 goto fail",
                     f"if not exist {name}.EXE goto fail",
                     f"if not exist {name}.MAP goto fail",
                     f"EXE2BIN {name}.EXE {name}.{ext} > {name}B.LOG",
                     f"if errorlevel 1 goto fail",
                     f"if not exist {name}.{ext} goto fail"]
    commands += ["echo OK>SUCCESS.TXT", "goto done", ":fail", "echo FAIL>FAILED.TXT", ":done", "exit"]
    write_text(WORK / "BUILD.BAT", ("\n".join(commands) + "\n").encode("ascii"))

def validate_link_map(path):
    """Reject unresolved externals and invalid fixups even if LINK writes an EXE."""
    if not path.is_file():
        raise RuntimeError(f"Missing linker map: {path}")
    report = path.read_bytes().decode("cp437", errors="replace").replace("\x1a", "")
    match = re.search(r"(?im)^\s*Unresolved Externals\s*:", report)
    if match:
        raise RuntimeError(f"Unresolved externals in {path}:\n{report[match.start():].strip()}")
    match = re.search(r"(?im)^.*(?:Fixup offset exceeds field width|Fixup overflow|Invalid fixup|Fixup error).*$", report)
    if match:
        raise RuntimeError(f"Invalid linker fixup in {path}: {match.group(0).strip()}")
    if not re.search(r"(?im)^\s*Start\s+Stop\s+Length\s+Name\s+Class\b", report):
        raise RuntimeError(f"Missing segment table in linker map: {path}")


def validate_exe(path, flat, origin):
    raw = path.read_bytes()
    if len(raw) < 28 or raw[:2] != b"MZ":
        raise RuntimeError("Invalid linked executable: " + str(path))
    last, pages, relocs, paras, _, _, ss, sp, _, ip, cs = struct.unpack_from("<11H", raw, 2)
    end = (pages - 1) * 512 + (last or 512)
    if relocs or cs or ss or sp or ip not in (0, origin):
        raise RuntimeError(f"Unexpected MZ layout: {path.name}, reloc={relocs}, CS:IP={cs:x}:{ip:x}, SS:SP={ss:x}:{sp:x}")
    if end > len(raw) or paras * 16 + origin >= end:
        raise RuntimeError("Invalid MZ image extent")
    if raw[paras*16+origin:end] != flat.read_bytes():
        raise RuntimeError("EXE2BIN output differs from linked image: " + flat.name)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--japanese", action="store_true")
    parser.add_argument("--dosbox", default=os.environ.get("DOSBOX", "dosbox"))
    args = parser.parse_args()
    global WORK, OUT
    if args.japanese:
        WORK = ROOT / "build" / "core-ja"
        OUT = ROOT / "build" / "system-ja"
    prepare(args.japanese)
    if args.prepare_only:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("MSDOS.SYS", "COMMAND.COM"):
        (OUT / name).unlink(missing_ok=True)
    command = [args.dosbox, "-c", f'mount c "{WORK}"', "-c", "c:", "-c", "BUILD.BAT", "-c", "exit"]
    if not os.environ.get("DISPLAY"):
        command = ["xvfb-run", "-a"] + command
    env = dict(os.environ, SDL_AUDIODRIVER="dummy")
    subprocess.run(command, check=True, timeout=900, env=env)
    for log in sorted(WORK.glob("*.LOG")):
        data = log.read_bytes().decode("cp437", errors="replace")
        print(f"--- {log.name} ---\n{data}")
    # Inspect maps even if LINK returned a failure, to report the symbols.
    for name in ("MSDOS", "COMMAND"):
        path = WORK / (name + ".MAP")
        if path.exists():
            validate_link_map(path)
    if not (WORK / "SUCCESS.TXT").exists() or (WORK / "FAILED.TXT").exists():
        raise SystemExit("DOS build failed; see build/core/*.LOG")
    for name in ("MSDOS", "COMMAND"):
        validate_link_map(WORK / (name + ".MAP"))
    # Validate both outputs before publishing either one.
    validated = []
    for name, ext, origin in (("MSDOS", "SYS", 0), ("COMMAND", "COM", 0x100)):
        flat = WORK / (name + "." + ext)
        validate_exe(WORK / (name + ".EXE"), flat, origin)
        if not 4096 <= flat.stat().st_size < 65536:
            raise RuntimeError("Unexpected output size: " + flat.name)
        if name == "MSDOS" and flat.stat().st_size > DOS_LIMIT:
            raise RuntimeError("DOS kernel exceeds reserved boot payload")
        validated.append(flat)
    for flat in validated:
        shutil.copyfile(flat, OUT / flat.name)
        print(f"{OUT / flat.name}: {flat.stat().st_size} bytes")
if __name__ == "__main__":
    main()
