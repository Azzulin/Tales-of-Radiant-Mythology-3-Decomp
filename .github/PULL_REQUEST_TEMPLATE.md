## Package

<!-- T-NN and its issue: "Part of #NN", or "Closes #NN" if this finishes the package.
     Small change without a package (up to 20 names, a documentation fix): say so. -->

## What this changes

<!-- Names added, library matched, function decompiled, tool, documentation... -->

## How it was verified

<!-- For matches: paste the `IGUAL` line from tools/compare_function.py or match_object.py.
     For names: the evidence (string, caller, debugger). -->

## Checklist

- [ ] The package is assigned to me (or this is a small change that needs no claim)
- [ ] No game data (ISO, EBOOT, PRX, extracted files, splat output, Ghidra project files)
- [ ] Names follow `CONVENTIONS.md`
- [ ] `python3 tools/manual_names.py --verificar` passes
- [ ] `python3 tools/check_types.py` passes (new types follow `CONVENTIONS.md`, "Types")
- [ ] `python3 tools/progress.py --verificar` passes (if numbers moved: ran `--registrar` and committed the result)
- [ ] New findings recorded in `docs/FINDINGS.md` as `P-NOVO` entries, with how they were verified
- [ ] Decompiled functions are byte-identical, or the PR says clearly that they are not (label `non-matching`)
