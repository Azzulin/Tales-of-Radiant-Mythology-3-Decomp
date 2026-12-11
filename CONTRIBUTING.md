# Contributing

Thanks for wanting to help decompile *Tales of the World: Radiant Mythology 3*. This page explains
the rules, how to set up, what you can work on right now, and how to send your work.

Internal documents (`LEVANTAMENTO.md`, `PLANO_DE_ACAO.md`, `docs/DESCOBERTAS.md`, tool output) are in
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
   [`docs/DESCOBERTAS.md`](docs/DESCOBERTAS.md) as a new `P-NN` entry, in the same pull request, with
   how it was verified and how to reproduce it.
5. **Licence.** Everything in this repository is released under the [MIT licence](LICENSE); by
   sending a pull request you agree your contribution is released under it too. The game itself
   stays © Bandai Namco, which is why rule 1 exists.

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
python3 ferramentas/base_prepara.py --iso <game.iso> --eboot-dump <dump> --aplicar
python3 ferramentas/base_prepara.py --iso <game.iso> --eboot-dump <dump>   # re-check later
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
    -postScript Rm3AplicaRotulos.java simbolos/eboot.csv -postScript Rm3Relatorio.java
```

The report should show about 18,255 functions and 1,067 or more verified names. Open the project in
the GUI with `ghidraRun`.

### 3. Linux toolchain (for compiling and matching)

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
| `psp-gcc-1.3.1.tar.gz` (Sony; **its assembler is used for everything**) | same | `788b6d2c0ed920da6b1e5a350d23dd7ea05820526e23f9b5b967b3b238ea2e2e` |
| `psp-gcc-4.0.4a.tar.xz` (comparison only; C only) | [tge-was-taken/psp-gcc-4.0.4a v4.0.4b](https://github.com/tge-was-taken/psp-gcc-4.0.4a/releases/tag/v4.0.4b) | `6603e3240ec2bdc1c613543b63a70c8cd17bb7c4bcce81850b13a3f5cda56520` |
| `objdiff-cli-linux-x86_64` | [encounter/objdiff v3.8.3](https://github.com/encounter/objdiff/releases/tag/v3.8.3) | `e823ae932a56c68dcd86b68d12f2268c953e0c027402162c8a6dfa6a00d65008` |

Extract each `psp-gcc-<v>` into `~/rm3-toolchain/psp-gcc-<v>/`, and install objdiff as
`~/rm3-toolchain/bin/objdiff-cli`. `experimentos/compilador/compiladores.sh` sets up the rest.

Known traps (details in `docs/DESCOBERTAS.md`, P-101):

- The `as` inside the decomp.me 1.7.1 package is an **empty file**. Use the 1.3.1 assembler
  (binutils 2.14 + Allegrex/VFPU), as `compiladores.sh` does.
- The Sony compilers are **32-bit**: they need `libc6-i386`, and they fail on Windows drives mounted
  in WSL (`/mnt/c`, `/mnt/d`: "Value too large for defined data type"). The scripts copy sources to
  the Linux disk before compiling; do the same in your own experiments.

Check the setup by reproducing the first match:

```
bash experimentos/compilador/testa_compiladores.sh experimentos/compilador/ltc src/misc/zeromem.c \
    zeromem 0x08AB85C4 112
```

`sony-1.7.1 -O3` must print `IGUAL` (identical).

## What you can work on now

We are in **phase 1** (mapping the binary). Good first tasks, from easiest to hardest:

1. **Name functions in Ghidra.** Pick an area (a menu, a file format, the text engine around the
   `sceFont*` imports, a subsystem reachable from a known string), understand what functions do, and
   rename them. Then share the names (see below). Names with evidence (a string, a call from a named
   function, the PPSSPP debugger) are the most useful.
2. **Identify more library code.** The game links Sony SDK libraries and TomsFastMath that are not
   matched yet. A prebuilt library or a public source that matches byte-for-byte gives names for free:
   use `experimentos/compilador/casa_biblioteca.sh` / `casa_libs_sony.sh` as models.
3. **Find the compiler flags of the game's own C++.** Decompile a few small game functions (with
   Ghidra or `m2c`) into C++, and compile them with `psp-g++` 1.7.1 at `-O2`/`-O3`/`-Os` until one
   matches (`ferramentas/compara_funcao.py`). The first one that matches is a big step.
4. **The `ext`/`ins` problem.** The original compiler emits Allegrex `ext`/`ins` where GCC 3.3.3 does
   not (1.6% of game functions). Finding a newer Sony psp-gcc, or patching 3.3.3 to emit them, unblocks
   those functions.
5. **Battle modules.** Import the 153 `battle_prx` modules into Ghidra and link their imports to the
   EBOOT exports (`EXP_ALFASYSTEM`).

Before starting anything larger than an afternoon, **open a "Claim" issue** so two people don't do the
same work.

When phase 2 starts (a build that reassembles the EBOOT byte-for-byte), the main task becomes
decompiling functions one by one, checked with objdiff. This file will be updated then.

## Sharing names from Ghidra

The Ghidra project is local, so names travel through `simbolos/nomes_manuais.csv`:

1. Rename functions in Ghidra (they become *user-defined* names). C++ methods can be written
   `Class::method`.
2. Export them: Script Manager → `RM3` → **`Rm3ExportaNomes`**, or headless
   `-postScript Rm3ExportaNomes.java my_names.csv`.
3. Merge them:
   ```
   python3 ferramentas/nomes_manuais.py --importar my_names.csv
   ```
   A different name already at the same address is a **conflict**: the existing name stays and the
   conflict is listed. Discuss it in the pull request.
4. Regenerate labels and progress, and commit the changed files:
   ```
   python3 ferramentas/rotulos_eboot.py
   python3 ferramentas/progresso.py --registrar
   ```
5. Others get your names with `git pull` and the `Rm3AplicaRotulos` command from the setup.

Naming conventions:

- English, descriptive. Keep library names exactly as the library has them.
- For game classes, follow the original style seen in the binary when known (`cStMBModel`,
  `FontCache`, files under `src/sys/...`, `src/tow/...`).
- Only commit names you are reasonably sure of; put doubts in the pull request description.
- A manual name never replaces a verified one (Sony import, libc SHA-1, byte-identical match):
  `rotulos_eboot.py` warns and keeps the verified name.

## Pull requests

1. Create a branch from `main`, keep the change focused, and open a pull request using the template.
2. Before pushing, run:
   ```
   python3 ferramentas/nomes_manuais.py --verificar
   python3 ferramentas/progresso.py --verificar
   ```
   CI runs the same checks and fails if the progress section or the names file is out of date.
3. If your change moves a number (names, matches), run `ferramentas/progresso.py --registrar` and
   commit the result, so the history shows it.
4. New tools go in `ferramentas/` (Python 3, standard library only; anything that writes files is a
   dry run unless given an explicit flag). New Ghidra scripts go in `ghidra/scripts/`.
5. Findings go in `docs/DESCOBERTAS.md` (next `P-NN`), with how they were verified.

## How progress is measured

`ferramentas/progresso.py` reads only versioned files: the Ghidra function list
(`simbolos/funcoes_ghidra.csv`), the labels (`simbolos/eboot.csv`), the library match results
(`experimentos/compilador/resultados/`), the list of decompiled game functions
(`progresso/decompiladas.csv`, from phase 2 on), and the checkboxes in `PLANO_DE_ACAO.md`. It writes
the README section, the badges, `progresso/progresso.json`, and (with `--registrar`) a dated line in
`progresso/historico.csv`. Nothing about the game itself is needed, which is why CI can run it.

When you change the Ghidra function list (new functions, fixed boundaries), re-export it:
`-postScript Rm3ExportaFuncoes.java simbolos/funcoes_ghidra.csv`.
