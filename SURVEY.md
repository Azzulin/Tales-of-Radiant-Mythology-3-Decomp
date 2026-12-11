# Levantamento — decompilação do RM3 (NPJH50353)

**Feito em 11/12/2026.** Só fatos medidos, cada um com o jeito de reproduzir. O que é estimativa
está marcado como estimativa. Registrado como **P-98** em
`docs/FINDINGS.md`.

Reproduzir os números do EBOOT:

```
py -X utf8 tools/eboot_survey.py base/EBOOT.elf     # ou o dump do PPSSPP, que ele também aceita
```

---

## 1. A base: ISO japonesa limpa, nunca uma build traduzida

| Arquivo | Identidade | Onde |
|---|---|---|
| ISO original | MD5 `5D63D1652B851E005D27FE42DB7D6241` | a cópia de cada um (*bring your own disc*) |
| EBOOT descriptografado (dump do PPSSPP) | SHA-256 `59ada394…fb2a`, ELF de 5.862.704 B + 336 B de cauda cifrada (P-41.2) | o dump de cada um; vira `base/EBOOT.elf` pelo `tools/prepare_base.py` |

**É a regra que o projeto de tradução já seguia:** toda build `enNN` sai da ISO
original + `EBOOT_dec_LIMPO.bin` + lotes (`iso_receita.py`, `eboot_build2.py`). A decompilação
segue a mesma regra: **o binário de referência é o LIMPO, nunca um `EBOOT_dec_enNN.bin`**. As
builds traduzidas têm código de terceiros enxertado (o segmento novo do P-91, a tabela da sinopse
do P-86.1) e bugs ainda sem causa (puzzle das ruínas, "depois da secret dungeon"). Decompilar a
partir delas misturaria isso tudo com o jogo.

⚠️ **A cópia de referência do mantenedor (`EBOOT_dec_LIMPO.bin`) só existe na máquina dele** (nunca vai
para o git). Se ela se perder, refazer o dump no PPSSPP e conferir o SHA-256 acima. Vale uma cópia de segurança.

## 2. O executável principal (`EBOOT.BIN`)

| Medida | Valor | Consequência para a decompilação |
|---|---|---|
| Endereço de carga | fixo, `0x08804000`, **zero relocações** (P-41.4) | um único mapa de endereços; nada a relocar |
| `.text` | **3.258.372 B** (814.593 instruções) | o tamanho do trabalho |
| Funções (estimativa) | **16.356** prólogos `addiu sp,sp,-N`; 20.649 `jr ra` | ~16 a 20 mil funções |
| `.rodata` / `.data` / `.bss` | 2,2 MB / 310 KB / 12,7 MB | |
| Tabela de símbolos | **não há** (`.symtab` ausente); as 24 seções têm nome | nomes têm de ser recuperados |
| Linguagem / compilador | **C++ com GCC**: `.eh_frame`, `.gcc_except_table`, `.ctors`, `.dtors`, `.jcr`, `__cxxabiv1` | compilador da família psp-gcc |
| Versões declaradas pelo próprio jogo | o código de entrada (`0x08804128`) chama `sceKernelSetCompiledSdkVersion603_605(0x06030010)` e **`sceKernelSetCompilerVersion(0x00030306)`** | **SDK 6.03**; compilador **3.3.6** na leitura natural (`maior<<16 \| menor<<8 \| patch`), não confirmada. Aponta para a família GCC 3.3 da Sony, não para a 4.0.x |
| `.eh_frame` | **784 FDE**, 783 delas num bloco só (`0x08ACC368`–`0x08AFC908`), logo antes da libc | início e tamanho exatos, mas **da biblioteca C++** (libstdc++/libsupc++, compilada com exceções). O código do jogo não tem FDE: foi compilado **sem exceções** (dado para a identificação das flags) |
| `.ctors` | **42 construtores estáticos**, 37 no código do jogo (`0x08805464`–`0x08AAF0EC`) | marca de fim de unidade de compilação C++ (o projeto LBP usa isto para dividir o código em arquivos) |
| RTTI | só as classes-base do `__cxxabiv1` | sem nome de classe de graça |

### 2.1 Caminhos de código-fonte que ficaram no binário

Oito arquivos do jogo, todos sob `/resource/WebService/rom/release/Tow/tow3/tow3a/trunk/`:

```
src/sys/etc/sh2.cpp            src/sys/gui/FontCache.cpp
src/sys/file/fcmd.cpp          src/tow/crypt/nsv_cipher_rsa.cpp
src/sys/file/sceio.cpp         src/tow/crypt/nsv_cipher_twofish.cpp
src/sys/file/umdio.cpp         src/tow/status/monsterbook/cStMBModel.cpp
```

Mais 46 arquivos de **LibTomCrypt / TomsFastMath** (twofish, sha1, rsa, asn1/der). São bibliotecas
de código aberto: dá para compilar e casar por assinatura, e nomear centenas de funções sem
decompilar nada.

**`FontCache.cpp` é o motor de texto.** O `assert` `cache->utf16 != 0` mostra que o jogo converte
o EUC-JP/Shift-JIS para **UTF-16** antes de pedir o glifo à `sceLibFont` (fonte do sistema, P-33).
Duas consequências: o limite de largura está no código de layout do jogo, não na fonte; e acento
(á, ç, õ) é um problema de **tabela de conversão**, não de fonte. Isso abre o PT-BR no futuro.

### 2.2 A interface com o sistema (o que um port teria de reimplementar)

25 bibliotecas da Sony importadas:

| Área | Bibliotecas (nº de funções) |
|---|---|
| Gráfico | `sceGe_user` (11), `sceDisplay` (10) |
| Áudio | `sceSasCore` (27), `sceAtrac3plus` (11), `sceAudio` (9) |
| Vídeo | `sceMpeg` (25) |
| Texto | **`sceLibFont` (8)** |
| Sistema | `ThreadManForUser` (40), `IoFileMgrForUser` (14), `SysMemUserForUser` (9), `ModuleMgrForUser` (7), `Kernel_Library` (7), `UtilsForUser` (8), `sceUtility` (24: save, diálogos), `sceUmdUser` (5), `scePower`, `sceRtc`, `sceCtrl`, `sceDmac`, `sceImpose`, `sceOpenPSID`, `sceGameUpdate`, `sceSuspendForUser`, `LoadExecForUser`, `StdioForUser` |

### 2.3 O que o EBOOT exporta

| Biblioteca exportada | Funções | Variáveis | Nomes |
|---|---:|---:|---|
| `EXP_ALFASYSTEM` | **2.921** | 112 | NID sem nome (é a API que os módulos de batalha chamam, P-39.2). Endereço exato de cada uma é conhecido |
| `sceLibc` | 469 | 18 | **170 já nomeadas** por SHA-1 de nomes da libc (o NID de uma exportação é o SHA-1 do nome). Dicionário maior → mais nomes |

Ou seja: antes de abrir o Ghidra, já há **~3.700 pontos de entrada com endereço exato**, e 170 com nome.

### 2.4 Mapa grosso do `.text` (pelas exportações e pelas FDE)

| Faixa | O que é | Como se sabe |
|---|---|---|
| `0x08804040`–`0x08AB3600` | código do jogo | as 2.921 exportações de `EXP_ALFASYSTEM` caem em `0x08808C1C`–`0x08AB356C`; 37 construtores estáticos |
| `0x08AB381C`–`0x08ABCB2C` | LibTomCrypt | 46 caminhos de fonte de `assert` (um por objeto) e 19 funções casadas (T-03); os 540 bytes entre o jogo e ela (`0x08AB3600`–`0x08AB381C`) ficam sem dono (T-10) |
| `0x08ABCB2C`–`0x08ACC368` | a identificar: C sem exceções, provavelmente TomsFastMath (T-09) | fica entre a LibTomCrypt e o runtime C++ |
| `0x08ACC368`–`0x08AFC908` | runtime C++ (libstdc++/libsupc++) | 783 FDE, 300 com tabela de exceção |
| `0x08AF85F0`–`0x08B1EB48` | libc (newlib), exportada aos módulos como `sceLibc` | 469 exportações |
| `0x08B1F860`–`0x08B20498` | `.sceStub.text`: 391 stubs (238 da Sony + 153 dos `battle_prx`) | `.lib.stub` |

O mapa fino, arquivo por arquivo, está no [`EBOOT_MAP.md`](EBOOT_MAP.md) (Fase 1.5, T-03, P-103): 281 fins de
arquivo exatos, 282 blocos, e para cada trecho o dono ou "a identificar".

## 2.5 Primeira análise no Ghidra (11/12/2026)

Ghidra 12.2 + `ghidra-allegrex` v21.6, análise automática padrão (78 s), depois
`ghidra/scripts/Rm3ApplyLabels.java` com `symbols/eboot.csv`:

| Medida | Só o Ghidra | Com os rótulos |
|---|---:|---:|
| Funções | 17.057 | **18.257** (17.865 no `.text`) |
| `.text` coberto por corpo de função | 85,6% | **89,8%** |
| `.text` decodificado como instrução | 98,6% | 98,6% |
| Funções com nome oficial (Sony, libc) | 0 | **404** (todas as 238 importações da Sony + 170 da libc); **1.067** depois do casamento de bibliotecas (§2.6) |
| Funções com nome provisório (`alfa_*`, `prx_*`, `libc_*`) | 0 | 3.378 |

**O Ghidra erra a fronteira de toda função com tratamento de exceção.** Das 784 funções com FDE, 299
tinham no Ghidra um corpo menor que o da FDE (ex.: `0x08ACC438`, FDE 244 B, Ghidra 148 B). Cruzando
com o `.eh_frame`: **as 299 são exatamente funções com LSDA** (300 têm LSDA; nenhuma sem LSDA
divergiu). O pedaço que falta são os *landing pads*, alcançáveis só pela tabela de exceção. O
script corrige o corpo pela FDE. Fora da biblioteca C++ isso não deve acontecer, porque o jogo foi
compilado sem exceções.

## 2.6 O compilador (Fase 1.4, P-101)

| Pergunta | Resposta medida |
|---|---|
| Família | **psp-gcc da Sony, GCC 3.3.3** (Allegrex 2.2.x). O 4.0.4a não casa nada |
| Versão mais próxima disponível | **1.7.1** (casa mais funções de libc/libstdc++/libgcc que o 1.3.1) |
| Flags (código C de terceiros) | **`-O3 -G0`**: 19 funções reais da LibTomCrypt 1.17 idênticas, até 3.292 B |
| O que o compilador do jogo tem a mais | usa `ext`/`ins` do Allegrex onde o 3.3.3 não usa. Afeta **1,6%** das funções do jogo |
| Flags do código do jogo (C++) | **`-O2 -G0 -fno-exceptions -fno-rtti`** (medido em 11/12/2026, T-01: 11 funções do jogo idênticas; P-102) e **`-ffunction-sections`** (T-63: as cópias inline fora de linha ficam entre as funções do arquivo; P-NOVO) |
| Nomes de graça por casamento | 754 endereços 1:1 (libc 401+191 confirmados pelo NID, libstdc++ 269, libgcc 34, libsupc++ 27, LibTomCrypt 19, libm 4) |

## 3. Os módulos carregados em tempo de execução

| Módulo | Quantos | Tamanho | Estado |
|---|---:|---|---|
| `USRDIR/battle_prx/*.prx` (um por personagem, inimigo, chefe) | **153** | 13,3 MB no disco; **`.text` somado: 6.907.136 B, ~30.045 prólogos** | ELF **sem cifra**, relocável, 462.560 relocações (P-39.4) |
| `USRDIR/module/browser.prx` | 1 | 673 KB | rede/DLC (P-33.4) |
| `USRDIR/module/libfont.prx` | 1 | 20 KB | módulo **da Sony**, cifrado; não se decompila (é do sistema) |

**O código de batalha é o dobro do EBOOT.** Mas é muito provável que boa parte seja repetida de
um módulo para outro (o mesmo esqueleto de IA/arte compilado 153 vezes). Medir a repetição é tarefa
da Fase 1. O EBOOT também **importa** uma função de cada um dos 153 módulos (`cless`, `rubia`,
`daos`, `bom105`...): é o ponto de entrada de cada um.

**Total a decompilar para "100%": ~10 MB de código, ~46 mil funções** (estimativa por prólogo).

## 4. A tradução que já existe: dá para reaproveitar? **Sim.**

O repositório `Azzulin/Tales-of-Radiant-Mythology-3-English-Translation` é **este mesmo clone**
(público, `main` sincronizado com `origin/main` em `3d2f113`, release `en35` pré-lançamento,
951 arquivos versionados). Tudo o que é preciso para reaproveitar a tradução está nele:

| O que | Quanto |
|---|---:|
| Linhas traduzidas nos lotes devolvidos (`lotes/`, `lotes_bancos/`, `lotes_p68/`, `*_retorno.tsv`) | **42.213** (35.854 + 3.713 + 2.646) |
| Lotes do EBOOT aplicados por toda build (`dados/*.csv`, lista em `RM3/ferramentas/LEIA-ME_FERRAMENTAS.md` do projeto de tradução) | 12 |
| Cobertura medida na ISO | ~96% do texto do jogo (`COBERTURA.md`); `en25` com 0 falas de diálogo em japonês |
| Qualidade (auditoria por amostra, 3 revisores) | 4,24 a 4,40 de 5; erro de sentido 0 a 1,7% |

**Por que dá para reaproveitar:** toda linha carrega o **japonês original** ao lado da tradução,
mais uma chave estrutural. A tradução é **dado**, não está "dentro" de uma ISO:

| Frente | Chave hoje | Vale numa decompilação? |
|---|---|---|
| Diálogo e bancos do `namco.bdi` | `cena.scr:ordem`, arquivo + offset | **sim**: os arquivos de dados não mudam |
| EBOOT | `va_ponteiro` (endereço do ponteiro no EBOOT **limpo**) | sim numa decomp *matching* (mesmos endereços); numa reconstrução não-idêntica precisa trocar a chave por (tabela, índice), e o mapa das 95 tabelas já existe (`dados/eboot_tabelas.csv`) |

**O que precisa de cuidado antes de reaproveitar:**

1. **O inglês foi escrito para os limites atuais.** Quebra de linha manual para 3×42, mesmo número
   de quebras do japonês, abreviações aprovadas (`Mrt Artist`, `Unlock`, `Effect`), descrições
   encurtadas por byte (`lotes_corte3/`, terceira passada de corte). Quando os limites caírem, essas
   linhas devem voltar à versão inteira. Parte das versões inteiras existe (lotes anteriores,
   `.bak`, histórico do git); é preciso inventariar quais.
2. **Os formatos dos lotes não são uniformes:** 6 arquivos com BOM, 23 lotes `CEV` com **duas**
   colunas `traducao` (a armadilha do P-90), cabeçalhos diferentes por frente.
3. **Pendências de conteúdo** que continuam valendo: passos 3 (voz) e 4 (regra de quebra) da
   auditoria de qualidade, 254 origens com tradução divergente entre lotes (`valida_lotes.py`).

**Conclusão:** a tradução se reaproveita inteira. Pela decisão de 11/12/2026 ela fica para o fim
(Fase 5 do plano): primeiro o jogo decompilado, depois um **banco de tradução único** montado a
partir dos lotes e então a tradução do que faltou. *Atualizado em 11/12/2026 (D4, D12):* a prova do
banco era regenerar a `en35` byte a byte; o mantenedor decidiu que a decomp não usa a `en35` para
nada, então a prova passa a ser contra a ISO japonesa (o `jp` de cada linha bate com o texto original
no lugar da chave), e a tradução só entra quando o projeto tiver o quadro completo do jogo. Até lá, nada do projeto de tradução é apagado nem alterado.

## 5. Ferramentas: o que existe no ecossistema (pesquisado em 11/12/2026)

| Ferramenta | Para quê | Situação |
|---|---|---|
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) + [ghidra-allegrex](https://github.com/kotcrab/ghidra-allegrex) | CPU Allegrex, VFPU, loader de ELF/PRX do PSP, import/export de `.sym` do PPSSPP | extensão na v21.6 (31/out); instala por *File > Install Extensions* |
| [splat](https://pypi.org/project/splat64/) (`splat64[mips]`) | dividir o binário em asm/dados para um projeto de decomp | suporta PSP |
| [psp-gcc 4.0.4a](https://github.com/tge-was-taken/psp-gcc-4.0.4a), [psp-gcc 1.7.1 (GCC 3.3.3)](https://github.com/krystalgamer/psp-gcc-1.7.1) | compiladores reconstruídos para decomp *matching* | candidatos a identificar o do RM3 |
| [LBP-PSP-Decomp](https://github.com/Jstar269/LBP-PSP-Decomp) | decomp *matching* de LittleBigPlanet PSP (C++, GCC 4.x) | **referência de método e de escala**: 15.584 funções, 37,5% das funções e 16,3% dos bytes casados em 02/12/2026 |
| [psprecomp](https://github.com/sp00nznet/psprecomp), [psprecore](https://github.com/AdamFull/psprecore), [PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp), PortableKit | **recompilação estática** (MIPS → C, roda nativo no PC) | ecossistema ativo; ports jogáveis de GTA VCS, MHFU, Fate/Unlimited Codes, Ridge Racer ([Recompendium](https://recompendium.com/en/consola/psp/)) |
| PPSSPP (v1.20.4 em uso) + `ppsspp_vigia.py` | debugger, dump, rastreio em tempo real | já integrado ao projeto (P-97) |

⚠️ **Risco jurídico, medido:** o Recompendium registra que a recompilação de **Ace Combat X**, outro
jogo da **Bandai Namco**, foi derrubada por **DMCA em 03/12/2026**. A tradução publicada hoje só
distribui patch, ferramentas e texto. Código decompilado é outra categoria: por isso este repositório nasceu privado; foi aberto em 11/12/2026, ainda sem código decompilado (plano, §2 D2).

## 6. A máquina

| | Situação |
|---|---|
| Python | 3.14 via `py` (o `python` do PATH é o atalho da Microsoft Store) |
| Java | **só JRE 8**: o Ghidra atual pede JDK 21. Instalar o Temurin 21 |
| Ghidra, PPSSPP no PATH, gcc, cmake, ninja | **não instalados** (o PPSSPP existe numa pasta própria, P-41) |
| WSL, Docker, git, gh | instalados: servem para o toolchain de decomp (splat, psp-gcc), que é Linux |
