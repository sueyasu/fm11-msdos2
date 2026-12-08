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
VENDORED_SOURCE = Path(__file__).resolve().parents[1]/"third_party/skk"
PAGE = 512
MAGIC = b"FM11SKK2"
MAX_KEY = 12
MAX_CANDIDATE = 24
MAX_CANDIDATES = 65535

def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def reading(text):
    if not 1 <= len(text) <= MAX_KEY or any(not "\u3041" <= c <= "\u3093" for c in text):
        return None
    return bytes(ord(c)-0x3040 for c in text)

def okuri_key(text):
    if len(text)<2 or not "a"<=text[-1]<="z":
        return None
    stem=reading(text[:-1])
    if stem is None or len(stem)>=MAX_KEY:
        return None
    return stem+bytes((0x80+ord(text[-1])-ord("a"),))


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

def parse(source, *, include_okuri=False):
    entries = {}
    active = None
    for line in source.decode("euc_jp",errors="replace").splitlines():
        if line.startswith(";; okuri-ari entries."):
            active = "ari" if include_okuri else None
            continue
        if line.startswith(";; okuri-nasi entries."):
            active = "nasi"
            continue
        if active is None or line.startswith(";") or " /" not in line:
            continue
        key, rest = line.split(" /",1)
        key = okuri_key(key) if active=="ari" else reading(key)
        if key is None:
            continue
        values = entries.setdefault(key,[])
        in_block = False
        for item in rest.split("/"):
            if item.startswith("["):
                in_block = True
            if in_block:
                if item.endswith("]"):
                    in_block = False
                continue
            c = candidate(item.split(";",1)[0])
            if c and c not in values:
                values.append(c)
    return {k:v for k,v in entries.items() if v}

def jis_levels():
    # Exact assigned kanji in JIS X 0208; exclude unassigned cells.
    # FM-11 JP_OUT currently accepts rows <= 0x73, so level 2 has
    # both a full-standard denominator and a driver-compatible denominator.
    result = {}
    for row in range(0x30,0x75):
        for cell in range(0x21,0x7f):
            try:
                char = (b"\x1b$B"+bytes((row,cell))+b"\x1b(B").decode("iso2022_jp")
            except UnicodeError:
                continue
            result[char.encode("shift_jis")] = (1 if row<0x50 else 2,row)
    return result

LEVELS = jis_levels()

def skk_single(raw):
    return {k:single for k,values in parse(raw).items()
            if (single:=[v for v in values if v in LEVELS])}

def encode(entries):
    # Leaf record: key length, count:u16, start/end page+offset, key.
    # Candidate records: length, SJIS bytes, length (reverse traversal).
    pages=[]
    page=bytearray(b"\0\0")
    stream=bytearray()
    for key,values in sorted(entries.items()):
        if not 1<=len(key)<=MAX_KEY or not 1<=len(values)<=MAX_CANDIDATES:
            raise ValueError("dictionary record limits")
        start=divmod(len(stream),PAGE)
        for v in values:
            if not 2<=len(v)<=MAX_CANDIDATE or len(v)%2:
                raise ValueError("invalid candidate length")
            stream.extend(bytes((len(v),))+v+bytes((len(v),)))
        end=divmod(len(stream),PAGE)
        record=struct.pack("<B5H",len(key),len(values),*start,*end)+key
        if len(page)+len(record)>PAGE:
            struct.pack_into("<H",page,0,len(page))
            pages.append(bytes(page).ljust(PAGE,b"\0"))
            page=bytearray(b"\0\0")
        page.extend(record)
    if len(page)>2:
        struct.pack_into("<H",page,0,len(page))
        pages.append(bytes(page).ljust(PAGE,b"\0"))
    total=1+len(pages)+(len(stream)+PAGE-1)//PAGE
    if not pages or total>0x7fff:
        raise ValueError("invalid dictionary page count")
    payload=b"".join(pages)+bytes(stream).ljust((total-1-len(pages))*PAGE,b"\0")
    return (MAGIC+struct.pack("<HH",len(pages),total)+hashlib.sha256(payload).digest()).ljust(PAGE,b"\0")+payload

def decode_page(page):
    used=struct.unpack_from("<H",page)[0]
    if len(page)!=PAGE or not 2<used<=PAGE:
        raise ValueError("invalid leaf")
    p=2
    while p<used:
        if p+11>used:
            raise ValueError("truncated record")
        k,n,sp,so,ep,eo=struct.unpack_from("<B5H",page,p)
        p+=11
        if not 1<=k<=MAX_KEY or not n or p+k>used or so>=PAGE or eo>=PAGE:
            raise ValueError("invalid record")
        key=page[p:p+k]
        p+=k
        start,end=sp*PAGE+so,ep*PAGE+eo
        if start>=end:
            raise ValueError("invalid candidate extent")
        yield key,n,start,end

def decode_values(stream,n,start,end):
    if not 0<=start<end<=len(stream):
        raise ValueError("invalid stream extent")
    values=[]
    p=start
    for _ in range(n):
        if p>=end:
            raise ValueError("truncated candidate")
        size=stream[p]
        if not 2<=size<=MAX_CANDIDATE or size%2 or p+size+2>end:
            raise ValueError("invalid candidate")
        if stream[p+size+1]!=size:
            raise ValueError("candidate footer mismatch")
        values.append(stream[p+1:p+1+size])
        p+=size+2
    if p!=end:
        raise ValueError("candidate count mismatch")
    return values

def split_dictionary(data):
    if len(data)<PAGE or data[:8]!=MAGIC:
        raise ValueError("invalid dictionary signature")
    count,total=struct.unpack_from("<HH",data,8)
    if not 1<=count<total-1 or total>0x7fff or len(data)!=total*PAGE:
        raise ValueError("invalid dictionary extent")
    if hashlib.sha256(data[PAGE:]).digest()!=data[12:44]:
        raise ValueError("dictionary digest mismatch")
    return count,data[(count+1)*PAGE:]

def decode_entries(data):
    count,stream=split_dictionary(data)
    result={}
    for i in range(1,count+1):
        for k,n,start,end in decode_page(data[i*PAGE:(i+1)*PAGE]):
            if k in result:
                raise ValueError("duplicate dictionary entry")
            result[k]=decode_values(stream,n,start,end)
    return result

def lookup(data,key):
    count,stream=split_dictionary(data)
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
        for k,n,start,end in decode_page(data[best*PAGE:(best+1)*PAGE]):
            if k==key:
                return decode_values(stream,n,start,end)
    return []

def diagnostic_candidates():
    # Synthetic test reading: 300 distinct JIS level-1 kanji in row order.
    return [(b"\x1b$B"+bytes((0x30+i//94,0x21+i%94))+b"\x1b(B").decode("iso2022_jp").encode("shift_jis")
            for i in range(300)]

def load_source(source_dir, size, *, download=False):
    source_dir=Path(source_dir)
    source=source_dir/("SKK-JISYO."+size)
    vendored=VENDORED_SOURCE/source.name
    if source_dir==Path("build/skk/source") and vendored.exists():
        source=vendored
    blob=BLOBS[size]
    if not source.exists() and download:
        source_dir.mkdir(parents=True,exist_ok=True)
        with urlopen("https://raw.githubusercontent.com/skk-dev/dict/"+REVISION+"/"+source.name,timeout=60) as response:
            raw=response.read()
        if git_blob(raw)!=blob:
            raise ValueError("SKK source hash mismatch: "+source.name)
        source.write_bytes(raw)
    raw=source.read_bytes()
    if git_blob(raw)!=blob:
        raise ValueError("SKK source hash mismatch: "+source.name)
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("build/skk"))
    p.add_argument("--source-dir",type=Path,default=Path("build/skk/source"))
    p.add_argument("--download",action="store_true")
    p.add_argument("--all-sizes",action="store_true",
                   help="Also generate S/M word dictionaries for manual use")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    args.source_dir.mkdir(parents=True,exist_ok=True)
    for size,blob in BLOBS.items():
        if size != "L" and not args.all_sizes:
            continue
        raw=load_source(args.source_dir,size,download=args.download)
        entries=parse(raw, include_okuri=True)
        data=encode(entries)
        # Verify every record using independent decoding, not binary search
        # for every entry (which would be unnecessarily expensive).
        rebuilt=decode_entries(data)
        if rebuilt!=entries:
            raise ValueError("dictionary round trip failed")
        (args.output/("SKK"+size+".DIC")).write_bytes(data)
        print(f"SKK {size}: {len(entries)} readings, {len(data)} bytes, {struct.unpack_from('<H',data,8)[0]} leaves")

        if size == "L":
            single = skk_single(raw)
            single_data = encode(single)
            if decode_entries(single_data) != single:
                raise ValueError("single-kanji dictionary round trip failed")
            (args.output/"KANJI.DIC").write_bytes(single_data)
            print(f"SKK single kanji: {len(single)} readings, {len(single_data)} bytes")

if __name__=="__main__":
    main()
