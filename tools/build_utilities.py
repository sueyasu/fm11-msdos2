#!/usr/bin/env python3
"""Build Japanese variants of original DOS utilities in isolated DOSBox."""
import argparse
import os
import shutil
import struct
import subprocess
from build_core import ROOT, UP, clean, write_text, validate_link_map, validate_exe
from patch_utilities import PATCHES

UTILS = {
    "EDLIN": (("EDLIN","EDLPROC","EDLMES"), "COM"),
    "MORE": (("MORE","MOREMES"), "COM"),
    "FIND": (("FIND","FINDMES"), "EXE"),
    "SORT": (("SORT","SORTMES"), "EXE"),
    "FC": (("FC","FCMES"), "EXE"),
    "DEBUG": (("DEBUG","DEBCOM1","DEBCOM2","DEBASM","DEBUASM","DEBCONST","DEBMES","DEBDATA"), "COM"),
}

def limit_sort_allocation(data):
    """Leave free DOS memory for SORT's separate INT 21h/48h buffer."""
    image=bytearray(data)
    if len(image)<28 or image[:2]!=b"MZ":
        raise ValueError("Invalid SORT executable")
    minimum,maximum=struct.unpack_from("<HH",image,10)
    if maximum<minimum:
        raise ValueError("Invalid SORT allocation bounds")
    # A zero maximum has special load-high semantics in DOS 2.11.
    struct.pack_into("<H",image,12,max(minimum,1))
    return bytes(image)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dosbox", default=os.environ.get("DOSBOX","dosbox"))
    parser.add_argument("name", choices=UTILS)
    a=parser.parse_args()
    modules,ext=UTILS[a.name]
    dest=ROOT/"build"/"utils-ja"/a.name.lower()
    out=ROOT/"build"/"system-ja"/(a.name+"."+ext)
    out.unlink(missing_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in ("MASM.EXE","LINK.EXE","DOSSYM.ASM","DOSMAC.ASM"):
        shutil.copyfile(ROOT/"build"/"core-ja"/name,dest/name)
    shutil.copyfile(UP/"bin"/"EXE2BIN.EXE",dest/"EXE2BIN.EXE")
    for name in modules:
        write_text(dest/(name+".ASM"),clean((UP/"source"/(name+".ASM")).read_bytes()))
    if a.name=="DEBUG":
        write_text(dest/"DEBEQU.ASM",clean((UP/"source"/"DEBEQU.ASM").read_bytes()))
    PATCHES[a.name](dest)
    commands=["@echo off"]
    for name in modules:
        commands.extend([f"MASM {name}.ASM,{name}.OBJ,{name}.LST,NUL > {name}.LOG",
                         "if errorlevel 1 goto fail"])
    name=a.name
    response=" +\n".join(" ".join(x+".OBJ" for x in modules[i:i+5]) for i in range(0,len(modules),5))
    write_text(dest/"UTIL.LRF",(response+"\n"+name+".EXE\n"+name+".MAP\n;\n").encode("ascii"))
    commands.extend(["LINK @UTIL.LRF > LINK.LOG",
                     "if errorlevel 1 goto fail",
                     f"if not exist {name}.EXE goto fail",
                     f"if not exist {name}.MAP goto fail"])
    if ext=="COM":
        commands.extend([f"EXE2BIN {name}.EXE {name}.COM > EXE2BIN.LOG",
                         "if errorlevel 1 goto fail",
                         f"if not exist {name}.COM goto fail"])
    commands.extend(["echo OK>SUCCESS.TXT","goto done",":fail",
                     "echo FAIL>FAILED.TXT",":done","exit"])
    write_text(dest/"BUILD.BAT",("\n".join(commands)+"\n").encode("ascii"))
    cmd=[a.dosbox,"-c",f'mount c "{dest}"',"-c","c:","-c","BUILD.BAT","-c","exit"]
    if not os.environ.get("DISPLAY"):
        cmd=["xvfb-run","-a"]+cmd
    subprocess.run(cmd,check=True,timeout=300,env=dict(os.environ,SDL_AUDIODRIVER="dummy"))
    for log in sorted(dest.glob("*.LOG")):
        print(f"--- {log.name} ---\n{log.read_bytes().decode('cp437',errors='replace')}")
    if (dest/(name+".MAP")).exists():
        validate_link_map(dest/(name+".MAP"))
    if not (dest/"SUCCESS.TXT").exists() or (dest/"FAILED.TXT").exists():
        raise SystemExit(f"{name} build failed; see {dest}/*.LOG")
    validate_link_map(dest/(name+".MAP"))
    binary=dest/(name+"."+ext)
    if ext=="COM":
        validate_exe(dest/(name+".EXE"),binary,0x100)
        if not 0<binary.stat().st_size<=0xff00:
            raise RuntimeError("Invalid COM size")
    else:
        data=binary.read_bytes()
        if len(data)<28 or data[:2]!=b"MZ":
            raise RuntimeError("Invalid utility EXE")
        last,pages=struct.unpack_from("<HH",data,2)
        if not pages or (pages-1)*512+(last or 512)>len(data):
            raise RuntimeError("Truncated utility EXE")
    out.parent.mkdir(parents=True,exist_ok=True)
    if a.name=="SORT":
        out.write_bytes(limit_sort_allocation(binary.read_bytes()))
    else:
        shutil.copyfile(binary,out)
    print(f"{out}: {out.stat().st_size} bytes")

if __name__=="__main__":
    main()
