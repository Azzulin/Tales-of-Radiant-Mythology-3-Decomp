# CLAUDE.md: instructions for AI agents working on this repository

This file is read automatically by Claude Code; `AGENTS.md` points other agents here. It is enough to
continue the work on a new machine. Humans can follow it too.

## 1. Who you work for

- **The maintainer is Azzulin (Gabriel).** He writes in Portuguese: **answer him in Brazilian
  Portuguese.**
- **Two languages in the repo (decision D6).**
  - Internal documents are Portuguese: `00_READ_FIRST.md`, `SURVEY.md`, `ACTION_PLAN.md`,
    `ORGANIZATION.md`, `docs/FINDINGS.md`, tool comments and tool flags (`--aplicar`, `--verificar`).
  - Coordination documents are English: `README.md`, `CONTRIBUTING.md`, `WORK_PACKAGES.md`,
    `CONVENTIONS.md`, `EBOOT_MAP.md`, `decomp/README.md`, issues, PRs.
- **Maintainer vs. contributor.**
  - When you work **for the maintainer**, you may take *maintainer-only* packages and use his admin
    bypass on `main` (section 6).
  - When you work **for a contributor**, take only an *open* package that you claimed
    (`CONTRIBUTING.md`), and never push to `main`.

## 2. The project in five lines

- **What:** a matching decompilation of *Tales of the World: Radiant Mythology 3*
  (PSP, `NPJH50353`). Bring-your-own-disc: no game data is ever in git.
- **Where it stands:** phases 1 and 2 are done.
  - `EBOOT_MAP.md` maps every byte of `.text`.
  - The EBOOT builds from assembly, byte-identical to the original (milestone M0).
- **Phase 3 has started:** C/C++ goes into that same build, and it must stay identical.
- **Compiler:** Sony psp-gcc 1.7.1 (GCC 3.3.3).
  - The game's C++ is built with `-O2 -G0 -fno-exceptions -fno-rtti -ffunction-sections` (P-102, P-108).
  - Third-party C is built with `-O3 -G0` (P-101).
- **Translation:** there is a fan translation project in a sibling folder. It is frozen and enters
  only at the very end, as text (D4, D12).

## 3. Rules you must not break

1. **No game data in git:** no ISO, EBOOT, PRX, `base/`, `decomp/asm|assets|build`, Ghidra project
   files, or extracted data. `.gitignore` covers them; check `git status` before every commit anyway.
2. **The only reference is the Japanese original:**
   - `base/EBOOT.elf`, SHA-256 `d87163b520360cf1741fdd277f2bb3756f1bd1af4a0ca50f9fd35f1310a2462f`;
   - built from the ISO (MD5 `5D63D1652B851E005D27FE42DB7D6241`) and the PPSSPP dump
     `EBOOT_dec_LIMPO.bin` (SHA-256 `59ada394…`).

   Never use a translated `enNN` build for anything (D12).
3. **The build stays identical.** Every change must keep `ninja -C decomp` ending in
   `OK: build/EBOOT.elf é idêntico ao original`. Code enters the build only when it matches.
4. **Findings go to `docs/FINDINGS.md`.** In a PR the entry is titled `P-NOVO`; the number is given on
   `main` after the merge. **The next number is P-109.** Record a discovery in the same PR that makes it.
5. **New tools go in `tools/`.** They are stdlib Python or bash, with Portuguese comments. A tool that
   writes files does a dry run unless given `--aplicar`.
6. **Don't hand-edit generated files.** Regenerate them with their tool:

   | File | Tool |
   |---|---|
   | `decomp/rm3.yaml` | `tools/splat_config.py`, run by `decomp/configure.py` |
   | the `UNIT_MAP` section of `EBOOT_MAP.md`, `symbols/units.csv` | `tools/unit_map.py --aplicar` |
   | `symbols/eboot.csv` | `tools/eboot_labels.py` |
   | README progress section, `progress/*` | `tools/progress.py --registrar` |
7. **Ask before anything outward-facing that the maintainer hasn't asked for:** a public announcement,
   a release, or changing visibility.

## 4. First time on a new machine

Needed:
- Windows 10/11 with WSL2 (Ubuntu with `binutils-mipsel-linux-gnu` **2.41 or newer**; Ubuntu 26.04 has
  2.45), or native Linux x86-64;
- `git`;
- `gh`, logged in;
- on Windows, Python 3 as `py -3`.

1. **Clone** to a path without spaces (decomp tools break on spaces):
   `git clone https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp.git rm3-decomp`.
   On the maintainer's machine it lives at
   `D:\Decomp\Tales_of_the_World_Radiant_Mythology_3_JPN_PSP-Caravan\rm3-decomp`.
2. **Linux toolchain** (WSL, from `rm3-decomp/`): `bash tools/setup_wsl.sh`.
   - It checks the system packages. If one is missing, it prints the `sudo apt install …` line for the
     user to run (suggest `! <command>`) and stops.
   - It then creates `~/rm3-venv` with the pinned `decomp/requirements.txt`, downloads the Sony
     compilers and `objdiff-cli` into `~/rm3-toolchain/` with SHA-256 checks, and tests everything.
3. **Game data.** Only the user can provide it: copy it from the old machine, or dump it again with
   PPSSPP (*Tools → Developer tools → Dump decrypted EBOOT.BIN*).
   - On the maintainer's old machine, the ISO is in
     `PROJETO CLAUDE RM 3/Tales_of_the_World_Radiant_Mythology_3_JPN_PSP-Caravan.iso` and the dump is
     in `PROJETO CLAUDE RM 3/RM3/eboot/EBOOT_dec_LIMPO.bin`.
   - Then build `base/`: `py -3 -X utf8 tools/prepare_base.py --iso <iso> --eboot-dump <dump> --aplicar`
     (or `python3` in WSL). It must report every file as checked (`base/ conferida: … ok, 0 divergentes`).
4. **Build:** `python3 decomp/configure.py && ninja -C decomp` in WSL, about 1 minute. Expected:
   `OK: build/EBOOT.elf é idêntico ao original`. Rerunning `setup_wsl.sh` now also runs this build.
5. **GitHub:** `gh auth login`, then `gh auth refresh -h github.com -s project`. The project board
   needs the `project` scope.
6. **Ghidra (optional)**, for reverse engineering:
   `powershell -ExecutionPolicy Bypass -File tools\setup_windows.ps1 -Destino <folder>`.
   - It gets JDK 25 (Temurin 25.0.5.1+2), Ghidra 12.2 and ghidra-allegrex v21.6, all pinned.
   - Then import the EBOOT and apply the labels with the commands in `00_READ_FIRST.md`
     ("Do zero"). The Ghidra project (`ghidra/RM3.gpr`) is local and not in git.

## 5. Where to look

| Need | File |
|---|---|
| Orientation, maintainer environment, old→new file names | `00_READ_FIRST.md` (pt) |
| Measured facts about the binary | `SURVEY.md` (pt) |
| Phases, decisions D1–D12, **next steps (section 6)** | `ACTION_PLAN.md` (pt) |
| How work is organized: packages, claims, roles | `ORGANIZATION.md` (pt), `WORK_PACKAGES.md` (en) |
| Every finding with evidence (P-98 onward) | `docs/FINDINGS.md` (pt) |
| Which source file each part of `.text` comes from | `EBOOT_MAP.md`, `symbols/units.csv` |
| Build, and **how to decompile a function** | `decomp/README.md` |
| Decompiling with a local LLM (`tools/llm_decomp.py`), and **how Claude audits its candidates** | `docs/LOCAL_LLM.md` (pt) |
| Naming, types, file names, PRs | `CONVENTIONS.md` |
| Contributor setup and rules | `CONTRIBUTING.md` |

## 6. How work is organized on GitHub

- **Packages.** Each package `T-NN` is an issue; `WORK_PACKAGES.md` links them all. The assignee is the
  lock.
- **Project board:** <https://github.com/users/Azzulin/projects/1>, field "Status". Its automation
  does not move cards, so move them yourself:

  ```
  gh api graphql -f query='mutation{ updateProjectV2ItemFieldValue(input:{projectId:"PVT_kwHOB4vcWM4BveqM",
    itemId:"<item>", fieldId:"PVTSSF_lAHOB4vcWM4BveqMzhtetvM", value:{singleSelectOptionId:"<option>"}}){ projectV2Item{ id } } }'
  ```

  Status options: Open `1fb54047` · Claimed `d4518cbb` · In review `39687cf1` · Blocked `6d593eb8`
  · Maintainer only `c8f062c2` · Done `803591e2`. To find an issue's item id, query
  `user(login:"Azzulin"){projectV2(number:1){items(first:100){nodes{id content{... on Issue{number}}}}}}`.
  A new issue needs `addProjectV2ItemById` first.

**Lifecycle of a package**, which is how every package so far was done:
1. **Start:** self-assign the issue (yes, the maintainer too) and move the card to Claimed. Comment
   "Started on branch `<branch>`" with the approach. Create the branch, named with the package
   (`t63-comdat`).
2. **Work.** Keep `ninja -C decomp` at `OK`, and record findings as `P-NOVO`.
3. **Finish:**
   - Run `py -3 -X utf8 tools/progress.py --registrar` and the CI checks (`py -3 -X utf8 -m py_compile
     tools/*.py decomp/*.py`, `tools/manual_names.py --verificar`, `tools/check_types.py`, `tools/progress.py --verificar`).
   - Commit, ending the message with the attribution trailer your environment asks for (so far
     `Co-Authored-By: Claude … <noreply@anthropic.com>`).
   - Open a PR with `Closes #N`, using the body sections of `.github/PULL_REQUEST_TEMPLATE.md`
     (Package / What this changes / How it was verified / Checklist).
4. **Merge.** Wait for CI (`gh run list --branch <b>`), then `gh pr merge <N> --squash --delete-branch`.
5. **After the merge,** on `main`: number the `P-NOVO` and its references in a docs-only commit. Docs-only
   commits can go straight to `main` through the admin bypass; code and symbols always go through a PR.
   Then move the card to Done and update:
   - `ACTION_PLAN.md`: checkbox, status, next steps;
   - `WORK_PACKAGES.md`: the package becomes **done**;
   - the README "What we know" table, if it changed.
6. **New work** becomes a new issue (`package` and `status: …` labels, a milestone, the board) and a row
   in `WORK_PACKAGES.md`. Don't leave work only in chat.

## 7. Traps that already cost time

- **Python on Windows** is `py -3 -X utf8`. `python` is the Microsoft Store stub.
- **Sony's compilers are 32-bit.** They fail with `EOVERFLOW` on any file under `/mnt/*`, on stdin, and
  when stdout points to Windows. `tools/psp_cc.sh` compiles a copy in a Linux temp folder; use it, and
  never call the compiler on repo paths directly.
- **The assembler matters.**
  - Compiled C/C++ goes through Sony's assembler (binutils 2.14).
  - `splat`'s assembly goes through binutils 2.45 with `-march=allegrex -mabi=32`. VFPU instructions
    become `.word` (`tools/asm_fixes.py`).
- **Run `splat` through `tools/splat_psp.py`**, not `python -m splat`. It sets a `spimdisasm` alignment
  option the PSP needs.
- **Ghidra headless** can't open the project while the GUI has it open (lock file).
- **The tool safety check** blocks `rm -rf` on project folders inside chained commands. Delete
  generated folders in a separate, simple command, or ask the user.
- **COMDAT copies** (P-108): `ld` places a section the linker script names even without `SHF_ALLOC`, and
  objdiff pairs `.text.*` but not `.gnu.linkonce.t.*`. That is why `tools/elf_comdat.py` renames both
  the kept and the dropped copies.
- **GCC 3.3 lessons** (`docs/FINDINGS.md` P-102 to P-108):
  - constructors match as an initializer list in declaration order;
  - every constructor is emitted twice (C2, then C1);
  - a vtable's `_ZTV` symbol is 8 bytes before the first slot;
  - one non-constant member makes a whole aggregate initialize at startup (in `.bss`);
  - with `float`, the scheduler moves the last store into the delay slot;
  - an implicit constructor is not inlined into the static initializer: write `Class() {}`;
  - write the virtual destructor (`virtual ~Class() {}`) to get D1 before D0, as in the original.

## 8. Where things stand: update this section at the end of every session

**As of 14/12/2026**

- **Phase:** 3. M0 reached.
- **In the build:** 88 functions in C/C++ in 63 files:
  - 73 game functions in 47 files in `decomp/src/unknown/`, including out-of-line inline functions
    (COMDAT copies, `08A98A2C.cpp`), 5 of the 7 of block 29 (T-129), and 41 written by the local LLM
    loop (T-64, then T-65's first batch);
  - 15 whole LibTomCrypt objects in `decomp/src/lib/libtomcrypt/`, the library's own source, plus one
    data-only file (`misc/crypt/crypt_cipher_descriptor.c`).
- **objdiff:** 88/88. Findings go up to P-110.
- **Done:** T-01, T-03, T-50, T-51, T-52, T-53, T-60, T-61, T-62, T-63, T-64. In progress: T-129
  (maintainer, 5 of 7 functions).
- **Types:** one header per type in `decomp/include/unknown/`, `RM3_OFFSET` checks, `tools/check_types.py`
  in CI (T-60, CONVENTIONS.md "Types").
- **Not supported yet:** `COMMON` symbols (a C global without an initializer, such as LibTomCrypt's
  `ltc_mp`). Configure stops with a message.

**Local LLM (T-64, done 14/12/2026, #58).** The maintainer wants a local model to do the bulk of the
decompilation, with Claude as auditor: don't decompile function by function with Claude unless it is a
near miss from the loop.
- **Where things are.** Tools: `tools/llm_decomp.py`, `tools/llm_prompt.md`, `tools/llm_audit.py`. The
  process, the measurements and the review checklist: `docs/LOCAL_LLM.md`.
- **Measured.** With `qwen3-coder:30b` on the CPU, prompt v2 matched 6 of 15 functions in 31 min.
- **The machine.** It is CPU-only, and `.wslconfig` gives WSL 24 GB.
- **What the queue leaves out.** The 1,081 multiple-inheritance thunks (P-110), and blocks someone else
  has claimed (`--sem-blocos`).
- **First queue run** (14/12/2026, on the maintainer's machine). It took the 300 smallest functions, all
  of 8 B. All 300 matched, in about 1.5 h. The candidates are in the git-ignored `experiments/llm/`.
- **What went in.** T-65 (#62) brings them into the build in reviewed batches:
  - batch 1 has the 39 that need nothing outside their own file (`tools/llm_integrate.py`);
  - 223 accessors wait for their classes, by the maintainer's decision (`docs/LOCAL_LLM.md` section 6);
  - 36 more are pointed to from data, probably vtable slots, and wait for their classes too.
- **Next run.** Continue the queue past the 300 already tried; the loop skips them by itself.

**Next, in order:**
1. **Decompilation packages** (`T-1NN` = block NN of `EBOOT_MAP.md`). The first batch is open: the 8
   smallest blocks (T-101, T-113, T-128, T-129, T-131, T-133, T-134, T-136; issues #49 to #56), listed
   in `WORK_PACKAGES.md`. Not yet on the board (token scope) nor announced in Discussions (only if the
   maintainer agrees). Open the next batch as these come back, the same way; block 3 (1.3 MB) needs
   splitting into ranges first.
2. **The maintainer works a block too,** to check the packages are doable as written.
3. **Open packages that anyone can take:**
   - T-08: bring each further LibTomCrypt object that matches entirely into the build
     (`decomp/src/lib/libtomcrypt/README.md`). Data-only objects can enter now with an anchor row;
   - T-02 (`ext`/`ins`), T-04 (the 153 `battle_prx`), T-06/T-07 (name dictionaries), T-40 to T-43
     (tooling);
   - T-11 (labels from the translation project) is maintainer-only.

**Open clues:**
- the global at `0x08D83028`, at the end of block 32, is not a plain aggregate initializer (P-107);
- `jtbl_08D33868` in `symbol_addrs.txt` is really the vtable of `Unk08D33868` (slots at `0x08D33868`).
  `tools/unit_map.py` took it for a `switch` table because Ghidra had merged the COMDAT copies into
  `func_08A98A2C`. It is harmless: `splat` only warns.

**Waiting for the maintainer, by hand in the GitHub UI:**
- pin Discussion #29;
- set the board view to Board layout;
- check the board workflows;
- move T-60 (#38) and T-63 (#43) to Done on the board, and add issues #49 to #56 to it (Open). The `gh` token on the Downloads machine has no `project` scope:
  run `gh auth refresh -h github.com -s project` there.

**Locally:** `experiments/cpp_flags/try/` can be deleted.
