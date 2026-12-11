# rm3-decomp — decompilação do RM3 (NPJH50353)

Projeto **separado** do projeto de tradução, com **repositório próprio e público** (criado privado em
11/12/2026 e aberto no mesmo dia, licença MIT). Ordem decidida pelo mantenedor: **primeiro o jogo
decompilado, a tradução por último.**

| Pasta | O que é | Gera release? |
|---|---|---|
| `../PROJETO CLAUDE RM 3/` | a tradução: formatos, lotes, ferramentas, receita `iso_receita.py` | **sim**, é o caminho de release atual |
| `rm3-decomp/` (esta) | engenharia reversa do código: Ghidra, decomp *matching*, port; a tradução entra no fim | ainda não |

O nome desta pasta **não tem espaço de propósito**: o toolchain de decomp (splat, make/ninja,
psp-gcc no WSL) quebra com espaço no caminho.

## Ordem de leitura

1. `LEVANTAMENTO.md`: o que foi medido no EBOOT, nos módulos de batalha e na tradução existente.
2. `PLANO_DE_ACAO.md`: as fases, as decisões pendentes e o que fazer agora.
3. `ORGANIZACAO.md`: como o trabalho é dividido em pacotes, reservado e integrado sem trabalho em
   dobro (gestão; levantamento e plano de ação de 11/12/2026).
4. `docs/DESCOBERTAS.md`: o log de descobertas da decomp (P-98 em diante). Os formatos de dados e o
   que veio antes (P-01 a P-97) estão em `../PROJETO CLAUDE RM 3/RM3/PADROES_DESCOBERTOS.md`.
5. Para quem chega de fora: `README.md` (em inglês, com o progresso) e `CONTRIBUTING.md` (regras,
   instalação, tarefas abertas, como mandar trabalho).

## Regras

- O binário de referência é **`EBOOT_dec_LIMPO.bin`** (SHA-256 `59ada394…`) e a ISO original
  (MD5 `5D63D165…`). **Nunca** um `EBOOT_dec_enNN.bin` nem uma ISO `enNN`.
- **Nenhum dado do jogo entra no git** (ISO, EBOOT, PRX, asm/dados extraídos). O `.gitignore` daqui
  bloqueia isso; o repositório público da tradução ignora esta pasta inteira.
- Ferramenta nova nasce em `ferramentas/`. Descoberta nova vai para `docs/DESCOBERTAS.md` no mesmo
  PR, como `P-NOVO`; o número é dado depois do merge.
- Número que mudou (nomes, casamentos) → `py -X utf8 ferramentas/progresso.py --registrar` e commit
  do resultado. O CI confere. Muda quando o T-40/T-41 entrarem: aí os arquivos gerados passam a
  ser feitos pelo *workflow* do `main` (`ORGANIZACAO.md` §2.5).
- Trabalho é por pacote (`TRABALHO.md`). O mantenedor também se atribui na issue antes de começar um
  pacote aberto; símbolos e código entram por PR (D10).
- Python: `py -X utf8 <script>` (o `python` do PATH é o atalho da Microsoft Store).

## Ambiente do mantenedor (portátil, fora do repositório)

Quem contribui segue o `CONTRIBUTING.md`; os caminhos abaixo são os da máquina do mantenedor.

`D:\Decomp\toolchain\`: `jdk-25.0.5.1+2`, `ghidra_12.2_PUBLIC` (com `ghidra-allegrex` v21.6 em
`Ghidra/Extensions/` e `support/launch.properties` apontando para o JDK 25). Nada instalado no sistema.
Os zips originais e os hashes conferidos ficam em `toolchain\_downloads\`.

No **WSL (Ubuntu)**: `~/rm3-venv` (splat, spimdisasm, rabbitizer, m2c) e `~/rm3-toolchain/`
(`bin/objdiff-cli`, `psp-gcc-1.3.1`, `psp-gcc-1.7.1`, `psp-gcc-4.0.4a`, downloads e hashes em
`_downloads/`). Pacotes que precisam de `sudo`: ver PLANO 0.3.

## Do zero (na máquina do mantenedor)

```
py -X utf8 ferramentas/base_prepara.py --iso <ISO original> --eboot-dump <EBOOT_dec_LIMPO.bin> --aplicar
py -X utf8 ferramentas/eboot_levantamento.py base/EBOOT.elf
py -X utf8 ferramentas/nids_ppsspp.py          # só se for trocar a versão do PPSSPP; o CSV já vem no repo
py -X utf8 ferramentas/rotulos_eboot.py        # gera simbolos/eboot.csv

set G=D:\Decomp\toolchain\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat
%G% ghidra RM3 -import base\EBOOT.elf
%G% ghidra RM3 -process EBOOT.elf -noanalysis -scriptPath ghidra\scripts ^
    -postScript Rm3AplicaRotulos.java simbolos\eboot.csv -postScript Rm3Relatorio.java
```

Para abrir na interface: `D:\Decomp\toolchain\ghidra_12.2_PUBLIC\ghidraRun.bat` → abrir o projeto
`ghidra\RM3.gpr`.

`base/EBOOT.elf` tem SHA-256 `d87163b520360cf1741fdd277f2bb3756f1bd1af4a0ca50f9fd35f1310a2462f`:
é o alvo do build da Fase 2.

## Estrutura (o que existe e o que o plano vai criar)

```
rm3-decomp/
  00_LEIA_PRIMEIRO.md     este arquivo
  LEVANTAMENTO.md         fatos medidos
  PLANO_DE_ACAO.md        fases e decisões
  ORGANIZACAO.md          gestão: pacotes de trabalho, reservas, papéis, fonte única de cada assunto
  TRABALHO.md             (inglês) o catálogo de pacotes T-NN e como reservar
  CONVENTIONS.md          (inglês) nomes, tipos, P-NOVO, branches e PRs
  README.md, CONTRIBUTING.md   para quem chega de fora (inglês); .github/ = CI, modelos de issue e PR
  ferramentas/            scripts nossos: base_prepara, eboot_levantamento, nids_ppsspp, rotulos_eboot,
                          compara_funcao, casa_objeto, nomes_manuais, progresso
  simbolos/               versionado: nids_ppsspp_v1.20.4.csv, eboot.csv (endereço, nome, origem),
                          funcoes_ghidra.csv (lista do Ghidra), nomes_manuais.csv (nomes dados à mão)
  experimentos/compilador/  identificação do compilador (P-101); ver o LEIA-ME de lá
  progresso/              gerado por ferramentas/progresso.py: JSON, badges, histórico
  docs/DESCOBERTAS.md     log de descobertas (P-98 em diante)
  base/                   (ignorado) gerada por ferramentas/base_prepara.py: EBOOT.elf limpo,
                          153 battle_prx, module/*.prx e MANIFESTO.tsv com os SHA-256
  ghidra/                 projeto Ghidra (ignorado); ghidra/scripts/ é versionado
  decomp/                 (Fase 2) splat, src/, asm/ (ignorado), build e check de SHA-256
```
