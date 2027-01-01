#!/usr/bin/env python3
"""Read-only release checks of freshly built FM-11 boot images."""
import argparse
import hashlib
from pathlib import Path
import struct
from boot_layout import IO_SIZE, DOS_LIMIT, RESERVED

ROOT = Path(__file__).resolve().parents[1]
GEOMETRY = {
    "2d": (640, 2, 64, 1, 0xf9, 0),
    "2hd": (2464, 4, 64, 2, 0xf9, 0),
    "hdd": (20160, 12, 128, 8, 0xf8, 0),
}
FILES = ("IO.SYS", "MSDOS.SYS", "COMMAND.COM", "CHKDSK.COM",
         "SYS.COM", "FORMAT.COM", "EDLIN.COM", "DEBUG.COM",
         "MORE.COM", "FC.EXE", "FIND.EXE", "SORT.EXE", "EXE2BIN.EXE")


def japanese_file_names(*, skk=False, compat=False):
    names = FILES
    if not skk:
        names += ("JPTEST.TXT","JPTEST.BAT","JPAPI.COM","ANSITEST.TXT","JPTOOLS.BAT")
    if compat:
        names += ("JP7.COM",)
    return names


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode_d88(image, hd):
    tracks, sectors = (154, 8) if hd else (80, 16)
    require(len(image) >= 0x2b0, "short D88 header")
    require(image[0x1b] == (0x20 if hd else 0), "D88 density")
    require(struct.unpack_from("<I", image, 0x1c)[0] == len(image), "D88 length")
    raw = bytearray()
    pos = 0x2b0
    for track in range(tracks):
        require(struct.unpack_from("<I", image, 0x20+4*track)[0] == pos,
                f"D88 track {track} offset")
        size = 1024 if hd else 256
        for sector in range(1, sectors+1):
            require(pos+16+size <= len(image), "truncated D88 sector")
            header = struct.unpack_from("<BBBBHBBB5sH", image, pos)
            require(header == (track//2, track%2, sector, 3 if hd else 1,
                               sectors, 0, 0, 0,
                               bytes(5), size), f"D88 CHRN/header {track}/{sector}")
            raw.extend(image[pos+16:pos+16+size])
            pos += 16+size
    require(pos == len(image), "unexpected D88 trailing bytes")
    require(not any(image[0x20+4*tracks:0x2b0]), "unexpected extra D88 track")
    return bytes(raw)


def verify_volume(raw, media, ipl, files, *, geometry=None):
    total, fs, roots, spc, marker, prefix = GEOMETRY[media] if geometry is None else geometry
    require(len(raw) == prefix+total*512, "raw image length")
    require(len(ipl) == 512 and ipl[510:] == bytes((0x55, 0xaa)), "IPL signature")
    disk = raw[prefix:]
    boot_sectors = 2 if media == "2hd" else 1
    reserved = RESERVED + boot_sectors - 1
    require(not any(disk[512:boot_sectors*512]), "IPL sector padding")
    require(disk[:512] == ipl, "logical IPL mismatch")
    require(struct.unpack_from("<HBHBHHBH", disk, 11) ==
            (512, spc, reserved, 2, roots, total, marker, fs), "BPB mismatch")
    io, dos = files["IO.SYS"], files["MSDOS.SYS"]
    require(len(io)==IO_SIZE and 0<len(dos)<=DOS_LIMIT, "system binary size")
    require(disk[boot_sectors*512:reserved*512] == io+dos+bytes(DOS_LIMIT-len(dos)),
            "reserved system payload mismatch")
    fat = disk[reserved*512:(reserved+fs)*512]
    require(fat[:3] == bytes((marker, 255, 255)), "FAT reserved entries")
    root = (reserved+2*fs)*512
    require(fat == disk[(reserved+fs)*512:root], "FAT copies differ")
    data = root+roots*32
    clusters = (len(disk)-data)//(spc*512)

    def next_cluster(n):
        k = n+n//2
        value = int.from_bytes(fat[k:k+2], "little")
        return value>>4 if n&1 else value&0xfff

    entries = {}
    used = set()
    for i in range(root, data, 32):
        entry = disk[i:i+32]
        if not entry[0]:
            require(not any(disk[i:data]), "nonempty tail of fresh root")
            break
        name = (entry[:8].decode("ascii").rstrip()+"."+
                entry[8:11].decode("ascii").rstrip())
        require(name in files and name not in entries, "unexpected/duplicate file: "+name)
        entries[name] = entry
        expected = files[name]
        require(entry[11] == (7 if name in ("IO.SYS","MSDOS.SYS") else 0x20),
                "file attributes: "+name)
        cluster, size = struct.unpack_from("<HI", entry, 26)
        require(size == len(expected) and size > 0, "file size: "+name)
        recovered = bytearray()
        block = spc*512
        for _ in range((size+block-1)//block):
            require(2 <= cluster < clusters+2 and cluster not in used,
                    "invalid/shared FAT chain: "+name)
            used.add(cluster)
            offset = data+(cluster-2)*block
            recovered.extend(disk[offset:offset+block])
            cluster = next_cluster(cluster)
        require(0xff8 <= cluster <= 0xfff, "missing FAT end: "+name)
        require(recovered[:size] == expected, "file payload: "+name)
    require(tuple(entries)[:3] == FILES[:3], "system root entry order")
    require(set(entries) == set(files), "missing root files: " + ", ".join(sorted(set(files)-set(entries))))
    for n in range(2, clusters+2):
        require((next_cluster(n)!=0) == (n in used), f"orphan cluster {n}")
    return len(used), clusters


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", type=Path, default=ROOT/"build")
    p.add_argument("--japanese", action="store_true")
    p.add_argument("--skk", action="store_true", help="Verify full SKK Japanese images")
    p.add_argument("--compat",action="store_true",help="Verify optional JP-7 2HD image")
    p.add_argument("--apps",action="store_true")
    p.add_argument("--app-dir",type=Path)
    args = p.parse_args()
    if args.apps and not args.compat:
        p.error("--apps requires --compat")
    if args.app_dir and not args.apps:
        p.error("--app-dir requires --apps")
    if args.compat and (not args.japanese or args.skk):
        p.error("--compat requires --japanese without --skk")
    build = args.build
    system = build/("system-ja" if args.japanese else "system")
    images = build/"images"
    names = FILES
    if args.japanese:
        images = images/("ja-skk" if args.skk else "ja")
        names = japanese_file_names(skk=args.skk,compat=args.compat)
    if args.compat:
        images = build/"images/ja-compat"
    files = {name: (system/name).read_bytes() for name in names}
    if args.apps:
        from jp7_apps import app_files
        images=build/"images/ja-apps"
        for name,data in app_files(args.app_dir):
            require(name not in files,"Duplicate application file: "+name)
            files[name]=data
    try:
        for media in (("2hd",) if args.compat else GEOMETRY):
            from mk_jp_fixture import image_stem
            stem = images/image_stem(media, skk=args.japanese and args.skk)
            rawpath = stem.with_suffix(".img" if media=="hdd" else ".raw")
            raw = rawpath.read_bytes()
            iplname = "ipl_"+media+".bin"
            volume_files=dict(files)
            volume_files["FDISK.COM"]=(system/"FDISK.COM").read_bytes()
            if args.japanese:
                from mk_jp_fixture import dictionary_config, packaged_word_dictionary
                word = packaged_word_dictionary(media, args.skk)
                if word:
                    volume_files["SKK.DIC"]=(system/(("SKK-real-" if args.skk else "SKK-")+media+".DIC")).read_bytes()
                    if args.skk:
                        require(volume_files["SKK.DIC"] == (build/"skk/SKKL.DIC").read_bytes(),
                                "HDD must contain the complete SKK-L dictionary")
                extra=system/(("KANJI-real-" if args.skk else "KANJI-")+media+".DIC")
                if extra.exists():
                    volume_files["KANJI.DIC"]=extra.read_bytes()
                    if args.skk:
                        require(volume_files["KANJI.DIC"] == (build/"skk/KANJI.DIC").read_bytes(),
                                "single-kanji dictionary must not be reduced")
                elif args.skk or media=="hdd":
                    raise ValueError("Required single-kanji dictionary missing")
                volume_files["CONFIG.SYS"]=dictionary_config(media, extra.exists(), word=word)
            try:
                used, total = verify_volume(raw, media, (build/iplname).read_bytes(), volume_files)
            except (ValueError, OSError, struct.error) as exc:
                raise ValueError(f"{rawpath}: {exc}") from exc
            if args.skk and media != "hdd":
                require((total-used)*GEOMETRY[media][3]*512 >= 16384,
                        "FD free-space floor")
            if media != "hdd":
                d88path = stem.with_suffix(".d88")
                image = d88path.read_bytes()
                require(decode_d88(image, media=="2hd")==raw, "D88/raw mismatch")
                print(f"PASS {d88path.name} SHA256 {hashlib.sha256(image).hexdigest()}")
            print(f"PASS {rawpath.name}: {len(volume_files)} files, {used}/{total} clusters, SHA256 {hashlib.sha256(raw).hexdigest()}")
    except (ValueError, OSError, struct.error) as exc:
        p.exit(1, f"Image verification failed: {exc}\n")


if __name__ == "__main__":
    main()
