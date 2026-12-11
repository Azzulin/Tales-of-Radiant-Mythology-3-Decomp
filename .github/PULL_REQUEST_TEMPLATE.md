## Package

<!-- T-NN and its issue: "Part of #NN", or "Closes #NN" if this finishes the package.
     Small change without a package (up to 20 names, a documentation fix): say so. -->

## What this changes

<!-- Names added, library matched, function decompiled, tool, documentation... -->

## How it was verified

<!-- For matches: paste the `IGUAL` line from ferramentas/compara_funcao.py or casa_objeto.py.
     For names: the evidence (string, caller, debugger). -->

## Checklist

- [ ] The package is assigned to me (or this is a small change that needs no claim)
- [ ] No game data (ISO, EBOOT, PRX, extracted files, splat output, Ghidra project files)
- [ ] Names follow `CONVENTIONS.md`
- [ ] `python3 ferramentas/nomes_manuais.py --verificar` passes
- [ ] `python3 ferramentas/progresso.py --verificar` passes (if numbers moved: ran `--registrar` and committed the result)
- [ ] New findings recorded in `docs/DESCOBERTAS.md` as `P-NOVO` entries, with how they were verified
- [ ] Decompiled functions are byte-identical, or the PR says clearly that they are not (label `non-matching`)
