# Japanese support: scope and JP-1 investigation

## Scope

Support MS-DOS 2.11 standard APIs and a documented ANSI console subset.
Do not implement undocumented Fujitsu DOS extensions, PC-98/IBM BIOS,
DOS/V-specific interfaces, direct foreign VRAM access or DOS 3+ APIs
merely to run an application. Keep the existing English build working.
Use Shift-JIS compatible with available FM-11 JIS fonts, not full CP932.
The early stock FM-11 subsystem ROM is the minimum compatibility target.
Use the same DOS console implementation on early/late stock and compatible
ROMs; do not require 37h or emulator-private interfaces. Japanese input
must be guest-native: no host IME integration.

## JP-1 source review

Reviewed fm11-msdos2 d5f89d8 and fm11-emulator f7a5e51.
No guest execution or original-ROM binary inspection in this stage.

Compatible display firmware (roms/compatible/display6809.asm):
- 37h, mailbox +3=FFh enables Shift-JIS; other values disable it.
  Clears pending lead; +4/+5 auxiliary semantics incomplete.
- 12h and 03h share stream output, preserve pending lead across calls.
  Lead 81..9F/E0..EF, trail 40..FC except 7F; convert to JIS and
  use existing font selector. At 80 columns consume two cells, wrap
  before drawing if only one remains. 40 columns consume one cell.
- 34h directly draws JIS glyph with stationary cursor, not a drop-in
  substitute for stream output. Early-ROM fallback needs explicit
  cursor movement and scrolling, and should not be claimed yet.
- 24h display status; 0Ah console parameters; 0E/0F flag operations.
  Flag 6 hardware text scroll without flag 14 graphics coupling
  leaves graphics stationary. Use coupled scroll for Japanese console.
- Native parser handles ESC G, ESC =, ESC ., ESC T/Y/* and tab commands,
  not ANSI CSI. Preserve native subsystem protocol for other OSes.
- JIS78 font coverage and installed level-2 ROM limit displayed glyphs.
  Do not claim CP932 vendor extensions or modern JIS repertoire.
- Current compatibility notes and tests document partial stock ABI
  coverage. Original ROM command inventory:
  https://haserin09.la.coocan.jp/fm1116rom.html (37h added in later models).

DOS transport:
CHWRITE -> HWOUT 0580:0008 -> local_out -> local_subcall(12h).
One-byte writes already work with persistent ROM stream state.
SUBCALL 0580:0041 accepts AL=command, AH=parameter; existing helper
has command-specific payloads, so do not assume arbitrary mailbox
arguments or return fields are accessible through that ABI.
For the early-ROM path, extend the transport for verified multi-byte
mailbox parameters and results (including 34h JIS output and 0Ah query).
Check both transport CF and mailbox status (FC80). Do not enable 37h.
Existing RE_INIT IRQ setup is independent; initialize output before
DOS banner if feasible, otherwise document which output precedes it.
Do not change fixed hardware entry offsets or 8192-byte IO.SYS layout.

## DBCS review

Official source switches found in MSCODE, DOSMES, MISC, DIRCALL, DEV,
XENIX; COMMAND uses COMSW with KANJI=FALSE and IBMJAPAN=FALSE.
CPARSE, TCODE, TCODE2, TCODE4, TCODE5 contain conditional paths.
TCODE2 TESTKANJ recognizes 81..9F/E0..FC (ZF clear for lead).
Kernel DIRCALL/XENIX reference TESTKANJ; kernel definition not yet
established. Check link and add a kernel-local routine if missing.
DOSMES has Japan country table 81. MISC/DEV/XENIX implement E5/05
directory-name handling. Do not conflate that with full DBCS validation.
EDLIN/EDLPROC contain separate KANJI switches and TESTKANJ.
Review remaining utilities individually; current binaries are not
verified as Japanese-aware. STRIN and reconstructed IO require review
for character-width editing/echo. Test 95 5C (表), trail ASCII lowercase,
8.3 byte limits, dangling leads, E5 initial bytes, wildcard/path
handling, rename, delete, directory traversal and redirection.
Keep IBMJAPAN disabled; no foreign BIOS dependencies.

## ANSI and input design

ANSI parser belongs in DOS CON output, not common firmware and not
AUX or redirected disk output. Preserve state across device requests.
Track DBCS pairs before interpreting controls; define bounded parameter
count/value and malformed-sequence recovery. Translate cursor position,
relative movement, erase and attributes to verified native commands.
Query actual console position where needed; do not assume DOS CARPOS
matches screen cursor after ANSI. Start with CSI A/B/C/D/H/f/J/K/m/s/u,
then 6n only after reply FIFO semantics are defined. Document unsupported
SGR/erase/mode operations rather than claim full ANSI.SYS compatibility.
Preserve CR/LF/BS/TAB and Ctrl-C/Ctrl-S behavior. Native ESC G used for
boot attributes must not conflict with ANSI state.

## Revised native Japanese input design

No host IME integration or SDL UTF-8 injection. Preserve ordinary FM-11
keyboard input and IRQ FIFO, including polling fallback. A guest-native
optional resident FEP converts roman letters to kana and subsequently
kana to kanji using a documented, license-reviewed dictionary. Prefer
a compact indexed on-disk dictionary and bounded cache for 128 KiB.
Start with romaji/kana and explicit conversion mode, then single-word
conversion and candidate selection. SKK-style interaction is a candidate,
not a commitment to a particular dictionary or external API.
Use a separate committed-byte FIFO with atomic two-byte admission;
do not expose uncommitted composition as ordinary input. No disk I/O
or DOS calls in hardware ISR, CON driver request, or reentrant DOS
input path. Dictionary I/O needs a safe execution context: investigate
pre-opened/raw dedicated dictionary storage, bounded preloading, or
a separately scheduled safe DOS context before selecting architecture.
Do not recursively call INT 21h from a CON request. FEP must be optional;
unloaded/disabled behavior must preserve existing CON/AUX and HLT waits.
Determine feasible DOS 2.11 load/unload and hook mechanism before
committing to a DEVICE= driver or TSR ABI. No undocumented Fujitsu FEP API.
AUX and redirected file input remain transparent.

## Current Japanese output correction

COMPAT-2 replaces the original 34h plus two ANK placeholders with
09h attribute/JIS records and explicit cursor advancement. This
uses the same early-ROM block ABI as the FEP status line, without
requiring late-ROM 37h. Normal CR/LF and automatic wrapping are
selected explicitly (flags 5 and 13 clear). Stock backspace erasure
still requires guest validation; no emulator-specific detection.

## Revised Japanese output design (historical)

Use common early-model operations: DOS CON recognizes complete Shift-JIS
pairs, converts to JIS and invokes 34h (mailbox +3/+4 JIS word).
Use 12h for ANK and native controls, and verified native cursor/query
and erase operations. Do not rely on late-model 37h. 34h is stationary
in compatible ROM and has direct-output ownership semantics; verify
early stock cursor advancement, attribute/placeholder handling and
erase/scroll behavior before choosing the precise sequence. In 80-column
mode fullwidth occupies two columns; wrap before drawing at column 79
(zero-based). Handle last row, CR/LF, backspace, overwrite of either
half, invalid/dangling lead and missing glyph. Use coupled text/graphics
scroll where supported, otherwise implement a verified common fallback.
Verify early stock ROM first and compare late stock and compatible
ROMs. No claim of real hardware testing or full glyph repertoire:
available JIS ROM banks determine coverage. If a stock operation
differs, document the difference and implement a common safe sequence
rather than introducing an emulator-specific shortcut.

## Revised next stages

JP-2: implement common early-ROM Japanese console output and mailbox
transport, 80x25/400-line where supported, explicit JIS conversion
and cursor/scroll/erase handling. Test split writes, mixed ASCII/kana/
JIS, wrap, overwrite, clear, scroll and English regression. No 37h.
JP-3: separate Japanese build outputs, DBCS kernel and COMMAND,
country/filename/editing tests. Ensure fixed IPL and resident size bounds.
JP-4: guest-native optional FEP foundation, romaji-to-kana conversion,
mode switching, committed byte FIFO, safe input and echo integration.
JP-5: native FEP kana-kanji conversion, dictionary indexing/caching,
candidate selection, memory budget and license review. No host IME.
JP-6: ANSI console subset and Japanese-aware external utilities;
test sequences split across writes and interleaved with Shift-JIS.
JP-7: validate portable applications and all three ROM configurations,
not foreign machine APIs.

JP-1 is a source investigation, not implementation or guest acceptance.

## JP-2 initial display-only build

make japanese builds all three media under build/images/ja, leaving the
normal English images and core untouched. make verify-japanese checks
these fresh images including JPTEST.TXT. No 37h or host IME is used.
The 34h path uses the two transparent space placeholders documented in
the compatible ROM's Japanese CP/M-86 compatibility implementation.
0Ah supplies column/row; at column 79 send CR/LF before drawing.
Flag 14 couples graphics scrolling; 24h checks Kanji/400-line status.
The boot ROM must establish 80x25/400 geometry. If status/setup fails,
retain byte output (no Japanese display claim); no automatic mode switch.
The JP mailbox wrapper adds entry 0045h only to the Japanese hardware
build and checks FC80 status. Existing entries and fixed IO.SYS bounds
remain. AUX/PRN and redirected files are unchanged. Malformed lead/trail
pairs produce '?' and reprocess the second byte. JIS rows above 73h
produce '?'; missing-font/other unsupported glyph behavior is ROM-dependent.
Full DBCS editing and file names remain JP-3, native FEP later.
TYPE JPTEST.TXT exercises mixed ASCII/kana/kanji, columns 79/80 and
scroll. Test early stock, late stock and compatible ROMs with first-level
Kanji ROM and 80-column/400-line mode; compare clear/overwrite/scroll.
Early stock behavior and build/guest tests are not yet verified.

## JP-2 acceptance

User confirmed correct Japanese text and scrolling with late stock and
compatible ROMs. Early stock ROM unavailable; common command design is
accepted by user, actual early-ROM operation remains unverified.

## JP-3 initial implementation

Separate core-ja and system-ja outputs; normal make still builds English.
Enable generic KANJI paths in STDSW, COMSW, DOSMES, MISC, DIRCALL, DEV,
XENIX/XENIX2 and SYSINIT without IBMJAPAN. FCB.ASM already supplies
kernel TESTKANJ via STDFCB. Match display lead range 81..9F/E0..EF.
Use original country 81 table and E5/05 handling. Correct FCB scanning
when a pair would straddle a byte field and guard truncated NUL paths.
Add buffered input pair admission and two-byte backspace. Existing ASCII
template editing remains; Japanese template replay is intentionally
disabled rather than split pairs. Full Japanese editing, malformed
inputs and wrapping require additional guest checks. Keep HLT patches.
JPAPI.COM tests country, create/write/read/rename/delete via standard
DOS APIs, including 5C/lowercase trails and E5 lead. JPTEST.BAT tests
COMMAND COPY/TYPE/REN/DIR/DEL without requiring Japanese keyboard input.
Use expendable disk copies; the tests create and delete named files.
External utilities are not rebuilt yet; avoid CHKDSK /F on Japanese names.
No independent assembly/link/guest test in development environment.

## JP-3 acceptance

User confirmed build/tests, Japanese banner, JPAPI, JPTEST.BAT COPY/TYPE,
REN/DIR/DEL and normal functions. JP-3 accepted. Japanese template replay
remains limited as documented; FEP and ANSI remain future work.
CLOCK-1 is a shared English/Japanese prerequisite before JP-4.

## JP-4 initial implementation

Japanese IO.SYS contains a resident input filter, disabled at boot.
Ctrl-backslash (1Ch) cycles ASCII -> hiragana -> katakana -> ASCII,
when the JP-2 display is active. No host IME or new ROM commands.
The foreground PEEKKEY path consumes raw IRQ FIFO or polled input,
converts roman syllables, and publishes committed SJIS bytes via a
12-byte staging FIFO; KEYVALID preserves peek semantics. WAITFIFO
checks staged bytes before HLT. CON flush clears staged and pending
input without conversion; AUX and IRQ handlers are unchanged.
The generated table supports common romaji, contracted sounds,
double consonants and n before consonant, nn, n' and nonletter.
Unrecognized prefixes pass through as ASCII. Pending roman letters
are not echoed; kana is immediately committed and echoed by the DOS
application, not the driver. Backspace cancels a pending letter or
passes through to the application's editor. Mode change flushes
pending text; Ctrl-C/Ctrl-X discard it. No composition display,
dictionary, candidate UI, or unloadable FEP yet. The integrated
filter is runtime-disableable but its code remains resident.
Test COPY CON / ECHO filename input, mode cycling, pending backspace,
two-byte deletion, IRQ/HLT idle, AUX and JPAPI/JPTEST regression.
No local MASM/DOSBox or guest execution; IO.SYS size limits unchanged.

### JP-4 FIFO selector correction

Guest report: typing ni produced n-kana, NUL (^@), i-kana. FEP_MATCH
clobbers SI, which FIFOGET uses as the CON/AUX selector. Reinitialize SI
before every raw FIFOGET inside FEP_READ, not merely on entry. Add
source-contract regression and explicit n-row conversion examples.
Guest retest pending.

## JP-4 display and punctuation follow-up

Maintainer confirmed hiragana input, fullwidth BS and Japanese filenames
with e24844b. Ctrl-backslash now changes native cursor shape using ESC .
ASCII full/default, hiragana underline, katakana half-height. No fixed
status line. Preview of pending roman letters uses 08h/09h at the current
cursor without moving it; only blank ANK cells in the same row qualify.
Save/restore attribute/character records before raw keys, CON output or
flush. Suppress preview on occupied/JIS cells or at insufficient space.
Applications that bypass CON may invalidate the preview; not supported.
Kana mode maps comma/period/hyphen/brackets to SJIS Japanese punctuation.
Switch to ASCII for literal filename dots. Existing committed bytes and
DOS echo are unchanged. Early ROM 08h/09h protocol inferred from stock
ROM notes, not tested here. Remaining: guest verification on both ROMs,
including row-boundary backspace (no claim of complete editing across
wrapped lines), preview restoration, modes and punctuation. Fixed IO.SYS
size constraints still enforced; no local assembly or guest run.

## JP-4 fixed status line

Japanese build defaults to FEPSTATUS=ON in CONFIG.SYS; OFF retains
80x25 and kana input, without mode indication. SYSINIT parses the
normalized ON/OFF value and calls a resident far entry after DOCONF.
01h restricts ordinary output to rows 0..23 with PF display disabled
(+8=0); 0Ah verifies region height and PF setting. The cursor is
preserved across this region change and every status redraw, including
candidate acceptance and drawing-error exits after graphics selection.
Stock ROM erase and block commands are not assumed cursor-neutral.
Cold JP_INIT explicitly selects
native controls and full 80x25 geometry before the boot banner.
No runtime geometry changes. Replace cursor shape indication with
white JIS mode label and ASCII help on a blue graphics background.
0Dh clears below console region, 09h writes label, 07h writes help,
21h selects blue plane and 15h fills pixels (0,384)..(639,399).
Restore graphics selection and console attribute. Repaint after native
clear and mode change; ordinary regional scroll leaves row 24 intact.
Direct subsystem manipulation is not supported. ANSI future work must
respect configured region. No local MASM/link/guest testing; especially
verify ROM color, reserved-row semantics and IO.SYS size.

## JP-4 acceptance and JP-5A composition

Maintainer confirmed packed boot, mode labels, reserved 24-row scrolling,
Japanese input, and lowercase fepstatus=off. CLS still requires JP-6 ANSI.
JP-5A uses the reserved row for up to 24 composition bytes and four
pending roman letters. Both kana modes buffer text; Enter or Space
commits pending text without passing the key, subsequent Enter/Space
passes normally. Space becomes conversion in JP-5B. Esc cancels pending
text, BS removes pending roman letter or complete last DBCS character,
Ctrl-C/X cancels and passes through. Mode switch commits old composition.
Other controls and raw high bytes commit before passing through; overflow
commits the entire composition plus current key atomically. FEPSTATUS=OFF
keeps immediate conversion. No dictionary, DOS reentry, or cursor overlay.
Status row uses existing 09h records and blue background. Queue 40 bytes,
composition 24 bytes. No local assembly/guest acceptance yet.

## JP-5 system layout and dictionary cache

Use SKK-derived, separately licensed indexed on-disk dictionary data;
select and pin the exact upstream dictionary and review its license
before inclusion. No dictionary data is imported in this commit.
Reserve top-of-RAM cache storage in Japanese HWINIT, 1/8/16/32 KiB
for 128/256/512/near-1024 KiB. Keep dictionary lookup and candidate
code within the 12 KiB driver/SYSINIT slot as feasible; no recursive
DOS calls from CON. Future lookup will manage bounded sector cache,
FAT traversal, media validation and error handling. Cache is reserved
but not used yet. System layout v3 uses 73 reserved sectors, 16 KiB
uncompressed IO.SYS and hardware segment 0700h. All builds share it;
old disks must not be mounted on the new driver with fixed BPBs.

## JP-5B dictionary format

Pinned SKK S/M/L sources (GPL-2.0-or-later) can be downloaded and converted
with make skk-dictionaries; make japanese-skk builds the S/M/L versions
for 2D/2HD/HDD. Default make japanese uses a tiny original test fixture
in SKK.DIC. The binary file has a 512-byte header with magic FM11SKK1,
leaf count and SHA256 of leaf bytes. Sorted 512-byte leaves contain
bounded variable-length records: reading length, candidate count, kana
indices, then length-prefixed SJIS candidates. No record crosses a page.
Initial conversion accepts only okuri-nasi hiragana readings of up to
12 kana and up to eight fullwidth JIS candidates of 24 bytes each.
Unsupported SKK expressions, annotations, okuri and non-JIS glyphs
are omitted. Source dictionary ordering of candidates is retained.

JP-5B: search the boot-volume FAT12 root for SKK.DIC, validate BPB
and header, map pages through the FAT chain, binary-search leaf first keys
and scan selected records. Direct-mapped sector cache uses 2/16/32/64
slots in the reserved RAM; invalidate all tags on DOS writes to the boot
unit and before each floppy conversion (media may have changed).
Space cycles up to eight candidates, Enter commits, Esc returns to reading,
Backspace in candidate mode also returns to reading. No match retains
reading. No DOS API calls from CON. FEPSTATUS=OFF retains immediate kana.
The normal build uses an original tiny fixture, full SKK images use
build/images/ja-skk and verify-japanese-skk. No guest acceptance yet.

## JP-5C-1: unlimited-by-buffer candidates

FM11SKK2 replaces FM11SKK1; regenerate SKK.DIC. Leaf records contain a
16-bit candidate count and start/end page/offset pairs into a packed
candidate stream. Each candidate has a length prefix and suffix;
records may cross 512-byte boundaries. Only the current candidate
(up to 24 bytes) is resident. Space moves forward, Ctrl-P moves backward
in candidate mode only, both wrap. Candidate index/count are 16-bit.
The original test fixture includes the synthetic reading てすと (tesuto)
with 300 JIS level-1 kanji, solely for boundary and wrap testing.
On floppy, each candidate navigation reopens the dictionary and compares
its stored header identity to the original. On HDD, this is required after
a boot-volume DOS write invalidates the cache. The header comparison is
not a runtime cryptographic verification of all dictionary data.

## JP-5C-2 single-kanji comparison

JP-5C-1 accepted: 300 test candidates displayed, real SKK2 works.
Run make compare-kanji to generate MOZC.DIC, SKKS.DIC, SKKL.DIC,
KANJIDIC.DIC and comparison.json under build/kanji. The common FM11SKK2
encoder and existing reading/character constraints are used. Report
actual binary bytes, reading count, reading-candidate pairs, maximum
candidate count, unique coverage of JIS level 1/2 and sample ordering.
Coverage denominators distinguish the full standard from the current
JP_OUT row <= 0x73 restriction. Mozc and SKK preserve source order;
KANJIDIC2 uses frequency/grade/codepoint ordering, not IME rankings.
KANJIDIC2 is a changing upstream snapshot: date and SHA256 identify
it; pass --kanjidic for an existing snapshot, --skip-kanjidic to omit.
No change to guest, cache size or image layout. Select FD dictionary
only after comparing measured outputs and available disk space.

## JP-5C-3 dictionary preparation

The selected single-kanji dictionary is derived from the same pinned
SKK-JISYO.L source (GPL-2.0-or-later), using the JP-5C-2 selection.
make skk-dictionaries also generates build/skk/KANJI.DIC, with a full
FM11SKK2 round-trip check. The ja-skk HDD image contains KANJI.DIC;
verify-japanese-skk checks its exact bytes. Floppy images are unchanged
pending capacity checks. The guest still opens SKK.DIC only; FEPDICT,
multiple-dictionary navigation and cross-drive cache handling remain
unimplemented. No guest acceptance yet.

### JP-5C-3 configurable dictionary volume

CONFIG.SYS accepts FEPDICT=I:KANJI.DIC (optional root backslash), or
any A: through I: root ASCII 8.3 name using letters, digits, _ and -.
Without FEPDICT the boot-volume SKK.DIC remains the default. The driver
uses the selected unit for native BPB validation, FAT and data reads.
The same cache is invalidated on unit change and writes to that unit;
floppy reopen checks remain. This is a single selectable dictionary
prerequisite, not yet an ordered multi-dictionary list. No guest test.

### JP-5C-3 ordered dictionary list

FEPDICT accepts one to four explicit root files separated by commas or
semicolons without spaces, e.g. FEPDICT=A:\\SKK.DIC,I:\\KANJI.DIC.
Invalid lists leave the previous configuration intact. No FEPDICT still
means boot-volume SKK.DIC. Duplicates across dictionaries are intentionally retained. Lookup stops
at the first matching dictionary. Within that dictionary, Space and
Ctrl-P use the existing streaming cursor; only at a boundary does the
driver search subsequent/preceding dictionaries, skipping missing or
nonmatching files and wrapping. The status line shows the current
physical drive and 8.3 filename and the dictionary-local index/count.
No up-front global count or repeated candidate scans are performed.
Floppy media revalidation and the shared sector cache are unchanged. Test fixture
KANJI.DIC overlaps かんじ (漢字, 監事) and adds こう (工, 校).
Real and fixture images include KANJI.DIC on HDD and on floppies when
at least 16 KiB of data area remains. Guest and MASM checks pending.

### Status line layout

Keep exactly one reserved row (physical row 24). Remove all keyboard
operation guides, including the ASCII-mode Ctrl-backslash hint. During
candidate selection show dictionary-local index/count at columns 43-53
and the right-aligned drive and 8.3 name at columns 66-79 (zero-based).
Otherwise leave these fields blank, except No match when appropriate.
The mode label, composition and keyboard behavior remain unchanged.

### JP-5C-3 image defaults and acceptance

The maintainer confirmed single-file drive selection, multi-dictionary
navigation and the one-row status display. Generated Japanese boot
images now contain CONFIG.SYS selecting their packaged dictionaries
in order, using A:/E:/I: for 2D/2HD/HDD. The image builder reserves the
CONFIG.SYS cluster before testing the 16 KiB floppy free-space floor;
verification checks the actual config contents. Missing FEPDICT still
uses boot-volume SKK.DIC. No changes to guest assembly or cache logic
in this final packaging step. Fresh image boot acceptance remains.

### JP-5C-3 final real-dictionary packaging policy

The maintainer selected single-kanji coverage over partial word dictionaries
on floppy media. Real 2D and 2HD images contain the complete SKK-L-derived
KANJI.DIC only; the HDD contains the complete SKK-L-derived SKK.DIC followed
by KANJI.DIC in FEPDICT. No S/M word dictionaries are packaged. Standard
skk-dictionaries generates L and KANJI only; --all-sizes is optional for
manual use. If the full single-kanji dictionary cannot fit with the 16 KiB
FD free-space floor, image generation fails rather than silently reducing
coverage. The independently authored ja fixtures retain both dictionaries
for regression testing. Verification checks exact generated dictionary bytes,
CONFIG.SYS, FAT layout and the free-space floor. No guest code changes.

## JP-5C-4 SKK-style keyboard operation (initial step)

JP-5C-3 is accepted by the maintainer. Ctrl-backslash now toggles only
ASCII and hiragana; the permanent katakana mode and label are removed.
In composition mode, lowercase q commits the original reading as
fullwidth katakana, even during kanji candidate selection. It does not
change the mode. Lowercase l commits pending input and switches to ASCII.
When FEPSTATUS=OFF the immediate-kana path supports the two-mode toggle
and l, but has no editable reading for q conversion. Space, Ctrl-P,
Enter, Esc, dictionary order and one-row display are unchanged. This is
an initial keyboard step, not full SKK compatibility: uppercase conversion
start, okuri-ari and other SKK commands remain pending. Guest test pending.

### JP-5C-4 uppercase-started reading

Lowercase romaji commits kana immediately; uppercase starts an editable
reading, after flushing an ordinary pending prefix. Space converts only
an explicit reading; ordinary Space and Enter pass through after pending
romaji is flushed. x selects previous candidate (Ctrl-P remains an alias),
while x outside candidate selection retains small-kana romaji use.
Typing after a selected candidate accepts it; uppercase starts another
reading. q commits an explicit reading as katakana, l returns to ASCII.
The same status row shows > for reading and * for candidate selection at
column 10. Escape, backspace, console flush, and mode switches clear or
edit transient reading state as appropriate. FEPSTATUS=OFF remains direct
kana input. A second uppercase inside an unconverted reading is folded
into the reading until JP-5C-5 adds okuri-ari; JP-5C-6 is cache optimization.
Guest validation pending.

### JP-5C-4 supplemental symbol input

The maintainer accepted uppercase reading and direct kana. Add explicit
L fullwidth Latin mode (mode 2, never entered by the normal Ctrl-backslash
toggle), Ctrl-J or Ctrl-backslash to hiragana. Printable ASCII is mapped
using a 95-word JIS-compatible table; controls pass unchanged except mode
switch. z prefix recognizes the ten documented symbols before l, punctuation
or romaji handling. Ctrl-Q starts a four-decimal-digit kuten entry when the
status row is enabled; Enter emits a complete Shift-JIS pair for rows 1..83,
cells 1..94. Invalid range stays editable; unassigned cells are not checked.
Escape cancels; BS edits; console flush clears the transient code state.
One status row remains; KUTEN plus digits is displayed only during entry.
No dictionary access, no dictionary format changes. Guest tests pending.

## JP-5C-5 okuri-ari conversion

Maintainer accepted JP-5C-4 symbol input. Word dictionary conversion now
includes okuri-ari entries using a final key byte 0x80..0x99 for the
initial Roman suffix letter; FM11SKK2 layout is unchanged. Single-kanji
selection still uses only okuri-nasi. Ignore strict suffix-specific blocks
rather than merging their candidates. A second uppercase marks the suffix
boundary; automatically search when its first romaji syllable completes.
Original reading is retained for cancellation or miss. Candidate preview
and commit append the typed suffix to the selected stem; input remains
24 bytes, accepted view 48 bytes and queue 64 bytes. Preview shows at
most 28 cells. A + marker indicates suffix reading. Fix local forward
navigation direction in multi-dictionary mode. Regenerate dictionaries;
no new on-disk format version required. Guest build and timing pending.

## JP-5C-6 dictionary lookup optimization

Maintainer accepted okuri-ari conversion. Sector tags encode physical
unit and LBA without increasing the top-of-RAM cache allocation. HDD
entries survive FD opens and other-unit DOS writes. FD opens invalidate
only the selected unit because no reliable hardware media-change
notification is available. Candidate navigation still revalidates FD
BPB/root/header each user action; the immediately preceding successful
lookup is sufficient for an internal reverse-wrap action. DOS writes
invalidate their physical unit, including inactive configured dictionaries.
A verified contiguous FAT run accelerates backward seeks and forward
seeks beyond a previously visited run; no unverified FAT link is skipped.
A stream byte cursor reuses the mapped sector during each candidate load,
including cross-sector records; it is reset before a new load or footer.
Cache sizes, disk format, dictionary format and ordering are unchanged.
Host reference checks added; MASM size and guest performance remain pending.

### JP-5C-6 resident size correction

The first optimized driver linked at 12461 bytes (173 over the 12288-byte
limit). Shorten branch islands whose target fits the 8086 short range,
retaining target labels, and encode the fullwidth Latin table as 95
trail bytes instead of 95 words; derive the lead from the ASCII range.
All existing characters, cache capacity and lookup behavior are retained.
The branch displacement check uses conservative instruction-size upper
bounds; actual MASM link size must be verified on the maintainer's host.

## JP-6A resident layout preparation

Maintainer accepted JP-5C-6. Last linked driver 12205/12288 bytes,
hardware 1873/4096 bytes. Move hardware segment to 0760h, allocating
13824 bytes to driver/SYSINIT and 2560 bytes to hardware. Keep 0400h
IO load, 0800h DOS load, 16 KiB IO.SYS and 73-sector disk layout.
Change resident hardware ABI signature to FM11SYS4 and update SYS and
FORMAT far-call segments and signature check. Rebuild all utilities
with the OS; old/new hardware ABIs must not be mixed. Entry offsets
remain fixed. ANSI implementation follows; this commit is the layout
prerequisite. No MASM/link or guest execution here.

## JP-6B ANSI console initial implementation

Maintainer accepted JP-6A. Common CON-only CSI parser in English and
Japanese builds, state retained across requests, eight byte parameters
saturated at 255. Preserve native ESC G/=/. sequences and their arguments,
prioritize pending Shift-JIS lead, discard unsupported/private CSI.
A/B/C/D, H/f, s/u use 0Ah query and native ESC = position; J/K modes
0/1/2 use 20h filled rectangle with glyph erasure and current attributes.
CSI 2J homes (DOS ANSI.SYS convention). Use active console height from
0Ah, excluding FEP row. SGR 0/30..37/39 only; unsupported attributes,
background color, device responses and key remapping not implemented.
ANSI mailbox wrapper is available in all builds with earlier entry offsets
unchanged. ANSITEST.TXT fixture included in Japanese images. Guest tests
and MASM size verification pending. Early stock ROM remains unverified.

### JP-6B remaining ANSI functions

Maintainer confirmed basic ANSI and 707 bytes free in driver. Implement
SGR 1/22 intensity bit 20h and 7/27 reverse bit 08h, verified against
emulator text attribute tests. No independent background, underline or
blink (not supported/verified by this console implementation). DEC ESC 7/8
save/restore position and native attribute separately from CSI s/u.
Private CSI ?25h/l uses native flag 0, preserving cursor shape. DSR 5n/6n
uses a 16-byte dedicated synchronous CON reply buffer; replies compact
and append atomically if eight bytes remain, otherwise drop whole reply.
Existing peeked byte keeps priority; replies precede FEP/IRQ input and
prevent HLT. CON flush clears replies. AUX unaffected. Guest verification
and resident size pending.

## JP-6C Japanese external utility builds

Maintainer accepted JP-6B. Rebuild EDLIN, FIND, MORE, SORT and CHKDSK
from pinned sources in isolated Japanese workdirs. EDLIN path scan and
search advance by DBCS character; preserve original replacement ABI.
FIND restarts at next character after failed partial match. MORE uses
OEM console, buffers a lead across read chunks and counts fullwidth cells.
SORT disables bytewise English collation; /+n remains byte column.
CHKDSK broken-parent fallback scans separators forward and converts FAT
05h first-byte escape for pathname use. Original sources unchanged.
FC case-insensitive comparison and DEBUG pathname uppercase need a
separate audit; remain original binaries, document restrictions. EXE2BIN
unchanged. JPTOOLS.BAT checks non-destructive basic functions. Build and
guest verification pending; especially validate EDLIN replacement and
CHKDSK /F on disposable images. No resident driver growth.

### JP-6C SORT allocation correction

SORT allocates its own workspace using DOS AH=48h. A freshly linked MZ
with unrestricted maximum allocation lets EXEC consume all available
memory before SORT can request its buffer. Limit the published Japanese
SORT MZ maximum extra paragraphs to max(minimum,1), preserving the
minimum, relocation table, code and stack. Zero maximum is avoided
because DOS 2.11 treats it as load-high. Cap workspace at 0FFFh paragraphs
rather than 1000h (16-bit byte count overflow), reject tiny workspaces,
reserve four extra bytes for record termination, and check READ carry.
Disable unused English table in SORTMES too. Actual linked header and
guest execution require maintainer verification.

### JP-6C remaining utilities

Maintainer confirmed SORT, JPTOOLS and EDLIN editing/saving. FC /C and /W
use a shared character-token comparator preserving DBCS byte pairs and
normalizing ASCII whitespace/case only. DEBUG pathname scanning skips
valid DBCS trails without folding them, saves the true first-byte pointer,
and resets extension tracking at real directory separators. Japanese DEBUG
uses OEM DOS I/O switches. Rebuild both from pinned sources; original
English binaries unchanged. Guest build and behavior pending.

## JP-6D integration regression

Maintainer confirmed FC and DEBUG, completing JP-6C. Extend existing
JPAPI.COM with bounded, local-CON DOS API tests for split-write CSI,
queued DSR 5n and 6n, fullwidth cursor advance, DEC and CSI cursor
save/restore. Output is JP-6D ANSI PASS or FAIL (exit 2); non-CON handles
SKIP. Run with no redirected handles and no keyboard input during test.
ANSITEST.TXT adds visible intensity/reverse/DEC/cursor visibility checks;
never embeds DSR in TYPE fixtures. No resident code or new image files.
Run on copies of fresh 2D/2HD/HDD images, 128/256/1024 KiB, 8088 and
V20. For ja synthetic images verify Tesuto 300 candidates and okuri;
for ja-skk real FD single-kanji, real HDD both dictionaries. Check FEP
status row ON/OFF, English boot/ANSI smoke, and native-ROM compatibility
where available. Run JPTOOLS and JPTEST on representative configurations;
verify-images only before modifying media. CHKDSK /F only on disposable
copies. This is a test implementation, not a claim of executed matrix.

## JP-7 portable applications and ROM compatibility

Maintainer accepted all 21 JP-6D checks. JP-7A adds a portable DOS 2.11
COM probe in an optional synthetic 2HD image (make japanese-compat;
make verify-japanese-compat). Normal 2D/2HD/HDD distribution images and
resident code are unchanged. JP7 uses standard INT 21h only, checking
COM resize, allocate/free, create/write, duplicate shared seek position,
read, DBCS rename/find/delete, country and clock. Run in a writable
scratch directory with J7*.TMP absent. PASS or a numbered failing stage
(1 version/resize, 2 allocation, 3 create/write, 4 duplicate/seek/read,
5 rename/search/delete, 6 country/clock). Never intentionally overwrite
existing files; clean up only files created by the probe. No guest run
has been performed by the implementation author.

JP-7B: run independent portable applications using DOS calls/ANSI only;
record application version, provenance, minimum DOS and RAM, actual
operations, ROM variant, result and limitations. Do not redistribute
third-party executables without permission. First use already supplied
EDLIN, DEBUG, FIND, FC, SORT, MORE and EXE2BIN, then independent software
selected for MS-DOS 2.x and non-PC-specific I/O. JP-7C: repeat display,
input, ANSI and portable probes on compatible, late stock and early
stock subsystem ROMs where available. Early stock ROM is not available
in the maintainer's previously reported setup; mark untested, do not
claim compatibility. No foreign BIOS/API expansion.

### JP-7B independent application tests

JP-7A accepted by maintainer. `make japanese-apps` builds a separate
synthetic 2HD image under build/images/ja-apps, with unmodified MIT
MASM.EXE and LINK.EXE already present in upstream/bin, and APTEST.ASM/BAT.
Boot a writable copy at 256 KiB or more initially, run APTEST; verify
actual assembly, linking, execution, Japanese text and PASS. Retry at
128 KiB if memory allows. Original release images are unchanged.
Optional `APP_DIR=/absolute/path` includes locally supplied flat 8.3
files, with matching argument for verification. No automatic download
or redistribution of third-party applications. Use a clean scratch
copy (APTEST.* outputs can be overwritten on repeated runs).

Independent candidate: Generic MS-DOS Kermit MSVGEN.EXE (105352 bytes,
1993-07-12 archive listing, version to be recorded from startup).
Official listing https://www.kermitproject.org/archivefiles/bin-mskermit.html
and license https://kermitproject.org/mskermit.html (BSD 3-clause since
2011). Start with SHOW/HELP, EXIT; then test binary file transfer using
AUX if supported, with a matching serial peer and settings. Generic
DOS version uses DOS device calls; do not substitute IBM PC binary.
Small-C candidate https://github.com/ZaneDubya/Small-C : source and
binaries with author notices; minimum DOS version and actual BIOS
usage unverified, so evaluate separately before claiming support.
Use a simple ASCII hello program and file I/O test, then SJIS literal
output. No need to port foreign BIOS calls. Record exact version,
SHA256, RAM, ROM, operation and PASS/FAIL. No guest results yet.

### JP-7B application batch correction

Maintainer reported APTEST not terminating. Remove ambiguous invocation
of APTEST from APTEST.BAT: use distinct APRUN.OBJ/EXE/LST/MAP names,
explicit APRUN.EXE, and check output existence before executing. Avoid
later-DOS @ command prefix and print MASM/LINK/EXEC progress markers.
This removes potential batch re-entry if executable lookup fails; exact
cause of the reported hang is not yet established. Test from a fresh
writable copy, and if stalled report last STEP marker and registers.

### JP-7B MASM output filename correction

The original bundled MASM reports APRUN.OBJ.OBJ, Create failed when an
explicit OBJ suffix is passed. Supply output basenames APRUN for object
and listing so MASM appends its own extensions. Keep LINK's established
explicit filenames and the APRUN.EXE existence check. Guest retest pending.

### JP-7B acceptance

Maintainer confirmed MASM 1.10 interactive assembly (source APTEST,
object APRUN, listing/cross-reference NUL), LINK 2.00 APRUN.OBJ; and
APRUN.EXE output `MASM/LINK 表ヂ` (95 5C 83 61). Earlier invalid-object
errors are not evidence of a demonstrated DOS defect; exact cause not
established. At maintainer direction JP-7B is complete. Kermit and
Small-C are optional, not tested. APTEST.BAT now invokes MASM without
arguments and displays the successful interactive inputs; this revised
batch itself has not been executed. Use a fresh writable image copy.

### JP-7C ROM verification

See [JP-7C ROM validation](jp7-rom-validation.md). Reuse JPAPI, ANSI,
JPTEST, JP7 and FEP fixtures on the identical build with compatible
and late stock subsystem ROMs. Early stock ROM is unavailable in the
previously reported setup; no claim of tested compatibility. No
resident changes are justified without a reproduced difference.

### Japanese support development completion

At the maintainer's direction, JP-7C is skipped. Prior successful Japanese
display checks with compatible and late stock subsystem ROMs stand; the
proposed repeated same-build comparison was not performed. Early stock
ROM and real hardware remain unverified. JP-1 through JP-7B are accepted;
planned Japanese support development is complete. Documentation cleanup
and release preparation are separate follow-up tasks.

## Standalone SKK floppy dictionaries

Maintainer requested word dictionaries for floppy-only systems. Keep native
fixed 73-reserved-sector BPB so DOS FORMAT and SKK_OPEN need no change.
Nonbootable dictionary media contain only SKK.DIC, contiguous FAT12 chain;
2HD physical boot side is blank. Data capacities are 559 and 1900 logical
512-byte sectors. S/M membership ranks readings before L-only readings;
shorter readings then byte order break ties, L candidate order retained,
whole reading lists included until capacity. This is a deterministic
coverage heuristic, not a corpus-frequency ranking. Retain pinned S/M/L
source hashes. Build standalone dictionaries plus D88/RAW; independently
verify FAT chain, sole root entry, BPB, dictionary digest and D88 round-trip.
No change to boot images, guest driver or dictionary ABI. Actual generated
counts and guest verification pending on maintainer host.
