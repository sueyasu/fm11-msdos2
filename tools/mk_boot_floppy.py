#!/usr/bin/env python3
"""Create native FM-11 FAT12 floppy images with reserved boot payload."""
import argparse
import struct
from pathlib import Path
from boot_layout import IO_SIZE, DOS_LIMIT, RESERVED
from mk_hdd_test import capacity, MODELS
WHOLE_MODELS = tuple(m for m in MODELS if capacity(m) < 65536)

def whole_hdd_total(model):
    if model not in WHOLE_MODELS:
        raise ValueError('Whole-disk HDD must be smaller than 16 MiB')
    return capacity(model)//2

def whole_hdd_ipl(ipl, model):
    total = whole_hdd_total(model)
    if len(ipl) != 512:
        raise ValueError('Invalid HDD IPL size')
    b = bytearray(ipl)
    struct.pack_into('<H', b, 19, total)
    return bytes(b)
SECTOR=512
TOTAL=640
FATS=2
FAT_SECTORS=2
ROOT_ENTRIES=64
ROOT_START=RESERVED+FATS*FAT_SECTORS
DATA_START=ROOT_START+4
# Original Microsoft binaries from the pinned, MIT-licensed v2.0 snapshot.
STANDARD_COMMANDS = ('EDLIN.COM', 'DEBUG.COM', 'MORE.COM', 'FC.EXE',
                     'FIND.EXE', 'SORT.EXE', 'EXE2BIN.EXE')

def standard_commands(directory):
    return [(name, (directory / name).read_bytes()) for name in STANDARD_COMMANDS]

def dos_name(name):
    stem, dot, ext = name.partition('.')
    if not dot or not 1 <= len(stem) <= 8 or not 1 <= len(ext) <= 3 or not all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' for c in stem+ext):
        raise ValueError(f'Invalid DOS 8.3 name: {name}')
    return (stem.ljust(8)+ext.ljust(3)).encode('ascii')
def make_volume(ipl, io, dos, command, total, fat_sectors, root_entries, spc, media, chkdsk=None, syscom=None, formatcom=None, utilities=()):
    TOTAL, FAT_SECTORS = total, fat_sectors
    ROOT_START = RESERVED + FATS * FAT_SECTORS
    DATA_START = ROOT_START + root_entries * 32 // SECTOR
    clusters = (TOTAL - DATA_START) // spc
    if not 0 < clusters < 4085 or (clusters + 2)*3 > FAT_SECTORS*SECTOR*2:
        raise ValueError("Invalid FAT12 geometry")
    if len(ipl)!=512:
        raise ValueError(f"IPL size: {len(ipl)} bytes; expected 512")
    if len(io)!=IO_SIZE:
        raise ValueError(f"IO.SYS size: {len(io)} bytes; expected {IO_SIZE}")
    if not 0<len(dos)<=DOS_LIMIT:
        raise ValueError(f"MSDOS.SYS size: {len(dos)} bytes; expected 1..{DOS_LIMIT}")
    if ipl[510:512]!=b"\x55\xaa":
        raise ValueError("IPL boot signature missing")
    if struct.unpack_from("<HBHBHHBH",ipl,11)!=(512,spc,RESERVED,2,root_entries,TOTAL,media,FAT_SECTORS):
        raise ValueError("IPL BPB mismatch")
    raw=bytearray(TOTAL*SECTOR)
    raw[:512]=ipl
    raw[512:512+len(io)]=io
    raw[512+len(io):512+len(io)+len(dos)]=dos
    fat=bytearray(FAT_SECTORS*SECTOR)
    fat[:3]=bytes((media,0xff,0xff))
    def setfat(n,v):
        i=n+n//2
        w=int.from_bytes(fat[i:i+2],"little")
        w=(w&0x000f)|(v<<4) if n&1 else (w&0xf000)|v
        fat[i:i+2]=w.to_bytes(2,"little")
    cluster=2
    files=[(b"IO      SYS",io,7),(b"MSDOS   SYS",dos,7),(b"COMMAND COM",command,0x20)]
    if chkdsk is not None:
        files.append((b"CHKDSK  COM",chkdsk,0x20))
    if syscom is not None:
        files.append((b'SYS     COM',syscom,0x20))
    if formatcom is not None:
        files.append((b'FORMAT  COM',formatcom,0x20))
    files.extend((dos_name(name), data, 0x20) for name, data in utilities)
    if len(files)>root_entries:
        raise ValueError('Root directory full')
    if len({name for name,_,_ in files}) != len(files):
        raise ValueError('Duplicate root filename')
    for index,(name,data,attr) in enumerate(files):
        block=spc*SECTOR
        count=(len(data)+block-1)//block
        if not count or DATA_START+(cluster-2+count)*spc>TOTAL:
            raise ValueError("File exceeds data area")
        start=cluster
        for j in range(count):
            setfat(cluster,0xfff if j==count-1 else cluster+1)
            off=(DATA_START+(cluster-2)*spc)*SECTOR
            chunk=data[j*block:(j+1)*block]
            raw[off:off+len(chunk)]=chunk
            cluster+=1
        e=ROOT_START*SECTOR+index*32
        raw[e:e+11]=name
        raw[e+11]=attr
        struct.pack_into("<HHHI",raw,e+22,0,0x21,start,len(data))
    for j in range(FATS):
        off=(RESERVED+j*FAT_SECTORS)*SECTOR
        raw[off:off+len(fat)]=fat
    return bytes(raw)

def make(ipl, io, dos, command, hd=False, chkdsk=None, syscom=None, formatcom=None, utilities=()):
    total, fat_sectors = (1989,6) if hd else (640,2)
    raw=make_volume(ipl,io,dos,command,total,fat_sectors,64,1,0xf9,chkdsk,syscom,formatcom,utilities)
    # 2HD FM boot side lies outside the logical DOS volume.
    if hd:
        return ipl + bytes(26*128-len(ipl)) + raw
    return raw

def make_hdd(ipl, io, dos, command, chkdsk=None, syscom=None, formatcom=None, utilities=(), *, model=9):
    return make_volume(whole_hdd_ipl(ipl, model),io,dos,command,whole_hdd_total(model),12,128,8,0xf8,chkdsk,syscom,formatcom,utilities)

def d88(raw, hd=False):
    out=bytearray(0x2b0)
    out[:10]=b"FM11 DOS21"
    if hd:
        out[0x1b]=0x20
    tracks, sectors = (154,26) if hd else (80,16)
    off=0
    for track in range(tracks):
        struct.pack_into("<I",out,0x20+4*track,len(out))
        size=128 if hd and track==0 else 256
        for sec in range(sectors):
            out.extend(struct.pack("<BBBBHBBB5sH",track//2,track%2,sec+1,0 if size==128 else 1,sectors,0x40 if size==128 else 0,0,0,b"\0"*5,size))
            out.extend(raw[off:off+size])
            off+=size
    if off!=len(raw):
        raise ValueError("Raw image size does not match geometry")
    struct.pack_into("<I",out,0x1c,len(out))
    return bytes(out)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--ipl",type=Path,required=True)
    p.add_argument("--io",type=Path,required=True)
    p.add_argument("--dos",type=Path,required=True)
    p.add_argument("--command",type=Path,required=True)
    p.add_argument("--chkdsk",type=Path,help="Optional CHKDSK.COM to include in root directory")
    p.add_argument("--sys",type=Path,help="Optional SYS.COM")
    p.add_argument("--format",type=Path,help="Optional FORMAT.COM")
    p.add_argument("--fdisk",type=Path,help="Optional FDISK.COM")
    p.add_argument("--utilities-dir", type=Path, help="Directory containing the original Microsoft standard commands")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--media", choices=("2d","2hd","hdd"), default="2d")
    p.add_argument("--hdd-model", type=lambda x: int(x,16), choices=WHOLE_MODELS, help="Whole-disk MDC model code (hex; default 09)")
    a=p.parse_args()
    if a.hdd_model is not None and a.media != "hdd":
        p.error("--hdd-model requires --media hdd")
    hd=a.media=="2hd"
    parts=[x.read_bytes() for x in (a.ipl,a.io,a.dos,a.command)]
    chkdsk=a.chkdsk.read_bytes() if a.chkdsk is not None else None
    syscom=a.sys.read_bytes() if a.sys is not None else None
    formatcom=a.format.read_bytes() if a.format is not None else None
    utilities=standard_commands(a.utilities_dir) if a.utilities_dir is not None else []
    if a.fdisk is not None:
        utilities.append(("FDISK.COM",a.fdisk.read_bytes()))
    a.output.mkdir(parents=True,exist_ok=True)
    if a.media=="hdd":
        (a.output/"fm11_msdos2_hdd.img").write_bytes(make_hdd(*parts,chkdsk=chkdsk,syscom=syscom,formatcom=formatcom,utilities=utilities,model=a.hdd_model or 9))
        print(f"HDD model {a.hdd_model or 9:02X} FAT12 image created")
        return
    raw=make(*parts,hd=hd,chkdsk=chkdsk,syscom=syscom,formatcom=formatcom,utilities=utilities)
    (a.output/f"fm11_msdos2_{a.media}.raw").write_bytes(raw)
    (a.output/f"fm11_msdos2_{a.media}.d88").write_bytes(d88(raw,hd))
    print(f"{a.media.upper()} FAT12 images created")
if __name__=="__main__":
    main()
