#!/usr/bin/env python3
"""Build dictionary-only FAT12 FD images for the existing FM-11 DOS BPB."""
import argparse
import hashlib
import struct
from pathlib import Path

from boot_layout import RESERVED
from mk_boot_floppy import d88
from mk_skk_dictionary import (PAGE, encode, decode_entries, parse,
                               load_source, REVISION, BLOBS)
from verify_images import GEOMETRY, decode_d88

MEDIA = ("2d", "2hd")
FILENAME = b"SKK     DIC"

def layout(media):
    total, fats, roots, spc, marker, prefix = GEOMETRY[media]
    if media not in MEDIA:
        raise ValueError("Not a supported dictionary floppy")
    root = RESERVED + (media=="2hd") + 2*fats
    data = root + roots//16
    return total, fats, roots, marker, prefix, root, data

def capacity(media):
    total, _, _, _, _, _, data = layout(media)
    spc = GEOMETRY[media][3]
    return ((total-data)//spc)*spc*PAGE

def ranked_entries(small, medium, large):
    # S/M choose reading priority, L supplies full candidate lists and order.
    # Retain readings/candidates unique to smaller source files as well.
    merged = {}
    for source in (large, medium, small):
        for key, values in source.items():
            if key not in merged:
                merged[key] = list(values)
            else:
                existing = merged[key]
                seen = set(existing)
                existing.extend(v for v in values if v not in seen)
    return sorted(merged.items(), key=lambda kv: (
        0 if kv[0] in small else 1 if kv[0] in medium else 2,
        len(kv[0]), kv[0]))

def fit_dictionary(ranked, limit):
    if limit < 3*PAGE or limit%PAGE:
        raise ValueError("Invalid floppy dictionary capacity")
    # Lower bound excludes all page padding; no prefix beyond this can fit.
    # A small dictionary can fit in full, otherwise binary search the prefix.
    cost = PAGE
    hi = 0
    for key, values in ranked:
        cost += 11+len(key)+sum(len(v)+2 for v in values)
        if cost > limit:
            break
        hi += 1
    lo = 1
    best = None
    count = 0
    while lo <= hi:
        mid = (lo+hi)//2
        data = encode(dict(ranked[:mid]))
        if len(data) <= limit:
            best, count = data, mid
            lo = mid+1
        else:
            hi = mid-1
    if best is None:
        raise ValueError("No dictionary entry fits")
    if decode_entries(best) != dict(ranked[:count]):
        raise ValueError("Floppy dictionary round trip failed")
    return best, count

def boot_sector(media):
    total, fats, roots, marker, _, _, _ = layout(media)
    sector = bytearray(PAGE)
    # Same nonbootable stub as native FORMAT, without loading system code.
    sector[:11] = b"\xeb\x1e\x90FM11DICT"
    struct.pack_into("<HBHBHHBH", sector, 11,
                     PAGE, GEOMETRY[media][3], RESERVED+(media=="2hd"), 2, roots, total, marker, fats)
    # BPB trailing geometry mirrors existing IPL values: physical media
    # uses 512-byte logical sectors (8/16 per logical side).
    struct.pack_into("<HHI",sector,24,8 if media=="2d" else 16,2,0)
    sector[32:36] = b"\xfa\xf4\xeb\xfd"
    sector[510:512] = b"\x55\xaa"
    return bytes(sector)

def make_floppy(media, dictionary):
    total, fats, roots, marker, prefix, root, data = layout(media)
    if not dictionary or len(dictionary)%PAGE or len(dictionary)>capacity(media):
        raise ValueError("Dictionary does not fit floppy")
    # Full dictionary validation before placing it in the FAT chain.
    decode_entries(dictionary)
    disk = bytearray(total*PAGE)
    disk[:PAGE] = boot_sector(media)
    fat = bytearray(fats*PAGE)
    fat[:3] = bytes((marker,255,255))
    spc = GEOMETRY[media][3]
    block = PAGE*spc
    count = (len(dictionary)+block-1)//block
    for cluster in range(2,count+2):
        value = 0xfff if cluster == count+1 else cluster+1
        pos = cluster+cluster//2
        old = int.from_bytes(fat[pos:pos+2],"little")
        new = ((old&15)|(value<<4)) if cluster&1 else ((old&0xf000)|value)
        fat[pos:pos+2] = new.to_bytes(2,"little")
    for n in range(2):
        start = (RESERVED+(media=="2hd")+n*fats)*PAGE
        disk[start:start+len(fat)] = fat
    entry = root*PAGE
    disk[entry:entry+11] = FILENAME
    disk[entry+11] = 0x20
    struct.pack_into("<HHHI",disk,entry+22,0,0x21,2,len(dictionary))
    disk[data*PAGE:data*PAGE+len(dictionary)] = dictionary
    return bytes(prefix)+bytes(disk)

def verify_floppy(media, raw, dictionary):
    total, fats, roots, marker, prefix, root, data = layout(media)
    if len(raw)!=prefix+total*PAGE or any(raw[:prefix]):
        raise ValueError("Bad physical geometry/unused boot side")
    disk=raw[prefix:]
    reserved=RESERVED+(media=="2hd")
    spc=GEOMETRY[media][3]
    block=PAGE*spc
    clusters=(total-data)//spc
    if disk[:PAGE]!=boot_sector(media) or any(disk[PAGE:reserved*PAGE]):
        raise ValueError("Invalid nonbootable BPB or reserved area")
    fat=disk[reserved*PAGE:(reserved+fats)*PAGE]
    if fat[:3]!=bytes((marker,255,255)) or fat!=disk[(reserved+fats)*PAGE:root*PAGE]:
        raise ValueError("Invalid FAT copies")
    entry=disk[root*PAGE:root*PAGE+32]
    if (entry[:11]!=FILENAME or entry[11]!=0x20 or
        any(disk[root*PAGE+32:data*PAGE])):
        raise ValueError("Expected SKK.DIC as sole root file")
    cluster,size=struct.unpack_from("<HI",entry,26)
    if cluster!=2 or size!=len(dictionary) or size%PAGE or not size or size>capacity(media):
        raise ValueError("Invalid dictionary file extent")
    count=(size+block-1)//block
    recovered=bytearray()
    used=set()
    def next_cluster(n):
        pos=n+n//2
        value=int.from_bytes(fat[pos:pos+2],"little")
        return value>>4 if n&1 else value&0xfff
    for _ in range(count):
        if not 2<=cluster<clusters+2 or cluster in used:
            raise ValueError("Invalid FAT chain")
        used.add(cluster)
        offset=data*PAGE+(cluster-2)*block
        recovered.extend(disk[offset:offset+block])
        cluster=next_cluster(cluster)
    if not 0xff8<=cluster<=0xfff or recovered[:size]!=dictionary or any(recovered[size:]):
        raise ValueError("Dictionary chain/content mismatch")
    for n in range(2,clusters+2):
        if (next_cluster(n)!=0)!=(n in used):
            raise ValueError("Orphan allocation")
    decode_entries(dictionary)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--media",choices=(*MEDIA,"all"),default="all")
    p.add_argument("--source-dir",type=Path,default=Path("build/skk/source"))
    p.add_argument("--dictionary-dir",type=Path,default=Path("build/skk"))
    p.add_argument("--output",type=Path,default=Path("build/images/skk"))
    p.add_argument("--download",action="store_true")
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    media=MEDIA if a.media=="all" else (a.media,)
    if not a.verify:
        sources=[parse(load_source(a.source_dir,s,download=a.download),
                       include_okuri=True) for s in ("S","M","L")]
        ranked=ranked_entries(*sources)
        a.dictionary_dir.mkdir(parents=True,exist_ok=True)
        a.output.mkdir(parents=True,exist_ok=True)
    for kind in media:
        dictpath=a.dictionary_dir/("SKK-"+kind+".DIC")
        stem=a.output/("fm11_skk_"+kind)
        if a.verify:
            dictionary=dictpath.read_bytes()
            raw=stem.with_suffix(".raw").read_bytes()
            image=stem.with_suffix(".d88").read_bytes()
        else:
            dictionary,count=fit_dictionary(ranked,capacity(kind))
            raw=make_floppy(kind,dictionary)
            image=d88(raw,kind=="2hd")
        verify_floppy(kind,raw,dictionary)
        if decode_d88(image,kind=="2hd")!=raw:
            raise ValueError("D88/RAW mismatch")
        if not a.verify:
            dictpath.write_bytes(dictionary)
            stem.with_suffix(".raw").write_bytes(raw)
            stem.with_suffix(".d88").write_bytes(image)
        entries=decode_entries(dictionary)
        okuri=sum(k[-1]>=0x80 for k in entries)
        print(f"PASS {kind}: {len(dictionary)}/{capacity(kind)} bytes, "
              f"{len(entries)} readings ({okuri} okuri-ari), "
              f"{sum(map(len,entries.values()))} candidates")
        print(f"  {dictpath}: SHA256 {hashlib.sha256(dictionary).hexdigest()}")
        print(f"  {stem.with_suffix('.d88')}: SHA256 {hashlib.sha256(image).hexdigest()}")

if __name__=="__main__":
    main()
