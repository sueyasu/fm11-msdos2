#!/usr/bin/env python3
"""Compare single-kanji dictionaries using the actual FM11SKK2 encoder."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.request import urlopen
from mk_skk_dictionary import (
    REVISION, BLOBS, git_blob, reading, candidate, parse, encode, decode_entries,
)

MOZC_REV = "26a0f5ee9fafebf8524598194390d5510a51000c"
MOZC_FILE = "src/data/single_kanji/single_kanji.tsv"
MOZC_BLOB = "8b7ade983504022f457c3fe326e582b3ad50cda0"
MOZC_LICENSE = "15ef0f074d90c3856c3202a9ab1a8a349ae57570"
KANJIDIC_URL = "https://www.edrdg.org/pub/Nihongo/kanjidic2.xml.gz"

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

def add(entries, key, value):
    k=reading(key)
    v=candidate(value)
    if k is not None and v in LEVELS:
        values=entries.setdefault(k,[])
        if v not in values:
            values.append(v)

def mozc_entries(raw):
    entries={}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key,values=line.split("\t")
        for value in values:
            add(entries,key,value)
    return entries

def skk_single(raw):
    return {k:single for k,values in parse(raw).items()
            if (single:=[v for v in values if v in LEVELS])}

def hiragana(text):
    return "".join(chr(ord(c)-0x60) if "\u30a1"<=c<="\u30f3" else c for c in text)

def kanjidic_entries(raw):
    if raw.startswith(b"\x1f\x8b"):
        raw=gzip.decompress(raw)
    root=ET.fromstring(raw)
    rows=[]
    for item in root.findall("character"):
        value=item.findtext("literal","")
        freq=item.findtext("misc/freq")
        grade=item.findtext("misc/grade")
        # Frequency first, then school grade, then codepoint. A
        # reproducible heuristic, not a validated IME ranking.
        rank=(int(freq or 99999),int(grade or 99),value)
        for r in item.findall("reading_meaning/rmgroup/reading"):
            kind=r.get("r_type")
            if kind not in ("ja_on","ja_kun") or not r.text:
                continue
            # Kun readings use '.' to mark okurigana and '-' for affixes.
            key=hiragana(r.text.replace("-","").split(".")[0])
            rows.append((rank,key,value))
    entries={}
    for _,key,value in sorted(rows):
        add(entries,key,value)
    return entries,root.findtext("header/date_of_creation","unknown")

def statistics(entries, data):
    unique={v for values in entries.values() for v in values}
    result=dict(bytes=len(data),readings=len(entries),
                pairs=sum(map(len,entries.values())),
                max_candidates=max(map(len,entries.values()),default=0))
    for level in (1,2):
        full={v for v,(l,row) in LEVELS.items() if l==level}
        supported={v for v in full if LEVELS[v][1]<=0x73}
        result[f"jis{level}"]=dict(covered=len(unique&full),total=len(full),
                                  supported_total=len(supported))
    result["sample"]={key:[v.decode("shift_jis") for v in entries.get(reading(key),[])][:15]
                      for key in ("あ","こう","しょう","し","かん","き")}
    return result

def acquire(path,url,blob=None,download=False):
    if not path.exists():
        if not download:
            raise FileNotFoundError(path)
        with urlopen(url,timeout=120) as response:
            raw=response.read()
        if blob and git_blob(raw)!=blob:
            raise ValueError("source hash mismatch: "+str(path))
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
    raw=path.read_bytes()
    if blob and git_blob(raw)!=blob:
        raise ValueError("source hash mismatch: "+str(path))
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download",action="store_true")
    p.add_argument("--output",type=Path,default=Path("build/kanji"))
    p.add_argument("--skk-source",type=Path,default=Path("build/skk/source"))
    p.add_argument("--kanjidic",type=Path,help="Local XML or gzip snapshot")
    p.add_argument("--skip-kanjidic",action="store_true")
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    src=a.output/"source"
    base="https://raw.githubusercontent.com/google/mozc/"+MOZC_REV+"/"
    mozc=acquire(src/"single_kanji.tsv",base+MOZC_FILE,MOZC_BLOB,a.download)
    acquire(src/"LICENSE.mozc",base+"LICENSE",MOZC_LICENSE,a.download)
    sources=[("MOZC",mozc_entries(mozc),mozc,"BSD-3-Clause",MOZC_REV)]
    for size in ("S","L"):
        name="SKK-JISYO."+size
        raw=acquire(a.skk_source/name,
                    "https://raw.githubusercontent.com/skk-dev/dict/"+REVISION+"/"+name,
                    BLOBS[size],a.download)
        sources.append(("SKK"+size,skk_single(raw),raw,"GPL-2.0-or-later",REVISION))
    if not a.skip_kanjidic:
        raw=acquire(a.kanjidic or src/"kanjidic2.xml.gz",KANJIDIC_URL,download=a.download)
        entries,date=kanjidic_entries(raw)
        sources.append(("KANJIDIC",entries,raw,"CC-BY-SA-4.0",date))
    report={}
    for name,entries,raw,license_id,revision in sources:
        data=encode(entries)
        if decode_entries(data)!=entries:
            raise ValueError("round trip failed: "+name)
        (a.output/(name+".DIC")).write_bytes(data)
        report[name]=dict(statistics(entries,data),license=license_id,
                          revision=revision,source_bytes=len(raw),
                          source_sha256=hashlib.sha256(raw).hexdigest())
        print(name,json.dumps(report[name],ensure_ascii=False))
    (a.output/"comparison.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
