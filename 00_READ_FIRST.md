# rm3-decomp — decompilação do RM3 (NPJH50353)

Projeto **separado** do projeto de tradução, com **repositório próprio e público** (criado privado em
11/12/2026 e aberto no mesmo dia, licença MIT). Ordem decidida pelo mantenedor: **primeiro o jogo
decompilado, a tradução por último.**

| Pasta | O que é | Gera release? |
|---|---|---|
| `../PROJETO CLAUDE RM 3/` | a tradução: formatos e lotes. Daqui a decomp aproveita **só o texto traduzido**, no fim (Fase 5); a `en35` e a receita `iso_receita.py` não são usadas (D12) | gerou a `en35`, que continua publicada; parado |
| `rm3-decomp/` (esta) | engenharia reversa do código: Ghidra, decomp *matching*, port; a tradução entra no fim | ainda não |

O nome desta pasta **não tem espaço de propósito**: o toolchain de decomp (splat, make/ninja,
psp-gcc no WSL) quebra com espaço no caminho.

## Ordem de leitura

1. `SURVEY.md`: o que foi medido no EBOOT, nos módulos de batalha e na tradução existente.
2. `ACTION_PLAN.md`: as fases, as decisões pendentes e o que fazer agora.
3. `ORGANIZATION.md`: como o trabalho é dividido em pacotes, reservado e integrado sem trabalho em
   dobro (gestão; levantamento e plano de ação de 11/12/2026).
4. `docs/FINDINGS.md`: o log de descobertas da decomp (P-98 em diante). Os formatos de dados e o
   que veio antes (P-01 a P-97) estão em `../PROJETO CLAUDE RM 3/RM3/PADROES_DESCOBERTOS.md`.
5. Para quem chega de fora: `README.md` (em inglês, com o progresso) e `CONTRIBUTING.md` (regras,
   instalação, tarefas abertas, como mandar trabalho).

## Regras

- O binário de referência é **`EBOOT_dec_LIMPO.bin`** (SHA-256 `59ada394…`) e a ISO original
  (MD5 `5D63D165…`). **Nunca** um `EBOOT_dec_enNN.bin` nem uma ISO `enNN`,
  nem mesmo como referência para a tradução (D12).
- **Nenhum dado do jogo entra no git** (ISO, EBOOT, PRX, asm/dados extraídos). O `.gitignore` daqui
  bloqueia isso; o repositório público da tradução ignora esta pasta inteira.
- Ferramenta nova nasce em `tools/`. Descoberta nova vai para `docs/FINDINGS.md` no mesmo
  PR, como `P-NOVO`; o número é dado depois do merge.
- Número que mudou (nomes, casamentos) → `py -X utf8 tools/progress.py --registrar` e commit
  do resultado. O CI confere. Muda quando o T-40/T-41 entrarem: aí os arquivos gerados passam a
  ser feitos pelo *workflow* do `main` (`ORGANIZATION.md` §2.5).
- Trabalho é por pacote (`WORK_PACKAGES.md`). O mantenedor também se atribui na issue antes de começar um
  pacote aberto; símbolos e código entram por PR (D10).
- Python: `py -X utf8 <script>` (o `python` do PATH é o atalho da Microsoft Store).

## Ambiente do mantenedor (portátil, fora do repositório)

**Máquina nova:** siga o `CLAUDE.md` §4 (vale para pessoas e agentes). Em resumo: `bash tools/setup_wsl.sh`
no WSL (venv com versões fixas, compiladores da Sony e objdiff conferidos por SHA-256, teste do build) e,
se quiser o Ghidra, `powershell -ExecutionPolicy Bypass -File tools\setup_windows.ps1 -Destino <pasta>`.

Quem contribui segue o `CONTRIBUTING.md`; os caminhos abaixo são os da máquina do mantenedor.

`D:\Decomp\toolchain\`: `jdk-25.0.5.1+2`, `ghidra_12.2_PUBLIC` (com `ghidra-allegrex` v21.6 em
`Ghidra/Extensions/` e `support/launch.properties` apontando para o JDK 25). Nada instalado no sistema.
Os zips originais e os hashes conferidos ficam em `toolchain\_downloads\`.

No **WSL (Ubuntu)**: `binutils-mipsel-linux-gnu` 2.45 e `ninja` (o build da Fase 2), `~/rm3-venv` (splat,
spimdisasm, rabbitizer, m2c) e `~/rm3-toolchain/`
(`bin/objdiff-cli`, `psp-gcc-1.3.1`, `psp-gcc-1.7.1`, `psp-gcc-4.0.4a`, downloads e hashes em
`_downloads/`). Pacotes que precisam de `sudo`: ver ACTION_PLAN 0.3.

## Do zero (na máquina do mantenedor)

```
py -X utf8 tools/prepare_base.py --iso <ISO original> --eboot-dump <EBOOT_dec_LIMPO.bin> --aplicar
py -X utf8 tools/eboot_survey.py base/EBOOT.elf
py -X utf8 tools/nids_ppsspp.py          # só se for trocar a versão do PPSSPP; o CSV já vem no repo
py -X utf8 tools/eboot_labels.py        # gera symbols/eboot.csv

set G=D:\Decomp\toolchain\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat
%G% ghidra RM3 -import base\EBOOT.elf
%G% ghidra RM3 -process EBOOT.elf -noanalysis -scriptPath ghidra\scripts ^
    -postScript Rm3ApplyLabels.java symbols\eboot.csv -postScript Rm3Report.java
```

Para abrir na interface: `D:\Decomp\toolchain\ghidra_12.2_PUBLIC\ghidraRun.bat` → abrir o projeto
`ghidra\RM3.gpr`.

`base/EBOOT.elf` tem SHA-256 `d87163b520360cf1741fdd277f2bb3756f1bd1af4a0ca50f9fd35f1310a2462f`:
é o alvo do build da Fase 2.

## Estrutura (o que existe e o que o plano vai criar)

```
rm3-decomp/
  00_READ_FIRST.md       este arquivo
  CLAUDE.md, AGENTS.md   (inglês) instruções para agentes: máquina nova, regras, fluxo no GitHub, onde parou
  SURVEY.md              fatos medidos
  ACTION_PLAN.md         fases e decisões
  ORGANIZATION.md        gestão: pacotes de trabalho, reservas, papéis, fonte única de cada assunto
  WORK_PACKAGES.md       (inglês) o catálogo de pacotes T-NN e como reservar
  CONVENTIONS.md         (inglês) nomes, tipos, P-NOVO, branches e PRs
  EBOOT_MAP.md           (inglês) de que arquivo-fonte vem cada parte do .text (T-03); a seção do
                         meio é gerada por tools/unit_map.py --aplicar
  README.md, CONTRIBUTING.md para quem chega de fora (inglês); .github/ = CI, modelos de issue e PR
  tools/                 scripts nossos: prepare_base, eboot_survey, nids_ppsspp, eboot_labels,
                         compare_function, match_object, manual_names, progress, function_features,
                         unit_map, splat_config, splat_psp, asm_fixes, elf_pack, elf_obj,
                         psp_cc.sh, elf_fix_symtab, elf_cst_abs, setup_wsl.sh, setup_windows.ps1,
                         llm_decomp + llm_prompt.md + llm_audit + llm_integrate (LLM local,
                         docs/LOCAL_LLM.md)
  symbols/               versionado: nids_ppsspp_v1.20.4.csv, eboot.csv (endereço, nome, origem),
                         ghidra_functions.csv (lista do Ghidra), manual_names.csv (nomes dados à mão),
                         units.csv (os blocos do EBOOT_MAP.md)
  experiments/compiler/  identificação do compilador (P-101); ver o README de lá
  experiments/cpp_flags/ flags do C++ do jogo (T-01): as primeiras funções do jogo idênticas
  progress/              gerado por tools/progress.py: JSON, badges, histórico
  docs/FINDINGS.md       log de descobertas (P-98 em diante)
  docs/LOCAL_LLM.md      decompilação com LLM local e a auditoria dos candidatos (T-64)
  base/                  (ignorado) gerada por tools/prepare_base.py: EBOOT.elf limpo,
                         153 battle_prx, module/*.prx e MANIFEST.tsv com os SHA-256
  ghidra/                projeto Ghidra (ignorado); ghidra/scripts/ é versionado
  decomp/                (Fase 2, marco M0) configure.py, rm3.yaml (gerado por tools/splat_config.py),
                         eboot_layout.json (forma do ELF), README.md; asm/, assets/, build/ ignorados.
                         python3 decomp/configure.py && ninja -C decomp = EBOOT idêntico ao original;
                         src/ (C/C++: unknown/ do jogo, lib/libtomcrypt/ fonte original), include/
                         (unknown.h, libtomcrypt/, libc/) (Fase 3)
```

## Nomes antigos (até 11/12/2026)

Em 11/12/2026 os arquivos e pastas passaram a ter nome em inglês (D11). O conteúdo dos documentos
internos continua em português. Quem tiver um link ou um comando antigo:

| Antes | Agora |
|---|---|
| `00_LEIA_PRIMEIRO.md`, `LEVANTAMENTO.md`, `PLANO_DE_ACAO.md` | `00_READ_FIRST.md`, `SURVEY.md`, `ACTION_PLAN.md` |
| `ORGANIZACAO.md`, `TRABALHO.md`, `docs/DESCOBERTAS.md` | `ORGANIZATION.md`, `WORK_PACKAGES.md`, `docs/FINDINGS.md` |
| `MAPA_EBOOT.md` (planejado) | `EBOOT_MAP.md` (criado em 11/12/2026, T-03) |
| `ferramentas/` | `tools/` |
| `base_prepara.py`, `casa_objeto.py`, `compara_funcao.py` | `prepare_base.py`, `match_object.py`, `compare_function.py` |
| `eboot_levantamento.py`, `nomes_manuais.py`, `progresso.py`, `rotulos_eboot.py` | `eboot_survey.py`, `manual_names.py`, `progress.py`, `eboot_labels.py` |
| `simbolos/` (`funcoes_ghidra.csv`, `nomes_manuais.csv`) | `symbols/` (`ghidra_functions.csv`, `manual_names.csv`) |
| `progresso/` (`historico.csv`, `progresso.json`, `decompiladas.csv`) | `progress/` (`history.csv`, `progress.json`, `decompiled.csv`) |
| `experimentos/compilador/` (`resultados/`, `libc_minima/`, `terceiros/`, `LEIA-ME.md`) | `experiments/compiler/` (`results/`, `minimal_libc/`, `third_party/`, `README.md`) |
| `baixa_terceiros.py`, `casa_biblioteca.sh`, `casa_libs_sony.sh`, `compiladores.sh` | `fetch_third_party.py`, `match_library.sh`, `match_sony_libs.sh`, `compilers.sh` |
| `rodada_ltc.sh`, `testa_compiladores.sh`, `variantes_ltc.sh` | `ltc_run.sh`, `test_compilers.sh`, `ltc_variants.sh` |
| `ghidra/fde_divergencias.csv` | `ghidra/fde_mismatches.csv` |
| `Rm3AplicaRotulos`, `Rm3ExportaFuncoes`, `Rm3ExportaNomes`, `Rm3Relatorio` (`.java`) | `Rm3ApplyLabels`, `Rm3ExportFunctions`, `Rm3ExportNames`, `Rm3Report` |
| `base/MANIFESTO.tsv` (local) | `base/MANIFEST.tsv` |
| `.github/`: `descoberta.yml`, `ferramenta.yml`, `proposta.yml`, `workflows/progresso.yml` | `finding.yml`, `tooling.yml`, `proposal.yml`, `workflows/progress.yml` |

Não mudaram (ficam para outro pacote, se um dia valer a pena): as opções de linha de comando
(`--aplicar`, `--verificar`, `--registrar`, `--importar`...), as colunas dos CSVs e o texto que as
ferramentas imprimem.
