## What this changes

<!-- Names added, library matched, function decompiled, tool, documentation... Link the Claim issue if there is one. -->

## How it was verified

<!-- For matches: paste the `IGUAL` line from ferramentas/compara_funcao.py or casa_objeto.py.
     For names: the evidence (string, caller, debugger). -->

## Checklist

- [ ] No game data (ISO, EBOOT, PRX, extracted files, splat output, Ghidra project files)
- [ ] `python3 ferramentas/nomes_manuais.py --verificar` passes
- [ ] `python3 ferramentas/progresso.py --verificar` passes (if numbers moved: ran `--registrar` and committed the result)
- [ ] New findings recorded in `docs/DESCOBERTAS.md` (next `P-NN`, with how they were verified)
- [ ] Decompiled functions are byte-identical, or the PR says clearly that they are not
