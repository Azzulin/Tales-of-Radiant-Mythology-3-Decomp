# Work packages

This is the list of everything that can be worked on, split into **packages** so that two people never
do the same thing. Each package has an ID (`T-NN`), a scope, an owner once claimed, and a definition
of done. The maintainer's full reasoning (in Portuguese) is in [`ORGANIZATION.md`](ORGANIZATION.md).

## How to take a package

1. Pick a package marked **open** below.
2. **Comment on its issue** ("I'll take this"). The maintainer assigns you and sets `status: claimed`.
   **The assignee is the lock**: an assigned package is taken, even if nothing has been pushed yet.
   GitHub only lets the maintainer assign you after you have commented on the issue.
3. You have **14 days**, renewable with a progress comment. Opening a **draft pull request within the
   first 7 days** is the easiest way to show progress.
4. After 14 days without activity you get a reminder; 7 days later the package is released. The link
   to your branch stays on the issue, so the work isn't lost.
5. At most **2 claimed packages per person**.
6. **One owner per package.** Working together is fine: agree on the issue, one of you owns it, and the
   pull request credits both (`Co-authored-by:`).
7. **No claim needed for small things:** up to 20 function names outside any claimed package, or a
   documentation fix, can go straight to a pull request.

Want to do something that isn't listed? Open a **"Propose work"** issue; the maintainer turns it into
a package.

Each package ID below links to its issue; all of them carry the [`package`](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues?q=is%3Aissue+label%3Apackage) label.

The [project board](https://github.com/users/Azzulin/projects/1) shows every package by status. It is a view of the issues: if the board
and an issue disagree, the issue's assignee wins.

Types: **open** = anyone can claim · **maintainer** = critical path or needs local material, not open
for claims · **blocked** = waits for another package · **done** = finished (the issue is closed and links
the pull request).

## Phase 1 — Binary map (current)

### Compiler and map (critical path)

| ID | Package | Type | Needs | Done when |
|---|---|---|---|---|
| [T-01](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/1) | **Flags of the game's own C++** (plan 1.4) | **done**: `-O2 -G0 -fno-exceptions -fno-rtti` (P-102) | — | 5 to 10 game functions print `IGUAL` in `tools/compare_function.py`; the flags are recorded in a `P-NOVO` entry |
| [T-02](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/2) | **`ext`/`ins`** (1.6% of game functions use Allegrex `ext`/`ins`, which GCC 3.3.3 doesn't emit) | open, 1 owner | — | a compiler or patch that emits them and matches one affected function, or a `P-NOVO` entry showing none exists |
| [T-03](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/3) | **Compilation-unit map** (plan 1.5) → [`EBOOT_MAP.md`](EBOOT_MAP.md) | **done** | T-01 helps | every region of `.text` has an owner (source file, library, or "unknown") |

### Free names (libraries and dictionaries)

| ID | Package | Type | Where it stands |
|---|---|---|---|
| [T-06](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/6) | Names for the `sceLibc` exports that have none (SHA-1 name dictionary) | open | 126 without a name (`libc_sem_nome` in `symbols/eboot.csv`) |
| [T-07](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/7) | Names for the 2,921 `EXP_ALFASYSTEM` exports (SHA-1 name dictionary) | open | not tried yet |
| [T-08](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/8) | LibTomCrypt: match the rest, and bring each object whose every function matches into the build (`decomp/src/lib/libtomcrypt/README.md`) | open | 15 objects in the build; psp-gcc 1.7.1 `-O3`: 21 identical, 291 different, 153 without a candidate |
| [T-09](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/9) | TomsFastMath: match | open | no results yet |
| [T-10](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/10) | Missing SDK libraries: `libm` and the region around `0x08AB3600` (`libgu` is a candidate) | open | `libm`: 11 of 216 identical |
| [T-11](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/11) | Labels already known from the translation project (95 pointer tables, `oldata` loader `0x08A04184`, synopsis table `0x08CF2F08`, `namco.bdi` opening, frame loop) | maintainer | — |

### Naming by game area (15,826 functions, almost none named)

An area is defined by its **anchor**: the package covers the anchor's functions and the functions only
it calls. A function used by several areas (utilities, memory copies) goes to the first pull request
that is merged; `tools/manual_names.py` flags any conflict, and it is discussed in the pull
request. All are **open, 1 owner**. Naming rules: [`CONVENTIONS.md`](CONVENTIONS.md).

| ID | Area | Anchor |
|---|---|---|
| [T-20](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/12) | **Text** (base of milestone M2 and of the translation) | `src/sys/gui/FontCache.cpp`, the 8 `sceLibFont` imports |
| [T-21](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/13) | Files and disc | `src/sys/file/` (`fcmd`, `sceio`, `umdio`), `IoFileMgrForUser` (14), `sceUmdUser` (5); the `namco.bdi` loader comes from T-11 |
| [T-22](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/14) | Audio | `sceSasCore` (27), `sceAtrac3plus` (11), `sceAudio` (9) |
| [T-23](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/15) | Video | `sceMpeg` (25) |
| [T-24](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/16) | Save data and system dialogs | `sceUtility` (24) |
| [T-25](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/17) | Graphics | `sceGe_user` (11), `sceDisplay` (10) |
| [T-26](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/18) | System: threads, memory, modules (including loading the `battle_prx`) | `ThreadManForUser` (40), `SysMemUserForUser` (9), `ModuleMgrForUser` (7) |
| [T-27](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/19) | Input, power, clock | `sceCtrl`, `scePower`, `sceImpose`, `sceRtc` |
| [T-28](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/20) | Game cryptography | `src/tow/crypt/` (`nsv_cipher_rsa`, `nsv_cipher_twofish`); coordinate with T-08 |
| [T-29](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/21) | Startup and main loop | entry point `0x08804128`, frame loop (from T-11) |
| [T-30](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/22) | Monster book | `src/tow/status/monsterbook/cStMBModel.cpp` |
| [T-31](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/23) | `src/sys/etc/sh2.cpp` | the source path left in `.rodata` |

### Battle modules

| ID | Package | Type | Needs |
|---|---|---|---|
| [T-04](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/4) | Import the 153 `battle_prx` into Ghidra by script, each at the address the game loads it (from PPSSPP) (plan 1.1) | open, 1 owner | — |
| [T-05](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/5) | Measure how much code the `battle_prx` share (plan 1.3) | blocked | T-04 |

### Organization and CI (good first tasks if you like tooling)

| ID | Package | Type |
|---|---|---|
| [T-40](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/24) | `tools/progress.py` counts names straight from `symbols/manual_names.csv`, so a names-only pull request no longer touches `symbols/eboot.csv` | open |
| [T-41](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/25) | Post-merge workflow on `main`: regenerates the README progress section, badges and JSON, writes at most one history line per day, and numbers `P-NOVO` entries | maintainer |
| [T-42](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/26) | CI guard against game data: rejects binary files, `.s`, `.elf`, `.prx`, `.bin`, and files over 1 MB outside `symbols/` | open |
| [T-43](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/27) | `/claim` and `/release` comment commands (assignee, `status:` label and the card on the project board move together), plus a reminder for stale claims | open |

## Later phases (not open yet)

- **Phase 2** is **done up to milestone M0**: the EBOOT builds from assembly, byte-identical to the
  original ([`decomp/README.md`](decomp/README.md)). The `splat` configuration is generated by
  `tools/splat_config.py` from [`EBOOT_MAP.md`](EBOOT_MAP.md); please don't write one of your own.

  | ID | Package | Type |
  |---|---|---|
  | [T-50](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/33) | `splat` configuration (plan 2.1) | **done** |
  | [T-51](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/34) | Build from asm (plan 2.2) | **done** |
  | [T-52](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/35) | SHA-256 check, milestone M0 (plan 2.3) | **done** |
  | [T-53](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/36) | `objdiff` and per-function progress (plan 2.4) | **done** |
- **Phase 3 has started.** The build already compiles C++: 12 game functions in `decomp/src/unknown/`,
  still byte-identical, with `objdiff` at 100% ([`decomp/README.md`](decomp/README.md)). Two
  maintainer packages come before decompilation opens to everyone:

  | ID | Package | Type |
  |---|---|---|
  | [T-60](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/38) | Shared types: one definition per type in `decomp/include/` | **done** |
  | [T-61](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/39) | Per-file data in the build: each C/C++ file gets its own `.rodata`, `.data` and `.bss` at the original addresses | **done** |
  | [T-62](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/41) | `float` constants (merged across files by the original linker), static constructors | **done** |
  | [T-63](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/43) | C++ COMDAT sections (`.gnu.linkonce`: out-of-line inline functions, templates, vtables) and data-only files | **done** |
  | [T-64](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/58) | Decompiling with a local LLM: proposal loop, mechanical audit, review ([`docs/LOCAL_LLM.md`](docs/LOCAL_LLM.md)) | **done** |
  | [T-65](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/62) | Local LLM output, in reviewed batches (never in a claimed block, nor in one whose package is open) | maintainer |

  **Libraries can enter the build now:** a LibTomCrypt object whose every function matches goes in as
  its original source (`decomp/src/lib/libtomcrypt/`); 15 are in. That is package T-08.

  Now that T-63 is done, game packages become **compilation units**: one block of `EBOOT_MAP.md` (whole files only),
  never a single function. Small blocks and milestone M1 (open libraries, system layer) come first.
  Same claim rules.

  **Decompilation packages** (`T-1NN` = block NN of `EBOOT_MAP.md`). The first batch is the smallest
  blocks; more open as these come back. Each takes partial pull requests (`Part of #N`):

  | ID | Package | Type |
  |---|---|---|
  | [T-129](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/49) | Block 29: `0x08A56F70`–`0x08A57420`, 1,200 B, 5 functions | open |
  | [T-134](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/50) | Block 34: `0x08A5CCB8`–`0x08A5D1CC`, 1,300 B, 4 functions | open |
  | [T-133](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/51) | Block 33: `0x08A5C60C`–`0x08A5CCB8`, 1,708 B, 6 functions | open |
  | [T-113](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/52) | Block 13: `0x089B1F60`–`0x089B2620`, 1,728 B, 12 functions | open |
  | [T-128](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/53) | Block 28: `0x08A56850`–`0x08A56F70`, 1,824 B, 6 functions | open |
  | [T-136](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/54) | Block 36: `0x08A97D30`–`0x08A98B30`, 3,584 B, 39 functions (last file already done) | open |
  | [T-131](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/55) | Block 31: `0x08A594B8`–`0x08A5A634`, 4,476 B, 16 functions | open |
  | [T-101](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/56) | Block 1: `0x08804040`–`0x088054A4`, 5,220 B, 42 functions | open |
