# Plano de ação — decompilação do RM3

**Escrito em 11/12/2026; reordenado no mesmo dia pelas decisões do mantenedor (§2).** Fatos e
números: `SURVEY.md`. Este arquivo diz **o que fazer, em que ordem, e como saber que cada etapa
terminou**.

---

## 1. A ordem

```
Fase 0  Fundação            ambiente, repositório, arquivos-base com hash
Fase 1  Mapa do binário     Ghidra: nomes, fronteiras, compilador identificado
Fase 2  Esqueleto           splat + build que remonta o EBOOT IDÊNTICO a partir do asm (0% C, 100% igual)
Fase 3  Decompilação        função por função, cada uma recompilando idêntica; depois os 153 battle_prx
Fase 4  Port / mod          recompilação estática ou build a partir da decomp (opcional, pode correr junto da 3)
Fase 5  Tradução            por último: o que os limites impediram + o que faltou traduzir
```

**Por que a Fase 2 vem antes de decompilar qualquer função:** é o round-trip do binário inteiro.
Enquanto o build a partir do asm não der o SHA-256 do EBOOT limpo, nenhuma função em C tem como
provar que está certa. É a mesma regra que segurou o projeto de tradução: formato sem round-trip não
ganha escritor.

## 2. Decisões

| # | Decisão | Situação |
|---|---|---|
| D1 | Ordem: decompilar primeiro, traduzir no fim | **decidido pelo mantenedor, 11/12/2026** |
| D2 | Repositório próprio, separado do público da tradução | **decidido pelo mantenedor, 11/12/2026**. Criado **privado** (a Bandai Namco derrubou uma recompilação de PSP por DMCA em 03/12/2026). **Aberto ao público pelo mantenedor em 11/12/2026**, para receber contribuidores, ainda sem nenhuma função decompilada; licença MIT |
| D3 | *Matching* (recompila byte a byte) em vez de funcional | adotado como padrão (é o padrão da comunidade e o único que prova); revisável se o compilador não for identificado |
| D4 | Em que marco a tradução começa (§5) | **decidido pelo mantenedor, 11/12/2026**: só no fim, depois que o projeto tiver o quadro completo do jogo (a sugestão de começar no M2 foi descartada). A tradução entra como texto, aplicada sobre a base japonesa; o que faltar se ajusta nessa hora |
| D5 | Port: recompilação estática ou a partir da decomp | a decidir na Fase 4 |
| D6 | Língua: coordenação em inglês (`README`, `CONTRIBUTING`, `WORK_PACKAGES`, `CONVENTIONS`, issues, rótulos); documentos de trabalho em português | **decidido pelo mantenedor, 11/12/2026** (`ORGANIZATION.md` §2.9) |
| D7 | Trabalho por pacote `T-NN`; reserva = *assignee* da issue; 14 dias renováveis, liberação depois de mais 7; 2 por pessoa; até 20 nomes sem reserva | **decidido pelo mantenedor, 11/12/2026** (`ORGANIZATION.md` §2.2) |
| D8 | Canal de conversa: GitHub Discussions | **decidido pelo mantenedor, 11/12/2026** |
| D9 | Arquivos gerados (seção do README, badges, JSON, histórico, número `P-NN`) feitos por um *workflow* no `main`, não pelos PRs | **decidido pelo mantenedor, 11/12/2026**; vale quando o T-40/T-41 entrarem |
| D10 | `main` protegido (PR obrigatório, CI obrigatório, só *squash*); o mantenedor passa por PR para símbolos e código, commit direto só para documentação e emergência | **decidido pelo mantenedor, 11/12/2026**; *ruleset* ativo |
| D11 | Nomes de arquivos e pastas em inglês; o conteúdo dos documentos internos segue em português (D6). Opções de linha de comando, colunas de CSV e saída das ferramentas ficam como estão | **decidido pelo mantenedor, 11/12/2026**; de/para em `00_READ_FIRST.md` |
| D12 | A decomp **não usa a `en35`** nem nenhuma build `enNN`, para nada: nem como base, nem como referência, nem como prova. Tudo parte da ISO japonesa. Do projeto de tradução aproveita-se **só o texto traduzido** (os lotes) | **decidido pelo mantenedor, 11/12/2026** |

## 3. Princípios

1. **Base limpa sempre:** ISO MD5 `5D63D165…`, EBOOT SHA-256 `59ada394…`. Nunca uma build `enNN`.
2. **Prova por reconstrução:** uma função só conta como decompilada quando recompila **idêntica**; o
   projeto só conta como íntegro quando o build inteiro dá o SHA-256 do ELF limpo.
3. **Original só em `rb`.** Toda escrita em cópia, com flag explícita.
4. **Toda descoberta vira registro na hora** em `docs/FINDINGS.md` (no PR como `P-NOVO`, numerada
   depois do merge; P-01 a P-97 ficam no projeto de tradução), com o jeito de reproduzir. Toda ferramenta nasce em `tools/`.
5. **Nenhum dado do jogo no git:** nem ISO, nem EBOOT, nem PRX, nem asm/dados extraídos. Quem clona
   traz a própria ISO e o próprio dump (*bring your own disc*).
6. **A `en35` não entra na decomp (D12).** O projeto de tradução fica parado como está; a decomp
   trabalha só sobre a ISO japonesa e, no fim (Fase 5), aproveita apenas o texto traduzido dos lotes,
   ajustando o que faltar.

---

## 4. As fases

### Fase 0 — Fundação

- [x] 0.1 Repositório próprio (criado privado, público desde 11/12/2026, MIT), com `.gitignore` que
      bloqueia dado do jogo.
- [x] 0.2 Ambiente portátil em `D:\Decomp\toolchain\` (nada instalado no sistema): JDK 25 ·
      Ghidra 12.2 · `ghidra-allegrex` v21.6 (compilada para o 12.2). Hashes conferidos.
- [x] 0.3 Ambiente Linux no WSL (Ubuntu 26.04). Pacotes do `apt` instalados pelo mantenedor em 11/12/2026. **Sem `sudo`:** venv `~/rm3-venv` com
      `splat64` 0.50.1, `spimdisasm` 1.43.0, `rabbitizer` 1.16.2, `m2c`; em `~/rm3-toolchain/`:
      `objdiff-cli` 3.8.3, psp-gcc **1.3.1** e **1.7.1** da Sony (GCC 3.3.3 + Allegrex, **com C++** e
      binutils; vindos do decomp.me, sem hash publicado: SHA-256 registrado em
      `_downloads/SHA256SUMS.decompme`) e psp-gcc **4.0.4a** (só C). Os psp-gcc 1.x são binários de 32 bits:
      sem o `libc6-i386` não executam (a lista de pacotes do `apt` está no `CONTRIBUTING.md`).
- [x] 0.4 `tools/prepare_base.py`: confere o hash do dump do PPSSPP, grava `base/EBOOT.elf`
      (cortado no `elf_size`), extrai da ISO os 153 `battle_prx` e o `browser.prx` para `base/prx/`,
      e grava um manifesto com o SHA-256 de cada arquivo. É a entrada de todas as outras fases.
- [ ] 0.5 Cópia de segurança do `EBOOT_dec_LIMPO.bin` e da ISO original fora deste disco.

**Pronto quando:** `base/` reproduz o manifesto e o Ghidra abre o `base/EBOOT.elf` com a extensão.

### Fase 1 — Mapa do binário

**Objetivo:** o máximo de nomes e fronteiras antes de decompilar qualquer função à mão.

- [~] 1.1 Projeto Ghidra (headless, por script, reproduzível): EBOOT + 153 `battle_prx` +
      `browser.prx`, cada módulo no endereço em que o jogo o carrega (anotar pelo PPSSPP).
      **EBOOT feito** (`ghidra/RM3.gpr`; 17.057 funções só com a análise automática, antes dos
      rótulos; a contagem atual está no README); módulos pendentes (T-04).
- [~] 1.2 **Nomes de graça**, cada fonte num script que diz quantos nomes deu
      (`tools/eboot_labels.py` → `symbols/eboot.csv` → `Rm3ApplyLabels.java`):
  - `sceLibc`: 469 funções por SHA-1 de nome (**170 resolvidas**; ampliar o dicionário);
  - importações da Sony pelo banco de NIDs: **feito, 238/238** (`tools/nids_ppsspp.py`);
  - LibTomCrypt e TomsFastMath por assinatura (compilar o código aberto e casar);
  - 784 fronteiras do `.eh_frame`: **aplicadas, 299 corrigidas** (o Ghidra corta os landing pads de
    exceção; SURVEY §2.5). Atenção: são da biblioteca C++, não do jogo;
  - 42 construtores estáticos como marcos de arquivo-fonte: **usados no mapa da Fase 1.5** (T-03);
  - as 2.921 entradas de `EXP_ALFASYSTEM`: **criadas como `alfa_<NID>`**; falta a tentativa de
    dicionário SHA-1;
  - os rótulos que o projeto de tradução já descobriu (95 tabelas de ponteiro, carregador do
    `oldata` `0x08A04184`, tabela da sinopse `0x08CF2F08`, abertura do `namco.bdi`, laço de quadro).
- [ ] 1.3 **Repetição nos `battle_prx`:** quantas funções são iguais entre módulos (hash
      normalizado). Decide se os 6,9 MB de batalha são 6,9 MB de trabalho ou bem menos.
- [~] 1.4 **Identificar o compilador e as flags:** **compilador identificado** (psp-gcc 1.7.1 da Sony,
      GCC 3.3.3, `-O3 -G0` no C de terceiros; P-101) e **flags do C++ do jogo medidas: `-O2 -G0
      -fno-exceptions -fno-rtti`** (T-01, 11 funções do jogo idênticas; P-102), mais
      **`-ffunction-sections`** (T-63, P-108). Falta: o
      `ext`/`ins` (1,6%, T-02).
      Detalhe original: padrões de código (prólogo, *delay slot*,
      `branch-likely`, CIE do `.eh_frame`) contra psp-gcc 3.3.3 / 4.0.x; compilar candidatos da libc
      e da LibTomCrypt e comparar. Candidatos: Sony 1.3.1 e 1.7.1 (GCC 3.3.3, têm C++) e a família
      4.0.x (o 4.0.4a pronto só tem C: para C++ seria preciso compilar o `cc1plus` pelo kit do LBP).
      **Descartados:** Metrowerks (`mwccpsp`) e SNC, porque `.jcr`/`crtstuff` são do GCC. Pistas já
      medidas: o jogo foi compilado **sem exceções**, a biblioteca C++ com; e o código de entrada
      declara **SDK 6.03** e compilador **`0x00030306`** (GCC 3.3.6, leitura não confirmada). Por isso a
      ordem de teste é: Sony 1.7.1 → 1.3.1 (GCC 3.3.3, os mais próximos que existem) → 4.0.x.
- [x] 1.5 Mapa das unidades de compilação: ordem das funções no `.text`, construtores estáticos,
      caminhos de fonte (`sys/file/*`, `sys/gui/FontCache.cpp`...), fronteiras de biblioteca.
      **Feito em 11/12/2026 (T-03, P-103):** `EBOOT_MAP.md` + `symbols/units.csv`, gerados por
      `tools/unit_map.py`. Todo o `.text` tem dono: jogo, LibTomCrypt, libstdc++/libsupc++, libm, libgcc,
      libc, ou "a identificar" (10 trechos entre bibliotecas, o maior de 66 KB, provavelmente
      TomsFastMath: T-09). 281 fins de arquivo exatos, 282 blocos (38 do jogo). Regras verificadas
      contra 206 fronteiras de objeto conhecidas: nenhum erro. O grosso do jogo (bloco 3, 1,3 MB)
      ainda é um bloco só: será cortado durante a nomeação e a decompilação.

**Pronto quando:** 5 a 10 funções pequenas recompilam idênticas com o compilador identificado, e o
`EBOOT_MAP.md` diz o que cada região do `.text` é.

**Situação (11/12/2026):** os dois critérios estão cumpridos (11 funções, P-102; `EBOOT_MAP.md`, T-03).
Seguem abertos 1.1 (os `battle_prx`, T-04), 1.2 (dicionários, T-06/T-07) e 1.3 (T-05), que não bloqueiam
a Fase 2.

### Fase 2 — Esqueleto do projeto de decomp

- [x] 2.1 `splat` configurado para o EBOOT: divide em `.s` por unidade de compilação (Fase 1.5) e os
      dados por seção. O `.yaml` e os scripts são versionados; o asm gerado não (é dado do jogo).
      **Feito em 11/12/2026 (T-50):** `decomp/rm3.yaml`, gerado por `tools/splat_config.py` a partir do
      `EBOOT_MAP.md` (285 arquivos de asm: um por bloco do jogo, um por objeto nas bibliotecas).
- [x] 2.2 Build (ninja/make no WSL) que monta tudo e linka num ELF com o mesmo layout (linker script
      com os endereços do original). **Feito (T-51):** `decomp/configure.py` + `ninja`; binutils 2.45
      `-march=allegrex` (VFPU como `.word`) e `tools/elf_pack.py` para a forma do ELF do PSP.
- [x] 2.3 `check`: SHA-256 do ELF gerado = SHA-256 do `base/EBOOT.elf`. Roda a cada mudança.
      **Feito (T-52):** é o último passo do `ninja`; numa diferença, diz quantos bytes e em que seção.
- [x] 2.4 Progresso por função: `objdiff` configurado; relatório de % de funções e % de bytes em C.
      **Feito (T-53):** o `configure.py` gera o `objdiff.json`; o *target* de cada arquivo C/C++ é o asm
      original do mesmo trecho.

**Pronto quando:** o build a partir do asm dá o SHA-256 do ELF limpo (marco **M0**).

**Situação (11/12/2026): M0 alcançado (P-104).** `python3 decomp/configure.py && ninja -C decomp` dá um ELF idêntico
ao `base/EBOOT.elf` (`decomp/README.md`). O 2.4 (`objdiff`, T-53) também está feito (P-105).

### Fase 3 — Decompilação, função por função

Fluxo de cada função: Ghidra/`m2c` dá o rascunho em C → ajusta até o `objdiff` mostrar 100% → troca o
asm pelo C → `check` do binário inteiro continua passando.

**Situação (11/12/2026): começou (P-105).** O build já leva C++: as 12 funções do T-01 estão em
`decomp/src/unknown/`, compiladas pela cadeia da Sony (psp-gcc 1.7.1 + o montador 2.14 dela), e o EBOOT
continua idêntico. O `objdiff` dá 100% nas 12. Antes de abrir os pacotes de decompilação:
- [x] T-60 tipos compartilhados: um cabeçalho por tipo (`decomp/include/unknown/UnkXXXXXXXX.h`), offsets
      conferidos pelo compilador (`RM3_OFFSET`), regra de fusão de duas visões (CONVENTIONS.md "Types") e
      `tools/check_types.py` no CI;
- [x] T-61 dados por arquivo no build (P-106): `.rodata`, `.data` e `.bss` de cada arquivo C/C++ no
      lugar original, achados sozinhos. Com isso entraram 15 objetos da LibTomCrypt (fonte original):
      **29 funções, 7.312 bytes em C/C++**, build idêntico;
- [x] T-62 constantes `float` (mescladas pelo linker entre arquivos) e construtores estáticos (P-107):
      **34 funções em C/C++**, build idêntico;
- [x] T-63 seções COMDAT do C++ (`.gnu.linkonce`: inline fora de linha, templates, vtables) e arquivos
      só de dados (P-108): o jogo foi compilado com `-ffunction-sections`; **42 funções em C/C++** e um
      arquivo só de dados, build idêntico. Falta: símbolo `COMMON` (global de C sem inicializador).
- [x] T-64 decompilação com LLM local (`docs/LOCAL_LLM.md`): o modelo na máquina do mantenedor propõe,
      o psp-gcc prova, a auditoria (`tools/llm_audit.py`) e a revisão do Claude decidem o que entra. As 2
      primeiras funções do laço estão no build (**49 funções em C/C++**). Achado no caminho: 1.081 funções
      de 28 B são thunks de herança múltipla, que saem da classe (P-110).

Ordem (cada grupo vira um marco):

| Marco | O que | Por quê nesta ordem |
|---|---|---|
| M1 | bibliotecas de código aberto (libc da newlib, LibTomCrypt, TomsFastMath) e a camada de sistema (`sys/file/*`, memória, threads) | código conhecido ensina o compilador; o resto do jogo chama isto |
| M2 | **texto e UI**: `FontCache.cpp`, caixa de diálogo, menus, leitores dos formatos de texto (FaceChat, `.txz`, PTRTAB, OLDATA...) e o carregador do `namco.bdi` | é a área que o projeto de tradução mais conhece e a que a Fase 5 vai mudar (a tradução em si só entra no fim, D4) |
| M3 | o resto do EBOOT, puxado pela API `EXP_ALFASYSTEM` (o que a batalha chama) | |
| M4 | os 153 `battle_prx`, começando pelo código repetido medido em 1.3 | casa uma vez, vale para vários módulos |
| M5 | 100%: EBOOT e módulos inteiros em C, ainda idênticos | |

Métrica publicada a cada sessão: % de funções e % de bytes casados, por marco
(`tools/progress.py`, seção do README).

- [ ] M1 bibliotecas abertas e camada de sistema
- [ ] M2 texto e UI, leitores de formato, carregador do `namco.bdi`
- [ ] M3 o resto do EBOOT
- [ ] M4 os 153 `battle_prx`
- [ ] M5 100%, EBOOT e módulos idênticos

### Fase 4 — Port e mod (opcional; pode correr em paralelo à Fase 3)

- [ ] 4.1 Avaliar 2 ou 3 frameworks de recompilação estática (psprecomp, psprecore, PSPRecomp,
      PortableKit) contra o RM3: quanto do `.text` acham; quais das 25 bibliotecas da Sony o runtime
      de cada um não tem (suspeitas: `sceLibFont`, `sceMpeg`, `sceUtility`, Sas/Atrac3+); como lidam
      com os 153 módulos carregados em tempo de execução.
- [ ] 4.2 Decidir (D5): recompilação (mais rápido, não depende da Fase 3 terminar) ou build nativo a
      partir da decomp (só com a Fase 3 muito avançada). Os nomes e tipos das Fases 1 e 3 servem aos dois.

### Fase 5 — Tradução (por último)

Com o código do texto em C (M2), os limites deixam de ser paredes e passam a ser código que se muda:

| Limite que a tradução enfrentou | Como a decomp resolve |
|---|---|
| Caixa 3×42 com o mesmo número de quebras | quebra automática por largura em pixels e paginação |
| Colunas de menu (abreviações aprovadas uma a uma) | layout que mede o texto de verdade |
| Sinopse que só desenha caractere de 2 bytes (P-85) | aceitar ASCII |
| Arenas do EBOOT, segmento de transbordo, guardas de ponteiro | texto em arquivo próprio, carregado pelo jogo |
| `.txz` sem folga (P-60) | leitor que usa o tamanho do índice |
| Sem acento | tabela de conversão para UTF-16 do `FontCache` (abre o PT-BR) |
| Data Install traz japonês (P-84 §5) | instalação a partir dos dados traduzidos |

- [ ] 5.1 Banco de tradução único a partir dos lotes do projeto de tradução (42.213 linhas + 12 lotes do
      EBOOT): uma linha por texto, `jp`, `en`, `en_integral`, chave por (arquivo ou tabela, índice).
      Prova **contra a ISO japonesa**, não contra a `en35` (D12): o `jp` de cada linha do banco bate,
      byte a byte, com o texto original no lugar que a chave aponta; linha que não bate ou texto do jogo
      sem linha no banco vira lista de pendências para o 5.3.
- [ ] 5.2 Devolver o inglês inteiro às linhas encurtadas e abreviadas (lista revisada pelo mantenedor).
- [ ] 5.3 Traduzir e ajustar o que faltou: as pendências do 5.1, o guia, o que ficou fora de escopo e o
      que a decomp revelar de novo.

---

## 5. Riscos

| Risco | Mitigação |
|---|---|
| **Escala**: ~46 mil funções (16–20 mil no EBOOT, ~30 mil nos módulos). Um projeto de tamanho parecido ao EBOOT (LBP) está em 37,5% | marcos M0–M5 medidos e publicados a cada sessão |
| Jurídico (repositório público desde 11/12/2026; a Bandai Namco já derrubou uma recomp de PSP por DMCA) | nenhum dado do jogo no git, nem no histórico (regra 1 do `CONTRIBUTING.md`); cada um traz o próprio disco; projeto sem fins comerciais |
| Compilador não identificado | tentar mais versões e flags; em último caso, decomp funcional nos subsistemas que precisam (revisar D3) |
| Perder o `EBOOT_dec_LIMPO.bin` (só existe na máquina do mantenedor) | Fase 0.5; refazer o dump no PPSSPP e conferir o hash |
| Módulos carregados em tempo de execução | cada `battle_prx` é um programa Ghidra próprio, no endereço observado no PPSSPP |
| A tradução parada por muito tempo (ela só entra no fim, D4) | a `en35` continua publicada no repositório da tradução para quem quer jogar agora (a decomp não a usa, D12); nada do projeto de tradução é apagado |

## 6. Próximos passos (atualizado 14/12/2026)

Feito: Fase 0 inteira (0.5, a cópia de segurança, é com o mantenedor); 1.1 para o EBOOT; 1.2 para
importações, libc, exportações, FDE e bibliotecas; **1.4: compilador identificado** (P-101); **1.5: mapa
das unidades de compilação** (`EBOOT_MAP.md`).

1. ~~**Flags do C++ do jogo (T-01)**~~ **feito em 11/12/2026:** `-O2 -G0 -fno-exceptions -fno-rtti`,
   11 funções do jogo idênticas (`experiments/cpp_flags/`).
2. **`ext`/`ins` (1,6%, T-02):** procurar um psp-gcc da Sony mais novo (SDK 6.x, "3.3.6"); se não existir,
   avaliar recriar o padrão no GCC 3.3.3 a partir da recriação do patch 1.7.1 (krystalgamer/psp-gcc-1.7.1).
3. ~~**Fase 1.5 (T-03)**~~ **feito em 11/12/2026:** `EBOOT_MAP.md` (281 fins exatos, 282 blocos; o
   `.text` inteiro tem dono ou está marcado "a identificar").
4. Fase 1.1 restante: os 153 `battle_prx` no Ghidra (T-04).
5. ~~**Fase 2 (T-50 a T-52)**~~ **feito em 11/12/2026: marco M0.** O build a partir do asm é idêntico ao
   original (`decomp/README.md`).
6. ~~**Preparar a Fase 3: `objdiff` (T-53) e o fluxo "asm vira C/C++"**~~ **feito em 11/12/2026:** 12
   funções em C++ dentro do build idêntico, `objdiff` a 100%.
7. ~~**T-61, dados por arquivo**~~ **feito em 11/12/2026** (29 funções em C/C++, 15 objetos da LibTomCrypt).
8. ~~**T-62**~~ **feito em 11/12/2026** (`float` e construtores estáticos; 34 funções em C/C++).
9. ~~**T-63**~~ **feito em 11/12/2026** (cópias COMDAT, `-ffunction-sections`, arquivo só de dados; 42
   funções em C/C++).
10. ~~**T-60**~~ **feito em 11/12/2026** (tipos compartilhados: um cabeçalho por tipo, `RM3_OFFSET`,
   fusão de visões, `tools/check_types.py`).
11. **Pacotes de decompilação:** um por bloco do `EBOOT_MAP.md` (arquivos inteiros), `T-1NN` = bloco NN.
   **Primeiro lote aberto em 11/12/2026:** os 8 menores blocos (T-101, T-113, T-128, T-129, T-131, T-133,
   T-134, T-136; issues #49 a #56). Abrir mais à medida que esses voltarem; o bloco 3 (1,3 MB) precisa ser
   dividido em faixas antes. As bibliotecas (M1) já podem entrar: T-08.
12. ~~**T-64, LLM local**~~ **feito em 14/12/2026** (o laço, a auditoria e as 2 primeiras funções; P-110).
   Daqui em diante, o laço produz candidatos em lote. Cada lote passa pela auditoria e pela revisão e
   entra em PRs de 20 a 50 funções, sem tocar em bloco reservado por outra pessoa.

T-01, T-02 e T-04 são pacotes abertos a contribuidores (`WORK_PACKAGES.md`): antes de começar um deles, o
mantenedor também se atribui na issue, como qualquer um (`ORGANIZATION.md` §2.2).
