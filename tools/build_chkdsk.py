#!/usr/bin/env python3
"""Build the original MS-DOS 2.11 CHKDSK utility in a separate DOSBox workdir."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from build_core import ROOT, UP, WORK, OUT, clean, write_text, validate_link_map, validate_exe

MODULES = ("CHKDSK", "CHKPROC", "CHKMES")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dosbox", default=os.environ.get("DOSBOX", "dosbox"))
    parser.add_argument("--japanese", action="store_true")
    args = parser.parse_args()
    dest = ROOT / "build" / ("chkdsk-ja" if args.japanese else "chkdsk")
    work = ROOT / "build" / "core-ja" if args.japanese else WORK
    out = ROOT / "build" / "system-ja" if args.japanese else OUT
    output = out / "CHKDSK.COM"
    output.unlink(missing_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in ("MASM.EXE", "LINK.EXE", "DOSSYM.ASM", "DOSMAC.ASM"):
        shutil.copyfile(work / name, dest / name)
    shutil.copyfile(UP / "bin" / "EXE2BIN.EXE", dest / "EXE2BIN.EXE")
    for name in MODULES:
        write_text(dest / (name + ".ASM"), clean((UP / "source" / (name + ".ASM")).read_bytes()))
    if args.japanese:
        from patch_utilities import patch_chkdsk
        patch_chkdsk(dest)
    commands = ["@echo off"]
    for name in MODULES:
        commands.extend([f"MASM {name}.ASM,{name}.OBJ,{name}.LST,NUL > {name}.LOG",
                         "if errorlevel 1 goto fail"])
    commands.extend(["LINK CHKDSK+CHKPROC+CHKMES,CHKDSK.EXE,CHKDSK.MAP; > LINK.LOG",
                     "if errorlevel 1 goto fail",
                     "if not exist CHKDSK.EXE goto fail",
                     "if not exist CHKDSK.MAP goto fail",
                     "EXE2BIN CHKDSK.EXE CHKDSK.COM > EXE2BIN.LOG",
                     "if errorlevel 1 goto fail",
                     "if not exist CHKDSK.COM goto fail",
                     "echo OK>SUCCESS.TXT", "goto done", ":fail",
                     "echo FAIL>FAILED.TXT", ":done", "exit"])
    write_text(dest / "BUILD.BAT", ("\n".join(commands) + "\n").encode("ascii"))
    cmd = [args.dosbox, "-c", f'mount c "{dest}"', "-c", "c:", "-c", "BUILD.BAT", "-c", "exit"]
    if not os.environ.get("DISPLAY"):
        cmd = ["xvfb-run", "-a"] + cmd
    subprocess.run(cmd, check=True, timeout=300, env=dict(os.environ, SDL_AUDIODRIVER="dummy"))
    for path in sorted(dest.glob("*.LOG")):
        print(f"--- {path.name} ---\n{path.read_bytes().decode('cp437', errors='replace')}")
    mapfile = dest / "CHKDSK.MAP"
    if mapfile.exists():
        validate_link_map(mapfile)
    if not (dest / "SUCCESS.TXT").exists() or (dest / "FAILED.TXT").exists():
        raise SystemExit("CHKDSK build failed; see build/chkdsk/*.LOG")
    validate_link_map(mapfile)
    flat = dest / "CHKDSK.COM"
    validate_exe(dest / "CHKDSK.EXE", flat, 0x100)
    if not 0 < flat.stat().st_size <= 0xff00:
        raise RuntimeError("Invalid CHKDSK.COM size")
    for msg in (b" bytes total memory", b" bytes free"):
        if msg not in flat.read_bytes():
            raise RuntimeError("Missing CHKDSK memory report message")
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(flat, output)
    print(f"{output}: {output.stat().st_size} bytes")

if __name__ == "__main__":
    main()
