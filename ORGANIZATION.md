# Organização do projeto — levantamento e plano de ação (gestão)

**Escrito em 11/12/2026, logo depois de o repositório ficar público.** O `ACTION_PLAN.md` diz *o que*
fazer tecnicamente e em que ordem. Este arquivo diz **como o trabalho é dividido, reservado, entregue e
integrado**, para que duas pessoas nunca façam a mesma coisa e o projeto fale uma língua só.

Três objetivos, nesta ordem:

1. **Nenhum trabalho em dobro.** Toda tarefa tem um dono visível antes de começar.
2. **Nenhum conflito à toa.** Dois PRs paralelos não mexem nos mesmos arquivos, a não ser que mexam
   no mesmo assunto (e aí o problema é de reserva, não de git).
3. **Uma fonte da verdade por assunto.** Número, regra ou decisão é escrito em um lugar só; os outros
   documentos apontam para ele.

## Situação (atualizada em 11/12/2026)

| Etapa (§4) | Situação |
|---|---|
| A — Decisões | ✅ o mantenedor aprovou as recomendações em 11/12/2026; registradas como D6–D10 no `ACTION_PLAN.md` §2 |
| B — GitHub | ✅ B1 (*ruleset* "main protegido", com o mantenedor como exceção), B2, B3 (17 rótulos novos; `claim` virou `proposal`), B4 (7 *milestones*), B5 (Discussions; as categorias padrão já trazem Announcements, Q&A e Ideas) e B7. B6: quadro **público** [RM3 Decomp — work packages](https://github.com/users/Azzulin/projects/1), ligado ao repositório, com o campo Status = Open / Claimed / In review / Blocked / Maintainer only / Done. Duas coisas a API não faz e ficam com o mantenedor, na interface: trocar a visão para *Board* e conferir os *workflows* internos do quadro (*Item closed* e *Pull request merged* → Done; *Auto-add* de `is:issue label:package`). Até o T-43 entrar, o mantenedor move o cartão junto com o rótulo `status:` |
| C — Documentos | ✅ C1–C6. O C4 mudou na execução: o formulário de reserva virou **"Propose work"**, porque reservar um pacote é comentar na issue dele (§2.2), e dois canais de reserva seriam outra fonte de trabalho em dobro |
| D — Ferramentas e CI | a fazer |
| E — Abertura | ✅ E1: 27 issues de pacote (#1–#27), com rótulos, *milestone* "Phase 1 — Binary map" e cartão no quadro (23 Open, 3 Maintainer only atribuídas ao mantenedor: T-03, T-11, T-41; 1 Blocked: T-05); o `WORK_PACKAGES.md` liga cada ID à sua issue. ✅ E2: issue fixada [#28 "Start here"](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/issues/28). ✅ E3: anúncio [#29](https://github.com/Azzulin/Tales-of-Radiant-Mythology-3-Decomp/discussions/29) em Announcements, com link no README (fixar no topo é pela interface: a API não tem essa operação) |
| Nomes em inglês (D11) | ✅ 11/12/2026: arquivos e pastas renomeados (de/para no `00_READ_FIRST.md`), referências corrigidas no repositório, nas issues, no anúncio e no quadro |

---

## 1. Levantamento: como o trabalho está organizado hoje

### 1.1 O que já funciona

| Mecanismo | Onde | O que garante |
|---|---|---|
| Regras de base (sem dado do jogo, cada um traz o disco, só conta o que casa byte a byte) | `CONTRIBUTING.md`, regras 1–5 | o limite jurídico e o critério de "pronto" |
| Modelo de issue "Claim" | `.github/ISSUE_TEMPLATE/claim.yml` | existe um jeito de dizer "estou fazendo isto" |
| Modelos "Finding" e "Tooling" | idem | descoberta e problema de ferramenta chegam estruturados |
| Modelo de PR com checklist | `.github/PULL_REQUEST_TEMPLATE.md` | quem manda trabalho confere dado do jogo, verificações e `P-NN` |
| Conflito de nome detectado | `tools/manual_names.py` | mesmo endereço com dois nomes vira conflito listado; o nome existente fica. Nome repetido em dois endereços também é pego |
| Nome verificado vence nome manual | `tools/eboot_labels.py` | ninguém sobrescreve importação da Sony, SHA-1 ou casamento byte a byte |
| Progresso medido só com arquivos versionados | `tools/progress.py` + CI `.github/workflows/progress.yml` | o número publicado é reproduzível por qualquer um |
| Log de descobertas numerado | `docs/FINDINGS.md` (P-98 em diante) | todo fato tem "como foi verificado" |
| Rótulos no GitHub | `claim`, `finding`, `tooling`, `naming`, `battle-prx`, `compiler` | tipos de trabalho separados |
| Aprovação de CI para quem é novo | Actions: `first_time_contributors` | PR de estreante não roda CI sem o mantenedor liberar |

### 1.2 Onde duas pessoas podem fazer a mesma coisa

| # | Ponto | Como está hoje | O que acontece |
|---|---|---|---|
| R1 | **A unidade de trabalho não existe.** | As 5 tarefas do `CONTRIBUTING.md` são amplas ("nomear funções numa área", "identificar mais bibliotecas"). O campo "Area" da reserva é texto livre. | "Motor de texto", "FontCache" e "callers de `sceFontGetCharGlyphImage`" são a mesma área escrita de três jeitos: duas reservas passam sem que ninguém perceba. |
| R2 | **Reserva sem dono formal, prazo nem limite.** | Reservar só é pedido "para mais de uma tarde"; o prazo é opcional; ninguém é atribuído (*assignee*). | Reserva esquecida trava a área para sempre, ou é ignorada e vira trabalho em dobro. Trabalho "de uma tarde" nunca é reservado, e é justamente o de nomes, o mais paralelo. |
| R3 | **Nenhum lugar mostra "quem faz o quê".** | Sem *milestones*, sem quadro (*Project*), sem rótulo de estado. | Para saber se algo está livre é preciso ler todas as issues. |
| R4 | **Todo PR de nomes regenera os mesmos 8 arquivos gerados.** | O `CONTRIBUTING.md` (passo 4) manda rodar `eboot_labels.py` e `progress.py --registrar`: mudam `symbols/eboot.csv`, a seção do `README.md`, 4 badges, `progress.json` e `history.csv`. O CI exige isso. | Dois PRs de nomes em áreas diferentes **sempre** conflitam entre si, e o `history.csv` ganha uma linha por PR. |
| R5 | **Número de descoberta (`P-NN`) disputado.** | Cada PR pega "o próximo P-NN". | Dois PRs abertos ao mesmo tempo escrevem os dois "P-102". |
| R6 | **O caminho crítico está aberto a todos.** | As tarefas 3 (flags do C++) e 4 (`ext`/`ins`) do `CONTRIBUTING.md` são as mesmas dos "Próximos passos" 1 e 2 do `ACTION_PLAN.md`, que o mantenedor está fazendo. | O mantenedor e um contribuidor resolvem o mesmo problema em paralelo, sem saber. |
| R7 | **Tipos e estruturas não são compartilhados.** | Só o nome da função viaja (`manual_names.csv`); o projeto Ghidra é local, e tipos, assinaturas e comentários ficam na máquina de cada um. | Duas pessoas definem a mesma `struct` de jeitos diferentes. Hoje é pequeno; na Fase 3 é o maior gerador de retrabalho. |
| R8 | **A Fase 2 não está marcada como de um dono só.** | O `CONTRIBUTING.md` diz que a Fase 2 "começa depois"; nada impede alguém de começar uma configuração de `splat`. | Duas configurações de `splat` incompatíveis. |

### 1.3 Onde a coesão já se perdeu (documentos que discordam)

| # | O quê | Onde |
|---|---|---|
| C1 | O princípio 4 manda registrar descoberta no `PADROES_DESCOBERTOS.md` do projeto de tradução, por um caminho que só existe na máquina do mantenedor. A regra real (P-98 em diante) é `docs/FINDINGS.md`. | `ACTION_PLAN.md`, §3, princípio 4 |
| C2 | A Fase 0.3 diz que os pacotes do `apt` foram instalados pelo mantenedor e, três linhas abaixo, que "falta o mantenedor rodar" o mesmo `apt`. | `ACTION_PLAN.md`, item 0.3 |
| C3 | Comandos e tabelas com caminhos locais do mantenedor (`PROJETO CLAUDE RM 3/RM3/eboot/EBOOT_dec_LIMPO.bin`, `D:\Decomp\toolchain\`) e um trecho escrito como conversa ("Concordo com a sua intuição"). Quem clona não tem esses caminhos; o equivalente dele é `base/EBOOT.elf`. | `SURVEY.md`, cabeçalho e §1; `00_READ_FIRST.md`, "Ambiente" e "Do zero" |
| C4 | Cinco contagens de funções: ~17.900 (`README.md`), cerca de 18.255 (`CONTRIBUTING.md`), 17.863 (tabela de progresso), 17.057 (`ACTION_PLAN.md` 1.1), 18.257 / 17.865 (`SURVEY.md` §2.5). Cada uma é de um momento ou de um recorte, mas nenhum documento diz qual. | os cinco arquivos |
| C5 | O README diz "1,067 functions have verified names" e a tabela logo abaixo diz "829 of 17,863". As duas estão certas (829 no `.text` + 238 importações da Sony = 1.067), mas o leitor não tem como saber. | `README.md`, *Status* e *Progress* |
| C6 | O docstring diz que os badges não usam serviço externo "porque o repositório é privado". | `tools/progress.py`, linha 14 |
| C7 | O `00_READ_FIRST.md` manda todo mundo rodar `progress.py --registrar` a cada número que muda, que é a causa do R4. | `00_READ_FIRST.md`, "Regras" |

### 1.4 O GitHub hoje

| Item | Estado | Problema |
|---|---|---|
| Visibilidade | público desde 11/12/2026, MIT | — |
| Colaboradores | só o mantenedor | um único revisor e aprovador (fator ônibus 1) |
| Proteção do `main` | **nenhuma** | qualquer push direto, sem PR e sem CI |
| Tipos de merge | merge, squash e rebase permitidos; branch não é apagado depois do merge | histórico misturado; branches velhos se acumulam |
| Issues, PRs, *milestones* | 0 / 0 / 0 | nada aberto: é o momento certo de organizar |
| Discussions, Wiki | desligados | não há canal para dúvida que não é issue |
| Quadro (*Project*) | não existe; o token do `gh` não tem o escopo `project` | precisa de `gh auth refresh -s project` pelo mantenedor |
| `CODEOWNERS` | não existe | nenhum revisor é chamado automaticamente |

---

## 2. O modelo de organização

### 2.1 A unidade de trabalho: o pacote

Todo trabalho maior que uma correção pequena pertence a um **pacote** com identificador fixo
(`T-01`, `T-02`...). Cada pacote tem:

- **uma issue no GitHub**, criada pelo mantenedor, com o mesmo identificador no título;
- **um escopo escrito**: o que entra e o que não entra (para nomes: a âncora, que é a importação, o
  caminho de fonte ou o endereço onde a área começa);
- **um tipo**: `aberto` (qualquer um reserva), `só mantenedor` (caminho crítico ou material local) ou
  `bloqueado` (depende de outro pacote);
- **um critério de pronto** (§2.7).

O catálogo fica em `WORK_PACKAGES.md` (em inglês, para quem chega de fora) e espelha as issues. O
catálogo inicial está no §3.

### 2.2 Reserva

1. Quem quer um pacote **comenta na issue dele** ("I'll take this" ou `/claim`).
2. O mantenedor (ou o *workflow* do item D5) **atribui a pessoa** (*assignee*) e troca o rótulo para
   `status: claimed`. **O *assignee* é a trava.** O GitHub só deixa atribuir alguém de fora do
   repositório se essa pessoa já comentou na issue, por isso o comentário vem primeiro.
3. **Prazo:** 14 dias, renováveis com um comentário de progresso. Abrir um PR em rascunho (*draft*)
   nos primeiros 7 dias é recomendado: é o jeito mais simples de mostrar o andamento.
4. **Vencimento:** 14 dias sem atividade → lembrete na issue. Mais 7 dias → a reserva é liberada
   (sai o *assignee*, volta `status: open`), e o link para o branch de quem estava fica na issue para
   o trabalho não se perder.
5. **Limite:** no máximo **2 pacotes reservados por pessoa** ao mesmo tempo.
6. **Um dono por pacote.** Duas pessoas podem trabalhar juntas se combinarem na issue; uma delas é o
   dono e o PR sai com as duas como coautoras.
7. **Exceção para trabalho pequeno:** até 20 nomes fora de qualquer pacote reservado, ou correção de
   documentação, vão direto em PR, sem reserva.

### 2.3 Papéis

| Papel | Quem | Faz |
|---|---|---|
| Mantenedor | `@Azzulin` | cria e fecha pacotes, atribui reservas, revisa e aprova PRs, numera `P-NN`, registra decisões (`D-NN`), é dono dos pacotes "só mantenedor" |
| Contribuidor | qualquer um | reserva um pacote, entrega por PR, abre issues de descoberta e de ferramenta |
| Revisor de área (futuro) | contribuidor com 3 PRs aceitos, convidado com o papel *Triage* | rotula issues, atribui reservas e revisa PRs da área dele. Tira do mantenedor o papel de gargalo único |

### 2.4 Uma fonte da verdade por assunto

| Assunto | Fonte única | Quem escreve | Os outros documentos |
|---|---|---|---|
| Quem faz o quê | *assignee* da issue do pacote | mantenedor (ou o *workflow* `/claim`) | nunca repetem; o quadro é só uma visão das issues |
| O que existe para fazer | `WORK_PACKAGES.md` + issues dos pacotes | mantenedor | o `CONTRIBUTING.md` aponta para lá |
| Números (funções, nomes, %) | `progress/progress.json` (a seção do README é gerada dele) | o *workflow* do `main` | citam "ver Progress no README", não copiam o número |
| Nomes de função | `symbols/manual_names.csv` (à mão) + `symbols/eboot.csv` (derivado do ELF) | PR / mantenedor | — |
| Descobertas | `docs/FINDINGS.md` | PR (com `P-NOVO`, §2.6) | — |
| Decisões | `ACTION_PLAN.md` §2 (`D-NN`) | mantenedor | — |
| Fases e marcos | caixas de seleção do `ACTION_PLAN.md` §4 (lidas pelo `progress.py`) | mantenedor | — |
| Convenções de nome e de código | `CONVENTIONS.md` (novo, em inglês) | mantenedor, por PR | o `CONTRIBUTING.md` resume e aponta |
| Organização (este modelo) | `ORGANIZATION.md` (este arquivo) | mantenedor | o `WORK_PACKAGES.md` traz a versão curta em inglês |

### 2.5 Arquivos gerados: só o `main` gera

Um PR mexe **só em dado-fonte**: `symbols/manual_names.csv`, `experiments/compiler/results/*.csv`,
`progress/decompiled.csv` (Fase 3), código, documentação. **Não** mexe em `symbols/eboot.csv`, na
seção de progresso do README, nos badges, no `progress.json` nem no `history.csv`.

Depois do merge, um *workflow* no `main` regenera esses arquivos, grava no máximo **uma linha por dia**
no histórico e faz o commit. No PR, o CI só valida o dado-fonte. Isso acaba com o R4.

Para funcionar, o `progress.py` precisa contar os nomes do `manual_names.csv` diretamente (item
D1). O `eboot.csv` volta a ser o que o nome diz: o que sai do ELF, regenerado pelo mantenedor só
quando uma fonte derivada do ELF muda.

### 2.6 Numeração das descobertas

No PR, a entrada nova se chama **`P-NOVO`**. Depois do merge, o *workflow* do `main` troca cada
`P-NOVO` pelo próximo número livre, em ordem. Nenhum PR disputa número (R5).

### 2.7 Quando uma entrega está pronta

| Tipo | Pronto quando |
|---|---|
| Nomes | `manual_names.py --verificar` passa; o PR traz a evidência por grupo de nomes (string, quem chama, depurador); nenhum conflito novo sem discussão no PR |
| Casamento de biblioteca | o CSV de resultado está em `experiments/compiler/results/` e o script que o reproduz está versionado; só contam casamentos `IGUAL` 1:1 |
| Descoberta | entrada `P-NOVO` com "como foi verificado" e "como reproduzir" |
| Ferramenta | está em `tools/`, usa só a biblioteca padrão, é *dry run* sem flag explícita, tem docstring de uso e compila no CI |
| Função decompilada (Fase 3) | `objdiff` em 100% e o `check` do ELF inteiro dá o SHA-256 do original |
| Tentativa que não casa | PR com o rótulo `non-matching`; não muda nenhum número |

### 2.8 Ritmo

| Quando | O quê | Quem |
|---|---|---|
| Toda semana, num dia fixo | triagem: rotular issues novas, ver reservas paradas, primeira resposta a todo PR aberto (**meta: 7 dias**), atualizar o catálogo | mantenedor |
| Todo mês | post de progresso no Discussions (Announcements) a partir do `history.csv`; revisar o catálogo (criar os próximos pacotes, fechar os mortos) | mantenedor |
| Na virada de fase | reescrever "What you can work on now" do `CONTRIBUTING.md`, abrir os pacotes da fase nova, fechar o *milestone* anterior | mantenedor |

### 2.9 Língua

Tudo o que serve para **coordenar** quem chega de fora fica em **inglês**: `README.md`,
`CONTRIBUTING.md`, `WORK_PACKAGES.md`, `CONVENTIONS.md`, títulos de issue, rótulos. Os documentos de
trabalho do mantenedor (`SURVEY.md`, `ACTION_PLAN.md`, este arquivo, `docs/FINDINGS.md`)
ficam em português, com entradas em inglês bem-vindas. É o que já se faz hoje; a proposta é
registrar como decisão (D6).

---

## 3. Catálogo inicial de pacotes (Fase 1)

Tipos: **A** = aberto · **M** = só mantenedor · **B** = bloqueado. Os números vêm do `SURVEY.md`,
do `symbols/eboot.csv` e dos resultados em `experiments/compiler/results/` (11/12/2026).

### 3.1 Compilador e mapa (caminho crítico)

| ID | Pacote | Tipo | Depende de | Pronto quando |
|---|---|---|---|---|
| T-01 | **Flags do C++ do jogo** (ACTION_PLAN 1.4) | A, 1 dono | — | 5 a 10 funções do jogo dão `IGUAL` no `compare_function.py`, com as flags registradas num `P-NOVO` |
| T-02 | **`ext`/`ins`** (1,6% das funções do jogo) | A, 1 dono | — | um compilador ou patch que emite `ext`/`ins` e casa uma função afetada, ou um `P-NOVO` mostrando que não há um |
| T-03 | **Mapa das unidades de compilação** (ACTION_PLAN 1.5) → `EBOOT_MAP.md` | M | T-01 ajuda | cada região do `.text` tem dono (arquivo de fonte, biblioteca ou "a identificar") |

### 3.2 Nomes de graça (bibliotecas e dicionários)

| ID | Pacote | Tipo | Situação hoje |
|---|---|---|---|
| T-06 | Nomes das exportações da `sceLibc` sem nome (dicionário SHA-1) | A | 126 sem nome (`libc_sem_nome`) |
| T-07 | Nomes das 2.921 exportações de `EXP_ALFASYSTEM` (dicionário SHA-1) | A | nenhuma tentativa ainda |
| T-08 | LibTomCrypt: casar o resto | A | no 1.7.1 `-O3`: 21 `IGUAL`, 291 `DIFERENTE`, 153 sem candidato |
| T-09 | TomsFastMath: casar | A | sem resultado ainda |
| T-10 | Bibliotecas do SDK que faltam: `libm` e a faixa `~0x08AB3600` (candidata `libgu`) | A | `libm`: 11 `IGUAL` de 216 |
| T-11 | Rótulos que o projeto de tradução já descobriu (95 tabelas de ponteiro, carregador do `oldata` `0x08A04184`, tabela da sinopse `0x08CF2F08`, abertura do `namco.bdi`, laço de quadro) | M | conhecimento do mantenedor |

### 3.3 Nomes por área do jogo (15.826 funções, 2 com nome)

Uma área é definida pela **âncora**: o pacote cobre as funções da âncora e as que só ela chama.
Função usada por várias áreas (utilitário, cópia de memória) fica com o primeiro PR que entrar; o
`manual_names.py` acusa o conflito e a conversa acontece no PR. Todos são **A, 1 dono**.

| ID | Área | Âncora |
|---|---|---|
| T-20 | **Texto** (base do marco M2 e da tradução) | `src/sys/gui/FontCache.cpp`, 8 importações de `sceLibFont` |
| T-21 | Arquivos e disco | `src/sys/file/` (`fcmd`, `sceio`, `umdio`), `IoFileMgrForUser` (14), `sceUmdUser` (5); o carregador do `namco.bdi` vem de T-11 |
| T-22 | Áudio | `sceSasCore` (27), `sceAtrac3plus` (11), `sceAudio` (9) |
| T-23 | Vídeo | `sceMpeg` (25) |
| T-24 | Save e diálogos do sistema | `sceUtility` (24) |
| T-25 | Gráfico | `sceGe_user` (11), `sceDisplay` (10) |
| T-26 | Sistema: threads, memória, módulos (inclui carregar os `battle_prx`) | `ThreadManForUser` (40), `SysMemUserForUser` (9), `ModuleMgrForUser` (7) |
| T-27 | Entrada, energia, relógio | `sceCtrl`, `scePower`, `sceImpose`, `sceRtc` |
| T-28 | Criptografia do jogo | `src/tow/crypt/` (`nsv_cipher_rsa`, `nsv_cipher_twofish`); combinar com T-08 |
| T-29 | Inicialização e laço principal | entrada `0x08804128`, laço de quadro (de T-11) |
| T-30 | Livro de monstros | `src/tow/status/monsterbook/cStMBModel.cpp` |
| T-31 | `src/sys/etc/sh2.cpp` | o caminho de fonte no `.rodata` |

### 3.4 Módulos de batalha

| ID | Pacote | Tipo | Depende de |
|---|---|---|---|
| T-04 | Importar os 153 `battle_prx` no Ghidra por script, cada um no endereço em que o jogo o carrega (PPSSPP) (ACTION_PLAN 1.1) | A, 1 dono | — |
| T-05 | Medir a repetição entre os `battle_prx` (ACTION_PLAN 1.3) | B | T-04 |

### 3.5 Organização e CI (boas primeiras tarefas para quem gosta de ferramenta)

| ID | Pacote | Tipo | Item do plano |
|---|---|---|---|
| T-40 | `progress.py` conta os nomes direto do `manual_names.csv` | A | D1 |
| T-41 | *Workflow* pós-merge no `main` (regenera arquivos gerados, uma linha por dia, numera `P-NOVO`) | M | D2 |
| T-42 | Guarda contra dado do jogo no CI | A | D3 |
| T-43 | *Workflows* `/claim` e `/release` + lembrete de reserva parada | A | D5 |

### 3.6 Fases seguintes (ainda não abertas)

- **Fase 2 (T-50 a T-53: `splat`, build, `check` do SHA-256, `objdiff`): só mantenedor**, bloqueada por
  T-03. O `CONTRIBUTING.md` vai dizer isso com todas as letras (R8).
- **Fase 3:** os pacotes passam a ser **unidades de compilação** (um `.cpp` ou um segmento do `splat`
  inteiro, nunca uma função solta), criados a partir do `EBOOT_MAP.md` quando o marco M0 fechar.
  Mesmas regras de reserva. Antes disso entra o T-60, **tipos compartilhados** (cabeçalhos em
  `include/` ou um arquivo de tipos do Ghidra exportado por script), que resolve o R7.

---

## 4. Plano de ação

Cada item diz quem faz e quando está pronto. "Semana 1" conta a partir da aprovação deste plano.

### Etapa A — Decisões do mantenedor (antes de tudo)

| # | Decisão | Recomendação |
|---|---|---|
| A1 (D6) | Língua dos documentos de coordenação | inglês para coordenação, português para os documentos internos (§2.9) |
| A2 (D7) | Regras de reserva | 14 dias renováveis, liberação depois de mais 7, 2 por pessoa, até 20 nomes sem reserva (§2.2) |
| A3 (D8) | Canal de conversa | GitHub Discussions (tudo num lugar só, pesquisável, ligado às issues); Discord só se a comunidade pedir |
| A4 (D9) | Arquivos gerados feitos por um *workflow* no `main` | sim (§2.5) |
| A5 (D10) | `main` protegido; o próprio mantenedor também passa por PR? | sim para símbolos e código; commit direto só para documentação e emergência |

### Etapa B — GitHub (semana 1)

| # | Ação | Pronto quando |
|---|---|---|
| B1 | *Ruleset* no `main`: PR obrigatório, o *check* `check` precisa passar, sem *force push* nem deleção; o mantenedor fica como exceção (*bypass*) | um push direto de teste é recusado para quem não é mantenedor |
| B2 | Só *squash merge*; apagar o branch depois do merge | configuração do repositório |
| B3 | Rótulos novos: `status: open` / `claimed` / `blocked` / `maintainer-only` / `needs-review`; `area: text`, `files`, `audio`, `video`, `save`, `graphics`, `system`, `input`, `crypto`, `libraries`; `non-matching` | `gh label list` mostra todos |
| B4 | *Milestones*: "Phase 1 — Binary map", "Phase 2 — M0", "M1" a "M5" | cada pacote do §3 tem um |
| B5 | Discussions ligado, com as categorias Announcements, Q&A e Ideas | — |
| B6 | Quadro (*Project*) com as colunas Open / Claimed / In review / Done / Blocked, alimentado pelos rótulos. **Precisa que o mantenedor rode `gh auth refresh -s project`** | os pacotes aparecem no quadro |
| B7 | `.github/CODEOWNERS` com `* @Azzulin` | todo PR pede revisão do mantenedor sozinho |

### Etapa C — Documentos (semana 1)

| # | Ação | Pronto quando |
|---|---|---|
| C1 | `WORK_PACKAGES.md` (EN): o catálogo do §3 e as regras de reserva em versão curta | cada pacote tem link para a issue |
| C2 | `CONVENTIONS.md` (EN): esquema de nomes (prefixo por área, `Classe::metodo`, o que fazer com função de propósito incerto, tipos), mensagem de commit, tamanho de PR (um pacote por PR) | o `CONTRIBUTING.md` aponta para ele |
| C3 | `CONTRIBUTING.md`: fluxo de reserva, `P-NOVO`, "não regenere arquivos gerados" (vale depois de D1/D2), Fase 2 só do mantenedor, Discussions; "What you can work on now" vira um link para o `WORK_PACKAGES.md` | nenhuma tarefa descrita fora do catálogo |
| C4 | O formulário `claim.yml` vira `proposal.yml` ("Propose work"): só para trabalho fora do catálogo, com a confirmação obrigatória de que nenhum pacote cobre aquilo | ✅ feito em 11/12/2026 |
| C5 | Corrigir C1 a C7 (§1.3): princípio 4, item 0.3, caminhos locais trocados por `base/`, uma fonte só para as contagens (o README), explicação 829 + 238 = 1.067, docstring do `progress.py` | `grep` não acha mais os trechos |
| C6 | `00_READ_FIRST.md` passa a citar este arquivo na ordem de leitura | ✅ feito em 11/12/2026 |

### Etapa D — Ferramentas e CI (semana 2)

| # | Ação | Pronto quando |
|---|---|---|
| D1 (T-40) | `progress.py` junta `manual_names.csv` ao `eboot.csv` na hora de medir; o `Rm3ApplyLabels.java` aceita os dois CSVs | um PR só com nomes passa no CI sem mexer em `eboot.csv` |
| D2 (T-41) | *Workflow* em `push` no `main`: regenera a seção do README, badges e JSON; grava no máximo uma linha por dia no histórico; troca `P-NOVO` pelo próximo número; faz o commit. **Roda só em `push` no `main`, nunca em `pull_request_target`, e não executa código de PR.** Conferir na implementação que o *ruleset* do B1 deixa o GitHub Actions passar; se não deixar, o *workflow* abre um PR próprio | dois PRs de nomes mesclados em sequência não conflitam |
| D3 (T-42) | Guarda no CI do PR: recusa arquivo binário, `.s`, `.elf`, `.prx`, `.bin` e arquivo acima de 1 MB fora de `symbols/` | um PR de teste com um `.bin` falha |
| D4 | `manual_names.py --verificar` também confere contra `eboot.csv`: nome manual igual a um nome verificado em outro endereço é erro | caso de teste no CI |
| D5 (T-43) | *Workflow* em `issue_comment`: `/claim` atribui quem comentou e põe `status: claimed`, respeitando o limite de 2; `/release` desfaz. *Workflow* agendado avisa as reservas paradas há 14 dias e libera depois de 21 | reserva de teste feita e desfeita só por comentário |

### Etapa E — Abertura (semana 2)

| # | Ação | Pronto quando |
|---|---|---|
| E1 | Uma issue por pacote do §3, com tipo, *milestone*, rótulos e critério de pronto | o quadro mostra o catálogo inteiro |
| E2 | Issue fixada "Start here: how work is organized" | — |
| E3 | Anúncio no Discussions, com link no README | — |

### Etapa F — Rotina (contínua)

O ritmo do §2.8. Este arquivo só muda por decisão nova (`D-NN`) ou quando um indicador do §5 sair
da meta.

---

## 5. Indicadores (a organização está funcionando?)

| Indicador | Meta | De onde vem |
|---|---|---|
| PRs fechados como duplicados | 0 | rótulo `duplicate` |
| PRs com conflito em arquivo gerado | 0 depois da Etapa D | histórico de PRs |
| Conflitos de nome listados pelo `manual_names.py` | poucos, e todos resolvidos no PR | saída do CI |
| Reservas liberadas por vencimento | acompanhar; muitas → pacotes grandes demais | *workflow* do D5 |
| Tempo até a primeira resposta num PR | ≤ 7 dias | GitHub |
| Contribuidores ativos no mês / revisores de área | crescer; primeiro revisor de área convidado depois de 3 PRs aceitos | GitHub |

## 6. Riscos da própria organização

| Risco | Mitigação |
|---|---|
| Regra demais afasta quem quer ajudar uma vez | exceção para até 20 nomes e para documentação (§2.2, item 7); o `/claim` deixa a reserva a um comentário |
| O mantenedor sozinho vira gargalo (revisa e aprova tudo) | meta de 7 dias; revisores de área com papel *Triage* (§2.3) |
| *Workflow* com permissão de escrita no `main` | roda só sobre código já revisado (`push` no `main`), nunca em `pull_request_target`, nunca executa código de PR |
| Reserva fantasma trava um pacote | prazos do §2.2 e o lembrete automático do D5 |
| O catálogo envelhece | revisão mensal (§2.8); pacote sem movimento há 2 meses é redividido ou fechado |
