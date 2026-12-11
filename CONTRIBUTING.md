# Contributing

Thanks for wanting to help decompile *Tales of the World: Radiant Mythology 3*. This page explains
the rules, how to set up, what you can work on right now, and how to send your work.

Internal documents (`SURVEY.md`, `ACTION_PLAN.md`, `docs/FINDINGS.md`, tool output) are in
Portuguese, the maintainer's language. Issues, pull requests, commit messages and notes are welcome in
**English or Portuguese**.

## Ground rules

1. **Never commit game data.** No ISO, no `EBOOT.BIN` or dump, no `.prx`, no files extracted from the
   game, no assembly or data generated from it (splat output stays local), no Ghidra project files
   (`ghidra/RM3.gpr`, `ghidra/RM3.rep/`). `.gitignore` blocks the usual paths; you are still
   responsible for what you add. Symbol data (addresses, sizes, names) is fine.
2. **Bring your own disc.** Everyone works from their own copy of the game. Don't share dumps.
3. **Byte-identical or it doesn't count.** A function is "decompiled" only when its source compiles to
   exactly the original bytes with the project's compiler. Non-matching attempts are welcome in pull
   requests, but they are labelled as such and don't move the progress numbers.
4. **Write down how you know.** A finding (a format, an address, a compiler behaviour) goes into
   [`docs/FINDINGS.md`](docs/FINDINGS.md) as a new `P-NN` entry, in the same pull request, with
   how it was verified and how to reproduce it.
5. **Licence.** Everything in this repository is released under the [MIT licence](LICENSE); by
   sending a pull request you agree your contribution is released under it too. The game itself
   stays © Bandai Namco, which is why rule 1 exists.
6. **Claim before you start.** Work is split into packages listed in [`WORK_PACKAGES.md`](WORK_PACKAGES.md).
   Comment on a package's issue and wait to be assigned; the assignee is the lock. Small things (up to
   20 names outside claimed packages, documentation fixes) need no claim.

## Setup

Tested on Windows 11 + WSL2 (Ubuntu 26.04). Plain Linux works the same, without the WSL parts.

### 1. Game files

| What | How | Check |
|---|---|---|
| Japanese UMD image, `NPJH50353` | your own dump | MD5 `5D63D1652B851E005D27FE42DB7D6241` |
| Decrypted `EBOOT.BIN` | PPSSPP: *Settings → Tools → Developer tools → "Dump decrypted EBOOT.BIN on game boot"*, boot the game once; the file appears in `memstick/PSP/SYSTEM/DUMP/` | SHA-256 `59ada394a8e25894a1d44c1a62236c715e9f5ee4bea02513fc4f9e58ea94fb2a`, 5,863,040 bytes |

Then build `base/` (read-only on your files; refuses anything with the wrong hash, including patched
or translated ISOs):

```
python3 tools/prepare_base.py --iso <game.iso> --eboot-dump <dump> --aplicar
python3 tools/prepare_base.py --iso <game.iso> --eboot-dump <dump>   # re-check later
```

On Windows, use `py -X utf8` instead of `python3`.

### 2. Ghidra

| Download | SHA-256 |
|---|---|
| [Ghidra 12.2](https://github.com/NationalSecurityAgency/ghidra/releases/tag/Ghidra_12.2_build) `ghidra_12.2_PUBLIC_20261016.zip` | `2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67` |
| [ghidra-allegrex v21.6](https://github.com/kotcrab/ghidra-allegrex/releases/tag/v21.6) `ghidra_12.2_PUBLIC_20261031_ghidra-allegrex.zip` | `926e3fce9e64e213c9aab0d4f1c91dfd0872609ace5419c996e6d031e587e13a` |
| JDK 25 (Ghidra 12.2 requires it), e.g. [Temurin](https://adoptium.net/temurin/releases) `OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip` | `849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b` |

Unzip Ghidra, unzip the extension into `Ghidra/Extensions/`, and point
`support/launch.properties` → `JAVA_HOME_OVERRIDE=` at the JDK if it isn't your system Java. Then
create the project and apply the shared labels (`G` = your `support/analyzeHeadless` script):

```
G ghidra RM3 -import base/EBOOT.elf
G ghidra RM3 -process EBOOT.elf -noanalysis -scriptPath ghidra/scripts \
    -postScript Rm3ApplyLabels.java symbols/eboot.csv -postScript Rm3Report.java
```

The report should show about 18,255 functions in total (import stubs included; the README's
*Progress* counts only `.text`) and 1,067 or more verified names. Open the project in
the GUI with `ghidraRun`.

### 3. Linux toolchain (for compiling and matching)

One command does all of this section, with pinned versions and SHA-256 checks, and tests the result:

```
bash tools/setup_wsl.sh
```

What it does, if you prefer to do it by hand:

```
sudo apt update
sudo apt install -y build-essential ninja-build binutils-mipsel-linux-gnu libc6-i386 lib32stdc++6
python3 -m venv ~/rm3-venv
~/rm3-venv/bin/pip install "splat64[mips]" spimdisasm rabbitizer "git+https://github.com/matt-kempster/m2c.git"
```

Compilers and objdiff go in `~/rm3-toolchain/` (the scripts expect this path):

| File | From | SHA-256 |
|---|---|---|
| `psp-gcc-1.7.1.tar.gz` (Sony, GCC 3.3.3, **the reference compiler**) | [decomp.me compilers](https://github.com/decompme/compilers/releases/tag/compilers) | `55d4267b1d74855157501d5fd61ed31b68d961a737306b5831b582a2d58f3484` |
| `psp-gcc-1.3.1.tar.gz` (Sony; **its assembler is used by the compiler scripts**; the EBOOT build in `decomp/` uses `binutils-mipsel-linux-gnu`) | same | `788b6d2c0ed920da6b1e5a350d23dd7ea05820526e23f9b5b967b3b238ea2e2e` |
| `psp-gcc-4.0.4a.tar.xz` (comparison only; C only) | [tge-was-taken/psp-gcc-4.0.4a v4.0.4b](https://github.com/tge-was-taken/psp-gcc-4.0.4a/releases/tag/v4.0.4b) | `6603e3240ec2bdc1c613543b63a70c8cd17bb7c4bcce81850b13a3f5cda56520` |
| `objdiff-cli-linux-x86_64` | [encounter/objdiff v3.8.3](https://github.com/encounter/objdiff/releases/tag/v3.8.3) | `e823ae932a56c68dcd86b68d12f2268c953e0c027402162c8a6dfa6a00d65008` |

Extract each `psp-gcc-<v>` into `~/rm3-toolchain/psp-gcc-<v>/`, and install objdiff as
`~/rm3-toolchain/bin/objdiff-cli`. `experiments/compiler/compilers.sh` sets up the rest.

Known traps (details in `docs/FINDINGS.md`, P-101):

- The `as` inside the decomp.me 1.7.1 package is an **empty file**. Use the 1.3.1 assembler
  (binutils 2.14 + Allegrex/VFPU), as `compilers.sh` does.
- The Sony compilers are **32-bit**: they need `libc6-i386`, and they fail on Windows drives mounted
  in WSL (`/mnt/c`, `/mnt/d`: "Value too large for defined data type"). The scripts copy sources to
  the Linux disk before compiling; do the same in your own experiments.

Check the setup by reproducing the first match:

```
bash experiments/compiler/test_compilers.sh experiments/compiler/ltc src/misc/zeromem.c \
    zeromem 0x08AB85C4 112
```

`sony-1.7.1 -O3` must print `IGUAL` (identical).

## What you can work on now

We are in **phase 1** (mapping the binary). **All available work is in [`WORK_PACKAGES.md`](WORK_PACKAGES.md)**,
split into packages with an ID, a scope and a definition of done; this page doesn't repeat the list.
Good places to start:

- **Naming an area of the game** (T-20 to T-31): pick an area by its anchor (an import, a source
  path), understand what its functions do, and name them following [`CONVENTIONS.md`](CONVENTIONS.md).
  Names with evidence (a string, a call from a named function, the PPSSPP debugger) are the most useful.
- **Free names from dictionaries and libraries** (T-06 to T-10): a prebuilt library or a public source
  that matches byte-for-byte gives names for free; `experiments/compiler/match_library.sh` and
  `match_sony_libs.sh` are the models.
- **Tooling and CI** (T-40, T-42, T-43): small, well defined, and they make everyone's work smoother.
- **Compiler research** (T-02 `ext`/`ins`; T-01, the flags of the game's C++, is done): the critical
  path. One owner; read the package issue first.
- **Evidence for the code map:** anything that puts two functions in the same source file, or in
  different ones (a shared string, a source path, a matched library function), lets
  [`EBOOT_MAP.md`](EBOOT_MAP.md) split the big blocks. Send it as a Finding.

**Phase 2 is done up to milestone M0:** `python3 decomp/configure.py && ninja -C decomp` builds the
EBOOT from assembly, byte-identical to the original ([`decomp/README.md`](decomp/README.md)). The `splat`
configuration is generated by `tools/splat_config.py` from `EBOOT_MAP.md`: please don't edit
`decomp/rm3.yaml` by hand or start a configuration of your own.

**Phase 3 (decompiling into the build) has started**: 42 functions are already C/C++ in the build
([`decomp/README.md`](decomp/README.md) explains the workflow). Library objects can enter now (T-08).
C++ COMDAT sections (inline functions, templates, vtables) and data-only files are supported (T-63), so
game decompilation packages open next: the work becomes decompiling whole compilation units, claimed
the same way.

### How to claim

Comment on the package's issue; the maintainer assigns you and sets `status: claimed`. A claim lasts 14
days, renewable with a progress comment; at most 2 packages per person. The full rules are in
[`WORK_PACKAGES.md`](WORK_PACKAGES.md#how-to-take-a-package). For work that isn't listed, open a **Propose work**
issue.

### Where to talk

- Questions, ideas, "is anyone looking at X?":
  [Discussions](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/discussions) (Q&A,
  Ideas). Maintainer announcements go there too.
- Issues are for work packages, findings ("Finding" form), tooling problems ("Tooling problem") and
  work proposals ("Propose work").

## Sharing names from Ghidra

The Ghidra project is local, so names travel through `symbols/manual_names.csv`:

1. Rename functions in Ghidra (they become *user-defined* names). C++ methods can be written
   `Class::method`.
2. Export them: Script Manager → `RM3` → **`Rm3ExportNames`**, or headless
   `-postScript Rm3ExportNames.java my_names.csv`.
3. Merge them:
   ```
   python3 tools/manual_names.py --importar my_names.csv
   ```
   A different name already at the same address is a **conflict**: the existing name stays and the
   conflict is listed. Discuss it in the pull request.
4. Regenerate labels and progress, and commit the changed files:
   ```
   python3 tools/eboot_labels.py
   python3 tools/progress.py --registrar
   ```
5. Others get your names with `git pull` and the `Rm3ApplyLabels` command from the setup.

Until packages T-40 and T-41 are done, every naming pull request regenerates the same generated files
(`symbols/eboot.csv`, the README progress section, badges, `progress/`), so two open pull requests
will conflict there. Don't resolve those conflicts by hand: merge `main` into your branch and run the two
commands of step 4 again.

Naming conventions (which name wins, library names, `Class::method`, `Area_VerbObject`, the list of
areas) are in [`CONVENTIONS.md`](CONVENTIONS.md).

## Pull requests

1. `main` is protected: every change arrives by pull request, the CI check must pass, and pull requests
   are **squash-merged**, so the title becomes the commit. Write it as the summary of the change, with
   the package first: `T-20: name 40 text-drawing functions`.
2. Branch from `main` with the package ID first (`t20-text-names`). One package per pull request; link
   its issue in the description (`Part of #NN`, or `Closes #NN` when it finishes the package). Use the
   template.
3. Before pushing, run:
   ```
   python3 tools/manual_names.py --verificar
   python3 tools/check_types.py
   python3 tools/progress.py --verificar
   ```
   CI runs the same checks and fails if the progress section or the names file is out of date, or if a
   type breaks the rules of `CONVENTIONS.md` ("Types").
4. If your change moves a number (names, matches), run `tools/progress.py --registrar` and
   commit the result, so the history shows it (until T-41 makes this automatic).
5. New tools go in `tools/` (Python 3, standard library only; anything that writes files is a
   dry run unless given an explicit flag). New Ghidra scripts go in `ghidra/scripts/`.
6. Findings go in `docs/FINDINGS.md` as a **`P-NOVO`** entry (format in
   [`CONVENTIONS.md`](CONVENTIONS.md#findings-docsfindingsmd)); the number is given after merging.

## How progress is measured

`tools/progress.py` reads only versioned files: the Ghidra function list
(`symbols/ghidra_functions.csv`), the labels (`symbols/eboot.csv`), the library match results
(`experiments/compiler/results/`), the list of decompiled game functions
(`progress/decompiled.csv`, from phase 2 on), and the checkboxes in `ACTION_PLAN.md`. It writes
the README section, the badges, `progress/progress.json`, and (with `--registrar`) a dated line in
`progress/history.csv`. Nothing about the game itself is needed, which is why CI can run it.

When you change the Ghidra function list (new functions, fixed boundaries), re-export it:
`-postScript Rm3ExportFunctions.java symbols/ghidra_functions.csv`.
