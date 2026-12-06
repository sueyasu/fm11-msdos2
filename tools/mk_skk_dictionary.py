#!/usr/bin/env python3
"""Convert pinned SKK okuri-nasi dictionaries to FM-11 512-byte pages.

The binary dictionary is a derivative of its input, not MIT relicensed.
Keep the original input and its copyright/license notices for distribution.
"""
import argparse
import hashlib
import struct
from pathlib import Path
from urllib.request import urlopen

REVISION = "0a164e6b990c5eb5b59eb7d8789f08865dc2f644"
BLOBS = {
    "S": "69938a41470e4e9afa5dc37f1e2b19135bc223f3",
    "M": "cb99d3ddb9eaac006685dea6ffc18d6a99d64380",
    "L": "87f846bd57174ed0968475c7015c520abf32558f",
}
PAGE = 512
MAGIC = b"FM11SKK1"
MAX_KEY = 12
MAX_CANDIDATE = 24
MAX_CANDIDATES = 8

def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def reading(text):
    if not 1 <= len(text) <= MAX_KEY or any(not "\u3041" <= c <= "\u3093" for c in text):
        return None
    return bytes(ord(c)-0x3040 for c in text)

def candidate(text):
    # Only plain, displayable JIS X 0208 characters; skip SKK expressions,
    # escaped slash, okuri blocks, and unsupported JIS rows.
    if not text or any(c in text for c in '[]()\\') or not text.isprintable():
        return None
    try:
        sj = text.encode("shift_jis")
        jis = text.encode("iso2022_jp")
    except UnicodeError:
        return None
    # Restrict to fullwidth JIS glyphs; each occupies two screen cells.
    if len(sj) != 2*len(text) or not 2 <= len(sj) <= MAX_CANDIDATE:
        return None
    if not jis.startswith(b"\x1b$B") or not jis.endswith(b"\x1b(B"):
        return None
    body = jis[3:-3]
    if len(body)!=len(sj) or any(not 0x21<=x<=0x73 for x in body[::2]):
        return None
    return sj

def parse(source):
    entries = {}
    active = False
    for line in source.decode("euc_jp",errors="replace").splitlines():
        if line.startswith(";; okuri-nasi entries."):
            active = True
            continue
        if not active or line.startswith(";") or " /" not in line:
            continue
        key, rest = line.split(" /",1)
        key = reading(key)
        if key is None:
            continue
        values = entries.setdefault(key,[])
        for item in rest.split("/"):
            c = candidate(item.split(";",1)[0])
            if c and c not in values and len(values)<MAX_CANDIDATES:
                values.append(c)
    return {k:v for k,v in entries.items() if v}

def encode(entries):
    # Page 0: magic, number of leaf pages (u16), SHA256 of leaves.
    # Leaf: used byte count (u16 incl header); then sorted records.
    # Record: key length, candidate count, key, (length, SJIS bytes)*.
    pages=[]
    page=bytearray(b"\0\0")
    for key,values in sorted(entries.items()):
        if not 1<=len(key)<=MAX_KEY or not 1<=len(values)<=MAX_CANDIDATES:
            raise ValueError("dictionary record limits")
        record=bytes((len(key),len(values)))+key+b"".join(bytes((len(v),))+v for v in values)
        if len(record)>PAGE-2:
            raise ValueError("dictionary record exceeds page")
        if len(page)+len(record)>PAGE:
            struct.pack_into("<H",page,0,len(page))
            pages.append(bytes(page).ljust(PAGE,b"\0"))
            page=bytearray(b"\0\0")
        page.extend(record)
    if len(page)>2:
        struct.pack_into("<H",page,0,len(page))
        pages.append(bytes(page).ljust(PAGE,b"\0"))
    if not pages or len(pages)>0x7fff:
        raise ValueError("invalid dictionary page count")
    leaves=b"".join(pages)
    return (MAGIC+struct.pack("<H",len(pages))+hashlib.sha256(leaves).digest()).ljust(PAGE,b"\0")+leaves

def decode_page(page):
    used=struct.unpack_from("<H",page)[0]
    if not 2<used<=PAGE:
        raise ValueError("invalid leaf")
    p=2
    while p<used:
        if p+2>used:
            raise ValueError("truncated record")
        k,n=page[p:p+2]
        p+=2
        if not 1<=k<=MAX_KEY or not 1<=n<=MAX_CANDIDATES or p+k>used:
            raise ValueError("invalid record")
        key=page[p:p+k]
        p+=k
        values=[]
        for _ in range(n):
            if p>=used:
                raise ValueError("truncated candidate")
            size=page[p]
            p+=1
            if not 2<=size<=MAX_CANDIDATE or size%2 or p+size>used:
                raise ValueError("invalid candidate")
            values.append(page[p:p+size])
            p+=size
        yield key,values

def lookup(data,key):
    if data[:8]!=MAGIC:
        raise ValueError("invalid dictionary signature")
    count=struct.unpack_from("<H",data,8)[0]
    if len(data)!=(count+1)*PAGE:
        raise ValueError("invalid dictionary extent")
    lo,hi=1,count
    best=0
    while lo<=hi:
        mid=(lo+hi)//2
        records=list(decode_page(data[mid*PAGE:(mid+1)*PAGE]))
        if records[0][0]<=key:
            best=mid
            lo=mid+1
        else:
            hi=mid-1
    if best:
        return dict(decode_page(data[best*PAGE:(best+1)*PAGE])).get(key,[])
    return []

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("build/skk"))
    p.add_argument("--source-dir",type=Path,default=Path("build/skk/source"))
    p.add_argument("--download",action="store_true")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    args.source_dir.mkdir(parents=True,exist_ok=True)
    for size,blob in BLOBS.items():
        source=args.source_dir/("SKK-JISYO."+size)
        if not source.exists() and args.download:
            with urlopen("https://raw.githubusercontent.com/skk-dev/dict/"+REVISION+"/"+source.name,timeout=60) as response:
                raw=response.read()
            if git_blob(raw)!=blob:
                raise SystemExit("SKK source hash mismatch: "+source.name)
            source.write_bytes(raw)
        raw=source.read_bytes()
        if git_blob(raw)!=blob:
            raise SystemExit("SKK source hash mismatch: "+source.name)
        entries=parse(raw)
        data=encode(entries)
        # Verify every record using independent decoding, not binary search
        # for every entry (which would be unnecessarily expensive).
        rebuilt={}
        for pos in range(PAGE,len(data),PAGE):
            for k,v in decode_page(data[pos:pos+PAGE]):
                if k in rebuilt:
                    raise ValueError("duplicate dictionary entry")
                rebuilt[k]=v
        if rebuilt!=entries:
            raise ValueError("dictionary round trip failed")
        (args.output/("SKK"+size+".DIC")).write_bytes(data)
        print(f"SKK {size}: {len(entries)} readings, {len(data)} bytes, {len(data)//PAGE-1} leaves")

if __name__=="__main__":
    main()
