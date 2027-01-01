#!/usr/bin/env python3
"""Build JP-3 Japanese images with display and DBCS fixtures."""
import argparse
from pathlib import Path
from mk_boot_floppy import make, make_hdd, d88, standard_commands, WHOLE_MODELS, whole_hdd_total

ROOT = Path(__file__).resolve().parents[1]

def fixture():
    lines = ["ASCII / ｶﾀｶﾅ / 日本語 / 表 / 漢字",
             "1234567890"*7+"123456789"+"日本語",
             "1234567890"*7+"12345678"+"日本語"]
    lines += [f"{i:02d}: 日本語表示テスト ABC ｶﾅ" for i in range(1, 32)]
    return ("\r\n".join(lines)+"\r\n").encode("shift_jis")

def ansi_fixture():
    # TYPE ANSITEST.TXT and inspect the final screen.
    return ("\x1b[2J\x1b[1;1HANSI / 日本語\r\n"
            "\x1b[3;5HRED:\x1b[31m赤\x1b[0m"
            "\x1b[5;5HKEEP\x1b[s\x1b[7;5HDELETE\x1b[7;5H\x1b[K"
            "\x1b[u\x1b[2COK\x1b[10;1H"
            "\x1b[1mBRIGHT \x1b[22mNORMAL \x1b[7m反転\x1b[27m"
            "\x1b[12;5H\x1b7\x1b[31m\x1b[14;5HMOVED\x1b8RESTORED"
            "\x1b[16;1H\x1b[?25l\x1b[?25h\x1b[0mEND\r\n").encode("shift_jis")


def batch_fixture():
    # JPAPI tests direct DOS calls; these commands exercise COMMAND.COM.
    name = "表ソ.TST"
    target = "表能.TST"
    return ("ECHO JP-3 SHELL TEST\r\n"
            f"COPY JPTEST.TXT {name}\r\n"
            f"TYPE {name}\r\n"
            f"REN {name} {target}\r\n"
            f"DIR {target}\r\n"
            f"DEL {target}\r\n"
            "JPAPI\r\n").encode("shift_jis")

def utilities_fixture():
    return ("FIND \"日本語\" JPTEST.TXT\r\n"
            "FIND \"表\" JPTEST.TXT\r\n"
            "SORT < JPTEST.TXT\r\n"
            "CHKDSK\r\n").encode("shift_jis")


def development_files(system, *, release):
    if release:
        return []
    return [("JPTEST.TXT",fixture()),("JPTEST.BAT",batch_fixture()),
            ("ANSITEST.TXT",ansi_fixture()),("JPTOOLS.BAT",utilities_fixture()),
            ("JPAPI.COM",(system/"JPAPI.COM").read_bytes())]


def dictionary_config(media, include, *, word=True):
    # The same boot image can be mounted in any floppy unit.
    drive = "?"
    names = ([drive + ":SKK.DIC"] if word else [])
    if include:
        names.append(drive + ":KANJI.DIC")
    if not names:
        raise ValueError("No dictionary selected")
    return ("FEPDICT=" + ",".join(names) + "\r\n").encode("ascii")


def packaged_word_dictionary(media, real):
    # Test images retain both independent fixtures. Real FD images
    # prioritize the complete single-kanji dictionary over partial word data.
    return not real or media == "hdd"


def image_stem(media, *, skk=False):
    return ("fm11_msdos2_ja_" if skk else "fm11_msdos2_") + media


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--media", choices=("2d","2hd","hdd"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--skk",action="store_true",help="Use converted pinned SKK dictionary")
    p.add_argument("--compat",action="store_true",help="Add optional portable application probe")
    p.add_argument("--apps",action="store_true",help="Include JP-7B development tools")
    p.add_argument("--app-dir",type=Path,help="Optional user-supplied DOS applications")
    p.add_argument('--hdd-model', type=lambda x: int(x,16), choices=WHOLE_MODELS)
    a = p.parse_args()
    if a.hdd_model is not None and a.media != 'hdd':
        p.error('--hdd-model requires --media hdd')
    if a.apps and not a.compat:
        p.error("--apps requires --compat")
    if a.app_dir and not a.apps:
        p.error("--app-dir requires --apps")
    if a.compat and (a.media!="2hd" or a.skk):
        p.error("--compat requires synthetic 2HD media")
    system = ROOT/"build/system-ja"
    development = not a.skk
    if development:
        (system/"JPTEST.TXT").write_bytes(fixture())
        (system/"ANSITEST.TXT").write_bytes(ansi_fixture())
        (system/"JPTEST.BAT").write_bytes(batch_fixture())
        (system/"JPTOOLS.BAT").write_bytes(utilities_fixture())
    args = [(ROOT/"build"/("ipl_"+a.media+".bin")).read_bytes()]
    args += [(system/n).read_bytes() for n in ("IO.SYS","MSDOS.SYS","COMMAND.COM")]
    opts = dict(chkdsk=(system/"CHKDSK.COM").read_bytes(),
                syscom=(system/"SYS.COM").read_bytes(),
                formatcom=(system/"FORMAT.COM").read_bytes(),
                utilities=standard_commands(system))
    opts["utilities"].append(("FDISK.COM",(system/"FDISK.COM").read_bytes()))
    opts["utilities"].extend(development_files(system,release=a.skk))
    if a.compat:
        opts["utilities"].append(("JP7.COM",(system/"JP7.COM").read_bytes()))
    if a.apps:
        from jp7_apps import app_files
        opts["utilities"].extend(app_files(a.app_dir))
    word = packaged_word_dictionary(a.media, a.skk)
    if a.skk:
        dictionary = (ROOT/"build/skk/SKKL.DIC").read_bytes() if word else None
    else:
        from mk_skk_dictionary import encode, reading, candidate, diagnostic_candidates, okuri_key
        # Original small fixture, no copied SKK data.
        entries={reading(k):[candidate(v) for v in values] for k,values in
                           {"にほんご":["日本語"],"かんじ":["漢字","感じ","幹事"],
                            "へんかん":["変換"],"じしょ":["辞書"],
                            "きょう":["今日","京"],"がっこう":["学校"]}.items()}
        entries[reading("てすと")]=diagnostic_candidates()
        entries[okuri_key("かk")]=[candidate("書"),candidate("描")]
        entries[okuri_key("よm")]=[candidate("読"),candidate("詠")]
        entries[okuri_key("たb")]=[candidate("食")]
        entries[okuri_key("おおk")]=[candidate("大")]
        entries[okuri_key("いk")]=[candidate("行")]
        dictionary=encode(entries)
    word_path = system/(("SKK-real-" if a.skk else "SKK-")+a.media+".DIC")
    if word:
        word_path.write_bytes(dictionary)
        opts["utilities"].append(("SKK.DIC",dictionary))
    else:
        word_path.unlink(missing_ok=True)
    if a.skk:
        extra = (ROOT/"build/skk/KANJI.DIC").read_bytes()
    else:
        extra = encode({reading("かんじ"): [candidate("漢字"), candidate("監事")],
                        reading("こう"): [candidate("工"), candidate("校")]})
    from boot_layout import RESERVED
    total, fats, roots, spc = {"2d": (640,2,64,1),
                              "2hd": (2464,4,64,2),
                              "hdd": (whole_hdd_total(a.hdd_model or 9),12,128,8)}[a.media]
    block = spc*512
    used = sum((len(z)+block-1)//block for z in args[1:]+
               [opts[k] for k in ("chkdsk","syscom","formatcom")]+
               [z for _,z in opts["utilities"]])
    # CONFIG.SYS occupies one cluster for either dictionary list.
    used += (len(dictionary_config(a.media, True, word=word))+block-1)//block
    available = (total-RESERVED-(a.media=="2hd")-2*fats-roots//16)//spc-used
    required = (len(extra)+block-1)//block
    include = a.media=="hdd" or (available-required)*block >= 16384
    if a.skk and not include:
        raise ValueError(f"{a.media}: full KANJI.DIC needs {required*block} bytes "
                         f"plus 16 KiB free; available {available*block} bytes. "
                         "Do not silently truncate or omit the single-kanji dictionary.")
    extra_path = system/(("KANJI-real-" if a.skk else "KANJI-")+a.media+".DIC")
    if include:
        opts["utilities"].append(("KANJI.DIC",extra))
        extra_path.write_bytes(extra)
    else:
        extra_path.unlink(missing_ok=True)
    config = dictionary_config(a.media, include, word=word)
    opts["utilities"].append(("CONFIG.SYS", config))
    (system/(("CONFIG-real-" if a.skk else "CONFIG-")+a.media+".SYS")).write_bytes(config)
    print(f"{a.media}: KANJI.DIC {'included' if include else 'omitted (capacity)'}")
    raw = make_hdd(*args,model=a.hdd_model or 9,**opts) if a.media=="hdd" else make(*args,hd=a.media=="2hd",**opts)
    a.output.mkdir(parents=True, exist_ok=True)
    stem = a.output/image_stem(a.media, skk=a.skk)
    stem.with_suffix(".img" if a.media=="hdd" else ".raw").write_bytes(raw)
    if a.media!="hdd":
        stem.with_suffix(".d88").write_bytes(d88(raw,a.media=="2hd"))

if __name__ == "__main__":
    main()
