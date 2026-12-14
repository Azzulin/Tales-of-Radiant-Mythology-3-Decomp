# Descobertas da decompilação (log)

Uma entrada por descoberta, numerada em sequência com o log do projeto de tradução (`P-NN`): as
entradas P-01 a P-97 são do projeto de tradução e ficam lá; **da P-98 em diante, a fonte é este
arquivo**. Cada entrada diz **como foi verificada** e como reproduzir. Uma descoberta entra aqui no
mesmo commit em que é feita; num pull request ela entra como **`P-NOVO`** e o número é dado depois
do merge, para dois PRs abertos não disputarem o mesmo (`CONVENTIONS.md`).

Status: ✅ verificado · ⚠️ não verificado · 🔬 em teste. Corrigir uma entrada antiga é uma entrada
nova (ou uma nota "Correção ao P-NN"), nunca apagar.

Em português (a língua do mantenedor); entradas em inglês são bem-vindas.

---

## P-98 — O EBOOT visto como código: C++ com GCC, 16 mil funções, o motor de texto se chama `FontCache.cpp`  ✅ 11/12/2026

Levantamento para a decompilação (este repositório). Tudo reproduzível com
`py -X utf8 tools/eboot_survey.py base/EBOOT.elf`, que confere o
SHA-256 do LIMPO antes de medir.

**Compilador e linguagem.** O ELF tem `.eh_frame` (9 CIE, **784 FDE**), `.gcc_except_table`,
`.ctors` (**42 construtores estáticos**), `.dtors` e `.jcr`, e o `.rodata` cita `__cxxabiv1`: é **C++
compilado com GCC** (família psp-gcc; versão ainda não identificada). Não há `.symtab`. RTTI só das
classes-base do `__cxxabiv1`, então não há nome de classe de graça. Cada FDE dá início e tamanho
exatos de uma função.

**Tamanho.** `.text` = 3.258.372 B = 814.593 instruções; 16.356 prólogos `addiu sp,sp,-N` e 20.649
`jr ra`, ou seja, **16 a 20 mil funções**. Os 153 `battle_prx` somam **6.907.136 B de `.text`**
(~30.045 prólogos), o dobro do EBOOT; maior `veigue.prx` (80.964 B), menor `bom021.prx` (25.584 B).
Medido lendo a ISO original em `rb` pelo `dados/rm3_iso_tree.txt`. Quanto disso é código repetido
entre módulos ainda não foi medido.

**Caminhos de fonte no `.rodata`.** Oito do jogo, sob `/resource/WebService/rom/release/Tow/tow3/tow3a/trunk/src/`:
`sys/etc/sh2.cpp`, `sys/file/fcmd.cpp`, `sys/file/sceio.cpp`, `sys/file/umdio.cpp`,
**`sys/gui/FontCache.cpp`**, `tow/crypt/nsv_cipher_rsa.cpp`, `tow/crypt/nsv_cipher_twofish.cpp`,
`tow/status/monsterbook/cStMBModel.cpp`. Mais 46 de LibTomCrypt/TomsFastMath (código aberto). O
`FontCache.cpp` vem com o `assert` `cache->utf16 != 0`: o texto é convertido para **UTF-16** antes de
ir à `sceLibFont`. Isto fecha o que o P-33.5 deixou como "não provado": o jogo desenha pela fonte do
sistema, via `sceLibFont` (8 funções importadas), com um cache próprio. E muda o diagnóstico do
acento: é tabela de conversão, não fonte.

**Importações:** 178 bibliotecas: 25 da Sony (lista no `SURVEY.md` da decomp) e 153 de
módulos do próprio jogo, uma função de cada `battle_prx` (`cless`, `rubia`, `daos`, `bom105`...).

**Exportações e NIDs.** `EXP_ALFASYSTEM` exporta **2.921 funções e 112 variáveis** (endereços
`0x08808C1C`–`0x08AB356C`, todas distintas): a API que os módulos de batalha chamam (P-39.2 contou
968 em uso). `sceLibc` exporta 469 funções e 18 variáveis, e **o NID de exportação é o SHA-1 do nome**
(4 primeiros bytes, little-endian): um dicionário de nomes da newlib resolveu **170 das 487** com
endereço (`memset` = `0x08B0DC84`, `qsort` = `0x08B111C0`, `strstr` = `0x08B15F9C`...). O mesmo
dicionário não resolve nenhum NID de `EXP_ALFASYSTEM`, como esperado: são nomes do jogo.

**O que isto muda:** antes de abrir o Ghidra já há ~3.700 entradas de função com endereço exato,
170 com nome, 784 fronteiras exatas (da biblioteca C++, ver a correção no P-99) e 42 marcos de unidade de compilação. O plano que usa isso está
em `ACTION_PLAN.md`.

---

## P-99 — Primeira análise no Ghidra: 18 mil funções, toda importação da Sony nomeada, e a fronteira que o Ghidra erra  ✅ 11/12/2026

Ghidra 12.2 + `ghidra-allegrex` v21.6 sobre `base/EBOOT.elf` (SHA-256 `d87163b5…`, o
LIMPO cortado no `elf_size`). Reproduzir: `00_READ_FIRST.md`, seção "Do zero".

**Contagem.** A análise automática acha **17.057 funções** e decodifica 98,6% do `.text`. Com os
rótulos de `symbols/eboot.csv` aplicados (`Rm3ApplyLabels.java`), são **18.257** (17.865 no
`.text`) e 89,8% do `.text` fica dentro de corpo de função. A estimativa por prólogo do P-98
(16.356) estava no lugar certo.

**Nomes.** O `ghidra-allegrex` não traz banco de NID. O PPSSPP traz: cada função do sistema que ele
emula está registrada com NID e nome em `Core/HLE/*.cpp`. `tools/nids_ppsspp.py`
extrai isso da v1.20.4 (a versão usada nos testes): 1.618 NIDs distintos, nenhum conflito. Com ele,
**as 238 importações da Sony do EBOOT ficam 100% nomeadas**. As 8 da fonte são `sceFontNewLib`,
`sceFontOpen`, `sceFontFindOptimumFont`, `sceFontGetCharInfo`, `sceFontGetCharGlyphImage`,
`sceFontClose`, `sceFontDoneLib`, `sceFontFlush`, nos stubs `0x08B200D8`–`0x08B20110`. É o glifo
renderizado pela Sony num buffer (`GetCharGlyphImage`) que o `FontCache.cpp` guarda. É por aqui que
se chega ao motor de texto.

**O Ghidra erra a fronteira de toda função com tratamento de exceção.** Das 784 FDE, 299 davam no
Ghidra um corpo menor que a FDE (ex.: `0x08ACC438`, FDE 244 B, Ghidra 148 B). Cruzando com o
`.eh_frame` (CIE `zPL`, ponteiros absolutos): **as 299 são exatamente as funções com LSDA** (300 têm;
nenhuma sem LSDA diverge). O que falta são os *landing pads*, alcançáveis só pela tabela de exceção.
O script corrige o corpo pela FDE. Regra para a decomp: **fronteira de função vem da FDE quando
existe**, nunca da análise de fluxo.

**Correção ao P-98:** as 784 FDE não são "do jogo". 783 delas estão num bloco só,
`0x08ACC368`–`0x08AFC908`, logo antes da libc (`0x08AF85F0`–`0x08B1EB48`): é o runtime C++
(libstdc++/libsupc++), que vem compilado com exceções. O código do jogo (`0x08804040`–`~0x08AB3600`,
onde caem as 2.921 exportações de `EXP_ALFASYSTEM` e 37 dos 42 construtores estáticos) não tem FDE:
foi compilado **sem exceções**. Isso é uma pista para as flags do compilador (Fase 1.4).

---

## P-100 — O jogo declara a própria versão de SDK e de compilador  ✅ 11/12/2026

O código de entrada do EBOOT (`entry`, `0x08804128`) chama dois stubs nomeados no P-99:

```
0x0880412C  lui   v0, 0x0603
0x08804138  ori   a0, v0, 0x0010
0x08804154  jal   sceKernelSetCompiledSdkVersion603_605     ; a0 = 0x06030010
0x0880415C  lui   v0, 0x0003
0x08804160  jal   sceKernelSetCompilerVersion
0x08804164  ori   a0, v0, 0x0306                            ; a0 = 0x00030306 (delay slot)
```

**SDK 6.03.** Compilador **`0x00030306`**: lido como `maior<<16 | menor<<8 | patch`, é **GCC 3.3.6**.
Essa leitura **não está confirmada**: o PPSSPP só guarda o valor (`sceKernelMemory.cpp`, v1.20.4) e
nenhuma fonte pública encontrada explica a codificação. Os compiladores da Sony disponíveis (psp-gcc
1.3.1 e 1.7.1, do decomp.me) são GCC 3.3.3; quando rodarem, o `__GNUC_PATCHLEVEL__` deles fecha a
questão. Consequência para a Fase 1.4 da decomp: testar primeiro a família GCC 3.3 da Sony, depois a 4.0.x.

---

## P-101 — Compilador identificado: psp-gcc da Sony (GCC 3.3.3, pacote 1.7.1), `-O3 -G0`; 1.067 funções nomeadas por casamento byte a byte  ✅ 11/12/2026

Experimento em `experiments/compiler/` (leia-me lá). Compiladores testados: psp-gcc
**1.3.1** e **1.7.1** da Sony (GCC 3.3.3 + Allegrex 2.2.1 / 2.2.2, do decomp.me) e **4.0.4a**. O
comparador (`tools/compare_function.py`, `match_object.py`) exige igualdade bit a bit, ignorando só
os campos que o linker preenche (`R_MIPS_26/HI16/LO16`).

**1. A primeira função idêntica.** `zeromem` da LibTomCrypt (`0x08AB85C4`, 112 B): **idêntica** com os
dois Sony em `-O3 -G0`; diferente em todos os outros níveis; o 4.0.4a nunca chega perto. A checagem
`li a2, 26` é a linha 26 do `zeromem.c`, o que bate com a LibTomCrypt **1.16/1.17**.

**2. A LibTomCrypt 1.17 inteira, compilada e casada por tamanho** (`0x08AB0000`–`0x08ACC368`): 19
funções reais idênticas, entre elas `der_decode_utctime` (3.292 B), `rsa_exptmod` (700 B) e
`cbc_decrypt` (488 B). `-O2` dá 3. Os quase-acertos explicam o resto:
- `sha1_process`: só o número de linha difere (`0xB8` no jogo, `0xB9` na 1.17). O código gerado é o
  mesmo; o `sha1.c` do jogo tem uma linha a menos;
- `twofish_ecb_encrypt/decrypt` (16 de 229 instruções): **o jogo usa `ext`** (extração de campo de
  bits do Allegrex) onde os compiladores disponíveis geram `srl`+`andi`. O compilador do jogo tem um
  suporte ao Allegrex **mais novo**, coerente com o `0x00030306` (GCC 3.3.6) que o jogo declara (P-100).

**3. Quanto código usa `ext`/`ins`:** só **253 de 15.826 funções do jogo (1,6%)**; 12% na região da
LibTomCrypt, 7% no runtime C++, 9% na libc. Nos outros ~98% o compilador disponível pode bastar.

**4. As bibliotecas pré-compiladas dos pacotes da Sony** (`match_sony_libs.sh`), funções idênticas:

| | 1.3.1 | **1.7.1** |
|---|---:|---:|
| libc | 445 | **571** de 673 |
| libstdc++ | 930 | **946** |
| libsupc++ | 91 | **95** |
| libgcc | 48 | **56** |

O **1.7.1** é o mais próximo do que o jogo linkou. **Validação cruzada:** das 170 exportações da
`sceLibc` nomeadas por SHA-1 (P-98), 101 também foram casadas por código, e **as 101 têm o mesmo
nome**. Além disso, 191 exportações sem nome ganharam nome pelo casamento, e em todas o SHA-1 do nome
casado bate com o NID. São três métodos independentes concordando, sem nenhum conflito.

**5. Resultado no Ghidra:** só entra casamento 1:1 (754 endereços; 183 ambíguos ficam de fora, ex.:
`atoi`/`atol`/`atoll`, que têm código idêntico). **1.067 funções com nome verificado** (eram 404),
1.171 fronteiras exatas conferidas, 90,4% do `.text` dentro de função.

**Notas de ambiente:**
- O `as` do pacote 1.7.1 do decomp.me é um arquivo de **0 bytes**. Usar o do 1.3.1 (binutils
  2.14+allegrex-vfpu), que é também o que o projeto psp-gcc 4.0.4a recomenda.
- Os psp-gcc 1.x são binários de **32 bits**: precisam de `libc6-i386`, e o `stat()` deles falha em
  `/mnt/d` ("Value too large for defined data type"). Compilar sempre a partir do disco Linux do WSL.

**O que falta para o jogo:** os casamentos acima são de C de terceiros. O código do jogo é C++ e não
tem fonte conhecido. As flags dele (pode não ser `-O3`) saem da primeira função do jogo decompilada à
mão e casada (próximo passo da Fase 1.4).

## P-102 — Flags do C++ do jogo: `-O2 -G0 -fno-exceptions -fno-rtti`; as 11 primeiras funções do jogo idênticas  ✅ 11/12/2026

Pacote T-01. Experimento em `experiments/cpp_flags/` (leia-me lá). Fecha a pergunta que o P-101 deixou
aberta: as bibliotecas de terceiros usam `-O3`, mas **o código do próprio jogo usa `-O2`**.

**1. Onze funções do jogo, escritas em C++ e idênticas ao EBOOT** (psp-gcc 1.7.1 e 1.3.1 dão o mesmo
resultado em todas):

| Endereço | Bytes | O que faz | `-O1` | **`-O2`** | `-O3` | `-Os` |
|---|---:|---|---|---|---|---|
| `0x088065DC` | 84 | guarda o vetor atual, grava um alvo novo, liga um flag | 19 | **igual** | 18 | 2 |
| `0x0880B5FC` | 40 | chamada virtual (slot 4) no objeto em +0x04 | 2 | **igual** | 3 | 2 |
| `0x0881B514` | 32 | repassa os argumentos com um callback fixo | 3 | **igual** | 2 | igual |
| `0x0881E2D4` | 40 | `percentual(achar(x)) < 40` | 2 | **igual** | igual | igual |
| `0x0881F1CC` | 40 | `percentual(achar(x)) < 20` | 2 | **igual** | igual | igual |
| `0x0881FE64` | 44 | `checar(achar(x), 3) <= 0` | 2 | **igual** | igual | igual |
| `0x0882C2C4` | 40 | construtor de classe com vtable `0x08B2E8D0` | 6 | **igual** | 5 | igual |
| `0x088386B0` | 40 | testa um bit num vetor de bits em +0x144 | 4 | **igual** | 9 | 4 |
| `0x0883B1F8` | 52 | `a * 100 / b` (0 se `a` é 0), divisão com checagem de zero | 14 | **igual** | 6 | igual |
| `0x0883DD94` | 92 | separa um número em dígitos decimais | 14 | **igual** | 15 | 11 |
| `0x08845D28` | 44 | põe um ponteiro na primeira vaga livre de 16 | 12 | **igual** | 2 | 9 |

(Números = instruções diferentes.) **Só `-O2` casa as onze.** `-O3` casa 3 (as chamadoras mais simples)
e `-Os` casa 6.

**2. As outras flags saem do próprio binário, não do código gerado destas funções:**
- **`-G0`:** nenhuma das 15.912 funções do código do jogo (lista do Ghidra) lê ou grava relativo a `$gp`
  (`tools/function_features.py`, marca `gp`: 0);
- **`-fno-exceptions`:** o código do jogo não tem FDE no `.eh_frame` (P-98);
- **`-fno-rtti`:** nas vtables usadas pelos construtores (`0x08B2E8D0`, `0x08B2E9A0`, `0x08B321A8`,
  `0x08B322A0`), a palavra antes do primeiro slot (o ponteiro para o `typeinfo`, no ABI do GCC 3) é **0**.
  Com RTTI ela apontaria para o `typeinfo` da classe.
As 11 funções continuam idênticas com `-fno-exceptions -fno-rtti` (nas funções folha e nas chamadas
simples essas flags não mudam o código).

**3. Como escrever para casar** (vale para toda a Fase 3):
- a ordem das atribuições no fonte aparece na ordem das gravações; o escalonador do `-O2` não reordena
  duas gravações de zero em campos vizinhos;
- construtores casam como **lista de inicialização na ordem de declaração** (das 121 ordens testadas
  para `0x0882C2C4`, a lista de inicialização e 7 ordens escritas no corpo casam);
- funções folha e métodos não virtuais podem ser escritos como funções livres com o `this` explícito: o
  código é o mesmo.

**4. O que não deu para separar:** psp-gcc 1.7.1 × 1.3.1 geram o mesmo código para as 11 funções. O
1.7.1 continua sendo o de referência pelo casamento das bibliotecas (P-101). Funções com `ext`/`ins` (250
das 15.912, 1,6%) continuam sem compilador que as gere (T-02).

**Reproduzir** (WSL, a partir de `rm3-decomp/`, com `base/` montada):

```
bash experiments/cpp_flags/run.sh
bash experiments/cpp_flags/run.sh -fno-exceptions -fno-rtti
py -X utf8 tools/function_features.py            # contagem por marca, inclusive gp = 0
```

As 11 funções entram em `progress/decompiled.csv`: são as primeiras do jogo decompiladas e casadas.

## P-103 — Mapa das unidades de compilação: o que o GCC 3.3 deixa no binário para cortar o `.text` em arquivos; 42 fins exatos, 282 blocos  ✅ 11/12/2026

Pacote T-03. Ferramenta `tools/unit_map.py`; resultado em `EBOOT_MAP.md` (gerado entre marcadores) e
`symbols/units.csv` (um bloco por linha).

**1. O que o compilador e o linker fazem** (psp-gcc 1.7.1 `-O2 -G0 -fno-exceptions -fno-rtti`, arquivo
de teste com objeto global, `switch`, string e `float`):
- **`_GLOBAL__I_<x>` é a última função do arquivo.** Antes dela vem
  `__static_initialization_and_destruction_0` (assinatura: `xori v0,a0,1` / `xori a1,a1,0xffff`). Se o
  arquivo tem destrutor global, `_GLOBAL__D_<x>` vem depois e vai para o `.dtors`. No EBOOT: 42 entradas
  no `.ctors`, **em ordem crescente** (é a ordem de link), 37 no código do jogo; 11 no `.dtors`, cada uma
  exatamente em `_GLOBAL__I_ + 0x20`. O Ghidra não criou 10 dessas funções (só o `.ctors`/`.dtors` aponta
  para elas).
- **Funções alinhadas em 4 bytes**, e a seção `.text` de cada objeto também: fronteira de arquivo não
  deixa preenchimento.
- **Strings e tabelas de `switch` vão para o `.rodata` (`.rdata`) do próprio arquivo.** Não há seção
  `.rodata.str*`: o compilador **não mescla strings entre arquivos**. Das 1.143 strings que o código usa,
  as 106 usadas por mais de uma função nunca estão dos dois lados de um fim de arquivo exato.
- **Constantes `float` vão para `.rodata.cst4`** (`double` para `.rodata.cst8`), que o linker mescla: o
  `1.0f` de `0x08B29980` serve 1.195 funções do binário inteiro. Cada constante fica no primeiro arquivo,
  na ordem de link, que a usa; logo o dono é o **primeiro** usuário.
- **O `.rodata` sai na mesma ordem de arquivos que o `.text`.**
- **Tabela de `switch`:** `lui`+`addiu` monta o endereço da tabela, depois `addu` com o índice e `lw`;
  as entradas apontam para dentro da própria função (393 achadas).
- **`assert`:** o `lui` do `__FILE__` fica na delay slot do desvio e o `addiu` no caminho de falha,
  depois do `jr ra`. Quem lê referências tem de seguir o desvio (foi assim que apareceu o usuário de
  `cStMBModel.cpp`, `0x089FF164`).

**2. Regras de corte** (corte = fronteira entre duas funções vizinhas; detalhes em `EBOOT_MAP.md`):
exato (`.ctors`/`.dtors`, troca de objeto casado, ou o único corte possível entre dois arquivos
conhecidos diferentes), cola (mesma string; entre duas funções do mesmo arquivo conhecido), ordem (o
`.rodata` dos dois lados se cruza), possível.

**3. Verificação:** as 206 fronteiras de objeto conhecidas nas bibliotecas, escondidas das regras:

| Regras | Recusadas (erro) |
|---|---:|
| strings, mesmo arquivo, ordem do `.rodata` (usadas) | **0** |
| + ordem do `.data` | 139 |
| + ordem do `.bss` | 158 |

`.data`/`.bss` não servem: o dono de um global não é o primeiro usuário (`_impure_ptr` é definido num
arquivo e usado por todos). **FDE também não marca fim de arquivo:** função com FDE não é do jogo
(P-102), mas o GCC 3.3 não emite FDE para função que não lança exceção, então há 122 trocas com/sem FDE,
várias no meio de um objeto casado.

**4. Resultado:**

| Medida | Valor |
|---|---:|
| Funções no `.text` (lista do Ghidra + 10 ctor/dtor) | 17.873 |
| Cortes exatos | 281 (42 por ctor/dtor, 206 por troca de objeto, 33 inferidos) |
| Cola / ordem / possível | 7.345 / 368 / 9.878 |
| Blocos (só arquivos inteiros) | 282, 38 com código do jogo |
| Átomos (dentro de um arquivo) | 10.160 |

- **Regiões:** jogo `0x08804040`–`0x08AB3600`, LibTomCrypt `0x08AB381C`–`0x08ABCB2C`, depois libstdc++,
  libsupc++, libm, libgcc, libc (newlib) até o fim. Sobram 10 trechos sem dono, todos entre bibliotecas.
  O maior tem 66 KB, logo depois da LibTomCrypt, quase sem FDE; provavelmente é a TomsFastMath (T-09).
- **O grosso do jogo é um bloco só:** o bloco 3 (`0x0881097C`–`0x089513DC`, 1,3 MB, 8.370 funções) não tem
  construtor estático dentro.
- **Os 8 caminhos de fonte do jogo estão posicionados:**
  - bloco 37: `sceio`, `umdio`, `FontCache` e `fcmd`;
  - bloco 35: `sh2`;
  - bloco 21: `cStMBModel`;
  - bloco 7: `nsv_cipher_twofish` e `nsv_cipher_rsa`. A string do `nsv_cipher_rsa` não é usada por código; o bloco sai da posição dela no `.rodata`.
- **O bloco 7 tem ~1 MB de `.rodata`** (`0x08B5A000`–`0x08C5A000`): dado binário, logo antes das strings
  do player de vídeo.

**5. Correção:** `__clear_cache` em `0x08804D7C` era casamento falso. É uma função vazia de 8 bytes
(`jr ra; nop`), igual a qualquer função vazia do jogo. `tools/eboot_labels.py` agora exige 12 bytes de um
casamento que nenhum NID confirma (o `toascii`, 8 bytes, fica: o NID confirma). Nomes 829 → 828, casadas
765 → 764.

**Reproduzir** (Windows ou WSL, a partir de `rm3-decomp/`, com `base/` montada):

```
py -3 -X utf8 tools/unit_map.py --validar
py -3 -X utf8 tools/unit_map.py --aplicar   # regrava symbols/units.csv e a seção do EBOOT_MAP.md
```

## P-104 — Marco M0: o EBOOT montado a partir do asm é idêntico ao original (SHA-256 `d87163b5…`)  ✅ 11/12/2026

Pacotes T-50 (configuração do `splat`), T-51 (build) e T-52 (conferência). Como montar:
`decomp/README.md`.

**1. A cadeia:**
- **`splat` 0.50.1 (plataforma `psp`):** um `.s` por bloco do `EBOOT_MAP.md` (285 arquivos de asm).
- **binutils 2.45:** `mipsel-linux-gnu-as -march=allegrex -mabi=32` e `ld`.
- **`tools/elf_pack.py`:** escreve o ELF no formato do PSP.
- **Conferência:** SHA-256. `configure.py` leva ~30 s e `ninja` ~5 s.

**2. O que foi preciso** (cada item é um erro que apareceu e como foi resolvido):
- **Montador.**
  - O `psp-as` 2.14 da Sony recusa `seb`, `ext` e `wsbh` nesta sintaxe, mesmo com `-march=allegrex`.
  - O binutils 2.45 com `-march=allegrex` monta todo o Allegrex, **menos a VFPU**.
  - Com `-mabi=eabi`, o gas não aceita `$t4`–`$t7` (usa os nomes do n32), então fica `-mabi=32`. O ABI do
    objeto não importa, porque o `elf_pack` escreve as flags do ELF.
- **VFPU:** as 487 instruções (6 arquivos) viram `.word` com o texto original em comentário
  (`tools/vfpu_words.py`, decidido pelo opcode dos bytes, não pelo nome).
- **Opções do `splat`.**
  - `add_set_gp_64: False`: o `.set gp=64` é recusado num processador de 32 bits.
  - `subalign: 4` e sem `ALIGN(16)` no fim das seções: o padrão (`SUBALIGN(16)`) deslocaria a `.lib.ent`,
    que começa em `0x08B2049C`.
- **Tabela de `switch` cortada.**
  - O `spimdisasm` juntou o `float` de `0x08CFDFC0` com a tabela de `switch` de `0x08CFDFC4` num símbolo
    só e cortou a tabela. O sintoma foi um `.L42400000` indefinido no link: `0x42400000` é o `float` 48.0.
  - Resolvido dando ao `splat` o que o `tools/unit_map.py` já sabe: as 393 tabelas de `switch` (início e
    tamanho) e as funções da lista do Ghidra, mais as 10 `_GLOBAL__I_`/`_D_` que o Ghidra não criou
    (`tools/splat_config.py` gera o `decomp/symbol_addrs.txt`).

**3. A forma do ELF do PSP** (o que o `elf_pack` reproduz; o `ld` sozinho não faz):
- **Segmento:** um `PT_LOAD` em `0x1000`.
  - vaddr `0x08804000`, filesz `0x596080`, memsz `0x11BB354`, RWX, alinhamento `0x1000`.
  - **`p_paddr` = `0x31E53C`, a posição do `.rodata.sceModuleInfo` no arquivo** (convenção do PSP).
- **Flags:** `e_flags` = `0x10A23001` (MIPS II | Allegrex | EABI32 | noreorder).
- **Seções:** cada uma na posição `0x1000 + (endereço − 0x08804000)`; os vãos (28, 48, 16 e 1 bytes) são
  zero.
- **`.shstrtab`:** guarda `.shstrtab` e os nomes na ordem da tabela, **sem os que são sufixo de outro**: o
  nome `.text` aponta para o fim de `.sceStub.text`. É a fusão de sufixos do GNU ld, então o original foi
  linkado por um GNU ld e depois teve os símbolos removidos.

**4. O que ainda não é asm:**
- **Bytes do jogo:** cerca de 89 KB (1,5% da imagem) entram como bytes de `decomp/assets/`: as tabelas de
  módulo do PSP (`.lib.ent*`, `.lib.stub*`, `.rodata.sce*`), o `.eh_frame` e o `.gcc_except_table`.
- **Strings:** ficam como `.word`, sem o adivinhador de strings, porque o jogo mistura EUC-JP e Shift-JIS.

**5. A conferência pega um byte:** trocar `addiu $sp, $sp, -0x10` por `-0x20` na primeira função faz o
`check` falhar com "`.text`: 1 bytes, primeiro em `0x08804040`".

**Reproduzir** (WSL, a partir de `rm3-decomp/`, com `base/` montada):

```
python3 decomp/configure.py
ninja -C decomp        # última linha: OK: build/EBOOT.elf é idêntico ao original
```

## P-105 — Primeiro C++ dentro do build: 12 funções do jogo compiladas pela cadeia da Sony, EBOOT ainda idêntico; objdiff a 100%  ✅ 11/12/2026

Pacote T-53 e início da Fase 3. As 11 funções do T-01 (P-102), mais a segunda cópia do construtor,
saem de `experiments/` e entram no build como `decomp/src/unknown/<endereço>.cpp`. Passo a passo em
`decomp/README.md`.

**1. Como um arquivo C/C++ entra no build:**
- **Recorte:** `progress/decompiled.csv` lista as funções decompiladas e o arquivo de cada uma. O
  `tools/splat_config.py` recorta cada arquivo de dentro do seu bloco de asm (um subsegmento `cpp`) e o
  asm que sobra continua como `<bloco>_<endereço>`. Não há `INCLUDE_ASM`: as funções ainda em asm ficam
  nos arquivos de asm.
- **Nomes:** C/C++ usa os nomes do `splat` (`func_XXXXXXXX`, `extern "C"`). Um membro de classe C++ tem
  nome "mangled"; para ele, `decomp/undefined_syms.txt` liga o nome do `splat` ao nome C++.
- **objdiff:** o `configure.py` gera uma segunda configuração do `splat` (`rm3_expected.yaml`) com só os
  trechos em C/C++ como asm, e o resto em binário. Os objetos montados dela são o *target* do
  `objdiff.json`. O relatório dá **12 funções, 588 bytes, 100%**.

**2. O que foi preciso** (cada item é um erro que apareceu):
- **O montador importa.** O código do psp-gcc 1.7.1 montado pelo binutils 2.45 muda 6 das 11 funções:
  - `move` vira `or` em vez de `addu`;
  - `break 7` vira `0x0007000D` em vez de `0x000001CD`.

  O código compilado tem de passar pelo montador da Sony (binutils 2.14), como no original. O asm do
  `splat` continua no 2.45: são dois montadores no mesmo build.
- **O montador da Sony não serve para o asm do `splat`.** Ele aceita `seb`, `ext` e a VFPU só com
  registradores numéricos (`seb $2,$4`) e não entende o `macro.inc` moderno. Por isso não há
  `INCLUDE_ASM`.
- **Binários de 32 bits no WSL.** O compilador da Sony falha com `EOVERFLOW` ("Value too large for
  defined data type") ao abrir arquivo em `/mnt/*`, ao ler da entrada padrão, e com a saída padrão
  apontando para o Windows. O `tools/psp_cc.sh` copia o fonte e o `include/` para uma pasta temporária
  no disco do Linux.
- **Tabela de símbolos.** O montador 2.14 grava o símbolo `FILE` (local) depois do `sh_info` que marca o
  fim dos locais. O `ld` moderno recusa ("local symbol at index 8 (>= sh_info of 8)").
  `tools/elf_fix_symtab.py` acerta o `sh_info` sem mudar índice nenhum.
- **Flag de máquina.** O `e_flags` da Sony para o Allegrex é `0x00A20000`, o mesmo do cabeçalho do
  EBOOT original. Para o binutils moderno, esse valor é outro processador ("mips:gs464"). O link usa
  `--no-warn-mismatch`; as flags do ELF final vêm do `elf_pack`.
- **Construtor em duas cópias.** O GCC 3.3 emite todo construtor duas vezes, com o mesmo código: C2
  (objeto-base) e depois C1 (objeto completo). Elas estão em `0x0882C2C4` e `0x0882C2EC`; um arquivo
  C++ com o construtor substitui as duas.
- **Símbolo da vtable.** O construtor grava `_ZTV + 8`: o primeiro slot fica 8 bytes depois do início
  da vtable, por causa do *offset-to-top* e do `typeinfo`, que é 0 com `-fno-rtti`. A vtable cujos
  slots começam em `0x08B2E8D0` tem `_ZTV` em `0x08B2E8C8`; com o endereço errado, o `check` acusou 2
  bytes no construtor.
- **Função nova.** Nos 8 bytes depois de `0x0883DD94` há uma função que o Ghidra não tinha
  (`0x0883DDF0`: `jr ra` / `addiu v0, zero, 0x83`). O tamanho exato das funções decompiladas agora vai
  para o `symbol_addrs.txt`.

**3. Ainda não suportado:** arquivo C/C++ com dados próprios (`.rodata`, `.data`, `.bss`). Os dados são um
bloco de asm por seção, então um arquivo compilado não pode acrescentar dados (pacote T-61).

**4. A conferência pega o C++:** trocar `< 40` por `< 41` em `0881E2D4.cpp` faz o `check` falhar com 1
byte em `0x0881E2F0`.

**Reproduzir** (WSL, a partir de `rm3-decomp/`):

```
python3 decomp/configure.py && ninja -C decomp
~/rm3-toolchain/bin/objdiff-cli report generate -p decomp -o /tmp/report.json
```

## P-106 — Dados por arquivo no build: arquivos C/C++ com strings, tabela de `switch` e global; 15 objetos da LibTomCrypt entram com o fonte original  ✅ 11/12/2026

Pacote T-61. O build segue idêntico com **27 arquivos C/C++ e 29 funções (7.312 bytes)**: 14 funções do
jogo em 12 arquivos e 15 objetos inteiros da LibTomCrypt 1.17, com o fonte da biblioteca sem nenhuma
alteração. O objdiff dá 29/29 funções a 100%.

**1. Como os dados de um arquivo acham o lugar** (sem declarar nada):
- O `configure.py` compila os arquivos C/C++ antes do `splat`.
- O `tools/splat_config.py` lê cada objeto (`tools/elf_obj.py`) e acha os dados no original:
  - **`.rodata`/`.data`:** o trecho cujos bytes são os do objeto, sem contar as palavras com relocação,
    a partir dos endereços dessa seção que o código original do mesmo trecho usa;
  - **`.bss`:** começa no menor endereço usado e tem de cobrir todos.

  Cada trecho vira um subsegmento do `splat` no lugar original, e o asm de dados é cortado em volta.
- Exemplos medidos:

  | Arquivo | Dados | Trecho |
  |---|---|---|
  | `zeromem.c` | `.rodata` 40 B (as duas strings do `assert`) | `0x08D39F80` |
  | `der_length_sequence.c` | `.rodata` 144 B (três strings + tabela de `switch`) | `0x08D3A07C` |
  | `unknown/08AAF3F8.cpp` | `.bss` 1 B (uma flag que só o par *get/set* usa) | `0x099AAF5C` |

**2. Nomes que o C usa sem definir saem do próprio original.**
- **Como:** em cada relocação do objeto para um símbolo indefinido, a instrução ou palavra original no
  mesmo lugar já tem o valor final. Para um `jal`, o alvo; para `%hi`/`%lo`, o par menos o adendo; para
  um dado, a palavra menos o adendo. O resultado vai para `build/undefined_syms_src.txt` e para o
  `symbol_addrs.txt`, então o asm passa a usar o nome real. Um nome com dois endereços para o build.
- **Resultado:** a LibTomCrypt chama `crypt_argchk` (`0x08AB63DC`) e os `der_length_*` pelos nomes de
  verdade, e a vtable do construtor de P-105 saiu sozinha em `0x08B2E8C8`.
- **A vtable é exportada:** esse endereço é a variável `alfa_947CEE69` do `EXP_ALFASYSTEM`. Os módulos
  de batalha usam a vtable dessa classe.

**3. Armadilhas de alinhamento:**
- **`.align` do `spimdisasm`.** Ele põe `.align 3` antes de tabela de `switch` e `double` quando a
  posição *relativa ao arquivo* é múltipla de 8. Num pedaço que começa em `0x08D3A10C` isso empurra os
  dados. Resolvido com `SYMBOL_ALIGNMENT_REQUIRES_ALIGNED_SECTION`, que o `splat` liga para o PS2 e não
  para o PSP (`tools/splat_psp.py`).
- **Alinhamento automático do gas.** O gas do MIPS alinha `.double` em 8 relativo ao começo da seção
  (+4 bytes no mesmo pedaço). Resolvido com `.align 0` depois de cada `.section` (`tools/asm_fixes.py`,
  que agora também faz o `.word` da VFPU).
- **Fim de dado em endereço ímpar.** Depois de um pedaço C/C++ que termina fora de um múltiplo de 4, o
  `ld` (`SUBALIGN(4)`) põe o pedaço seguinte no próximo múltiplo de 4; o asm tem de recomeçar ali.

**4. Fonte de terceiros:** o `__FILE__` dos `assert` vai para o `.rodata`, então a LibTomCrypt é
compilada com o caminho da árvore dela (`src/misc/zeromem.c`, via `tools/psp_cc.sh --nome`). Os
cabeçalhos originais ficam em `decomp/include/libtomcrypt/`.

**5. objdiff:** o objeto esperado de cada arquivo leva também os dados dele (`ld -r`). O `objdiff.json`
fixa `mips.abi=o32`: o objeto da Sony é EABI, e o registrador 11 se chama `a7` num lado e `t3` no outro.
Fixa também `functionRelocDiffs=none`: o C usa `.rodata+n` e nomes reais, o asm usa `jtbl_`/`func_`.

**6. Ainda não suportado (T-62):** constantes `float`/`double` (`.rodata.cst4`/`.cst8`, que o linker
original mesclou entre arquivos), construtores estáticos (`.ctors`/`.dtors`) e arquivo só de dados. O
`configure.py` para com uma mensagem clara.

**Reproduzir** (WSL, a partir de `rm3-decomp/`):

```
python3 decomp/configure.py && ninja -C decomp
~/rm3-toolchain/bin/objdiff-cli report generate -p decomp -o /tmp/report.json
```

## P-107 — Constantes `float` e construtores estáticos no build: 34 funções em C/C++, EBOOT idêntico; o GCC 3.3 não separa inicializador de agregado  ✅ 11/12/2026

Pacote T-62. Entram 5 funções do jogo, e o build segue idêntico com **31 arquivos e 34 funções em C/C++**
(19 do jogo, 15 da LibTomCrypt); o objdiff dá 34/34 a 100%.

**1. Constantes `float`: ficam onde o original as tem.**
- **O problema.** O GCC 3.3 põe cada constante em `.rodata.cst4` (`double` em `.cst8`), e o linker original
  mesclou as iguais entre arquivos (P-103).
- **A solução.** `tools/elf_cst_abs.py` roda depois de compilar (`psp_cc.sh --inicio`). Para cada par
  `%hi`/`%lo` que aponta para as constantes do próprio objeto:
  - lê o par original no mesmo lugar;
  - confere a instrução (fora o imediato) e o valor;
  - troca o alvo da relocação por um `D_<endereço>` externo, acrescentado à tabela de símbolos, com
    adendo zero.

  A cópia do objeto deixa de ser alocada e o linker a descarta.
- **Testes:**
  - `return 6.0f` (`0x08A67FA4`, constante em `0x08B2B150`, num arquivo bem anterior);
  - `o->m_10C = v; o->m_108 = 1.0f` (`0x0887CE58`);
  - um vetor com `0.03f` (`0x08947278`).
- **Erro de valor:** trocar `6.0f` por `7.0f` para o build com "vale 0000e040 no C e 0000c040 no
  original".
- **Por que não tirar a relocação:** remover a relocação e gravar o imediato dá os mesmos bytes, mas o
  objdiff não aceita `R_MIPS_NONE` e precisa de relocação dos dois lados.

**2. Construtor estático.**
- **O teste.** O fim do bloco 3 (`0x0895136C` + `_GLOBAL__I_` em `0x089513BC`) é
  `int g_08D9A3D0 = D_08D46CF0 + D_08D46CF4 + D_08D46D08 * 2 + 10;`. O bloco 4 termina com a mesma
  expressão sobre outros três globais: deve vir de um cabeçalho.
- **Como entra.** A entrada do objeto no `.ctors` tem de apontar para uma função do arquivo que esteja na
  tabela original. A tabela continua no asm, e a cópia do objeto é descartada.

**3. Mudanças no build:**
- **Lugar dos dados pelas relocações.** Cada seção de dados do objeto é posta pelo valor final que o
  original tem em cada relocação do código, menos o deslocamento dentro da seção. O critério anterior,
  "menor endereço usado", falhava quando o menor endereço era dado de outro arquivo.
- **Nomes sem declaração manual.**
  - O asm chama as funções globais do arquivo pelo nome que o objeto define, inclusive o nome C++ de um
    construtor.
  - As funções locais (`_GLOBAL__I_`, `static`) e os dados que o arquivo define ganham o nome do `splat`
    com o endereço do original.
  - O `decomp/undefined_syms.txt` manual deixou de existir.
- **Tabela de símbolos reordenada.** O montador 2.14 põe funções locais (como `_GLOBAL__I_`) depois dos
  globais. `tools/elf_fix_symtab.py` reordena os símbolos e remapeia as relocações.

**4. Lições para decompilar:**
- **O GCC 3.3 não separa o inicializador de um agregado.** Basta um membro não constante para o objeto
  *inteiro* ser inicializado na partida e ir para o `.bss`.
- **Pista em aberto:** o global de `0x08D83028`, no fim do bloco 32, tem as partes estáticas no `.data` e
  só os dois nomes gravados na partida. Então o fonte original não é um inicializador simples; talvez uma
  atribuição feita pelo construtor inline de outro objeto.
- **Correção à lição do T-01** ("a ordem do fonte é a ordem das gravações"): com `float`, o escalonador
  usa a última gravação para encher o delay slot. `x, y, z` no fonte sai como `x, z, y`.
- **COMDAT.** O bloco 36 tem destrutores `inline` emitidos fora de linha dentro do código do arquivo:
  seções COMDAT (`.gnu.linkonce`), que o linker deduplicou entre arquivos. É o pacote T-63, junto com
  arquivos só de dados.

**Reproduzir** (WSL, a partir de `rm3-decomp/`):

```
python3 decomp/configure.py && ninja -C decomp
~/rm3-toolchain/bin/objdiff-cli report generate -p decomp -o /tmp/report.json
```

## P-108 — Seções COMDAT e arquivos só de dados no build: o jogo foi compilado com `-ffunction-sections`; 42 funções em C/C++, EBOOT idêntico  ✅ 11/12/2026

Pacote T-63. Entram as 8 funções do fim do bloco 36 (`0x08A98A2C`–`0x08A98B30`) e o primeiro arquivo só de
dados (`crypt_cipher_descriptor.c` da LibTomCrypt). O build segue idêntico com **33 arquivos e 42 funções em
C/C++** (27 do jogo, 15 da LibTomCrypt); o objdiff dá 42/42 a 100%.

**1. O C++ do jogo foi compilado com `-ffunction-sections`** (complementa P-102).
- **A pista.** O fim do bloco 36 é um arquivo com um global de uma classe cujos destrutores e virtuais são
  todos `inline`. A ordem no original é:
  1. o inicializador estático (`__static_initialization_and_destruction_0`, `0x08A98A2C`, 0x4C B);
  2. as cópias fora de linha dos destrutores D1 e D0 da subclasse e dos seus três virtuais
     (`0x08A98A78`–`0x08A98AF0`);
  3. `_GLOBAL__I_` (`0x08A98AF0`) e `_GLOBAL__D_` (`0x08A98B10`).
- **Por que isso prova a flag.** O GCC 3.3 põe o inicializador e os `_GLOBAL__` na mesma `.text`, e cada
  cópia inline numa `.gnu.linkonce.t.<nome>`. Sem a flag, a `.text` é uma seção só, e o linker nunca a
  corta: o inicializador e o `_GLOBAL__I_` ficariam vizinhos. Com `-ffunction-sections`, cada função é uma
  `.text.<nome>`, e as seções saem na ordem em que o compilador as emite: a mesma do original, função por
  função, com os mesmos tamanhos.
- **Não muda o código.** Os 31 arquivos que já estavam no build continuam idênticos com a flag. O
  `configure.py` passa a usá-la no C++ do jogo; a LibTomCrypt continua sem ela.

**2. Seções COMDAT.**
- **O que o arquivo emite.** Uma classe sem função-chave (todos os virtuais `inline` ou puros) tem a vtable
  emitida como cópia em cada arquivo que a usa (`.gnu.linkonce.r.<_ZTV…>`, no `.rodata`), junto com os
  destrutores e virtuais que ela referencia (`.gnu.linkonce.t.<nome>`). O linker original manteve só a
  primeira cópia, na ordem de link.
- **No arquivo de teste:**

  | Cópia | Onde o original a manteve |
  |---|---|
  | D1, D0, `v2`, `v3`, `v4` de `Unk08D33868` (a subclasse) | dentro do próprio arquivo |
  | D1 e D0 de `Unk08D05550` (a base) | no bloco 35, `0x08A603F4` e `0x08A60404` |
  | as duas vtables | `0x08D05548` e `0x08D33860`, no `.rodata` |

- **`tools/elf_comdat.py`** roda depois de compilar (`psp_cc.sh --inicio/--fim`), antes do
  `elf_cst_abs.py`.
  - **Busca.** Procura as escolhas de cópias mantidas cujos bytes (fora as palavras com relocação)
    reproduzem `[--inicio, --fim)`, com as seções na ordem do objeto.
  - **Desempate pelas relocações.** Cada chamada ou slot de vtable para uma cópia mantida tem de apontar
    para ela no original; para uma descartada, para fora do arquivo. Os dados COMDAT entram nessa
    conferência no lugar que o código dá a eles.
  - **No teste, 3 escolhas batem só pelos bytes,** porque `Unk08D05550::~Unk08D05550` e
    `Unk08D33868::~Unk08D33868` têm o mesmo código: as duas só gravam a vtable da base. Os slots da vtable
    da base no original (D1 → `0x08A603F4`) eliminam duas. A escolha tem de ser única; senão o build para
    e lista as candidatas.
- **O que muda no objeto.**
  - **Cópia de código mantida:** passa a se chamar `.text.<nome>`, como as outras funções do arquivo.
  - **Cópia descartada:** vira `.comdat_descartada<nome>`, sem `SHF_ALLOC`. Os símbolos dela viram globais
    indefinidos com o mesmo nome, e o `splat_config.py` lê o endereço deles no original, como qualquer
    símbolo de fora.
  - **Dados COMDAT (vtables):** são sempre descartados e ficam no asm do `.rodata`, como as constantes
    `float` do P-107. Os bytes são conferidos.
- **Por que renomear.** Cada problema abaixo apareceu nos testes:
  - o `ld` põe uma seção que o linker script pede pelo nome mesmo sem `SHF_ALLOC`: as cópias descartadas
    entraram no meio do código e deslocaram o EBOOT inteiro;
  - o objdiff pareia `.text.*` com o asm de referência, mas não `.gnu.linkonce.t.*` (5 das 8 funções
    ficaram de fora até a troca de nome);
  - o `ld` moderno deduplica `.gnu.linkonce.*` pelo nome entre objetos.
- **Erro de código:** trocar o corpo de `v4` faz o `elf_comdat.py` parar com "nenhuma escolha de cópias
  COMDAT reproduz o original".

**3. Arquivo só de dados.**
- **O problema.** Sem código, nada diz onde os dados ficam.
- **A solução.** Uma linha do `progress/decompiled.csv` com endereço fora do `.text` é uma **âncora**: dá o
  endereço e o tamanho de uma seção de dados do arquivo. A mesma âncora serve para dados de um arquivo
  com código que o código não usa.
- **O teste.** `crypt_cipher_descriptor.c`, o fonte original da LibTomCrypt 1.17, só define
  `cipher_descriptor[32]`: 3.072 B, tudo zero, no `.bss`. A âncora é `0x099AD41C,3072`.
- **A conferência.** Outro arquivo que usa o dado pelo nome tem de concordar com a âncora. Com a âncora em
  `0x099AD420`, o build para com: "`cipher_descriptor`: `cbc_decrypt+0x84` usa `0x099AD41C` no original,
  mas o arquivo que o define o põe em `0x099AD420`". Um tamanho errado também para o build.
- **Ainda não suportado:** símbolo `COMMON` (uma definição sem inicializador, como `ltc_math_descriptor
  ltc_mp;` em `crypt_ltc_mp_descriptor.c`). Ele não está em seção nenhuma, então a âncora não o alcança.

**4. Mudanças no build:**
- **Linker script.** Cada objeto C/C++ entra com `(.text .text.*)`, na ordem do objeto. O `configure.py`
  reescreve o `(.text)` que o `splat` gera.
- **Várias seções de código.** O `splat_config.py`, o `elf_cst_abs.py` e o `elf_obj.py` (novo
  `Objeto.codigo()`) tratam o código como uma lista de seções, cada uma no seu lugar.
- **Funções que o Ghidra não separou.** As cópias COMDAT estavam coladas em `func_08A98A2C`. Agora toda
  linha do `decompiled.csv` no `.text` vira função no `symbol_addrs.txt` e conta no `progress.py`.

**5. Lições para decompilar:**
- **Construtor.** Para o construtor da subclasse sair expandido no inicializador, como no original, ele tem
  de estar escrito na classe (`Unk08D33868() {}`). O construtor implícito sai como `jal` para uma cópia
  COMDAT.
- **Destrutor.** Com `virtual ~Unk08D33868() {}` escrito, o GCC emite D1 antes de D0, como no original. Com
  o implícito, emite D0 antes.
- **Nomes de graça.** O `operator delete` (`_ZdlPv`, `0x08804858`) ganhou o nome real só por ser chamado
  pelo D0. Os slots puros da base apontam para `__cxa_pure_virtual`, em `0x08AED5E0`.

**Reproduzir** (WSL, a partir de `rm3-decomp/`):

```
python3 decomp/configure.py && ninja -C decomp
~/rm3-toolchain/bin/objdiff-cli report generate -p decomp -o /tmp/report.json
python3 tools/elf_comdat.py --help
```

## P-NOVO — O compilador original separa o inicializador de um agregado com campos não constantes; o psp-gcc 1.7.1 não. E um `operator new` de classe declarado `throw()`  ✅ 11/12/2026

Pacote T-129 (bloco 29). Entram 5 das 7 funções do bloco (952 de 1.200 B) e a tabela de dados dele.

**1. A tabela de `0x08D82E28`.**
- **O que é.** Três registros de 16 B, `{rótulo, função, arg, texto}`. É o menu que `func_08A57288` mostra
  (`func_08A558F4`). Os rótulos e os textos vêm de 4 ponteiros para strings de outro arquivo
  (`D_08D65838`, `…3C`, `…40`, `…44`), cada um um global separado (cada carga tem seu `%hi/%lo`).
- **O que o original faz.** O resto da tabela é estático no `.data`: as funções `0x08A56F70`,
  `0x08A570FC` e `0x08A55778`, e os zeros. O inicializador estático (`0x08A573A8`) grava só os 4 campos
  que vêm do outro arquivo.
- **O que o psp-gcc 1.7.1 faz** com o inicializador natural
  (`{ D_08D65838, func_08A56F70, 0, D_08D65840 }, …`): manda a tabela inteira para o `.bss` e grava os 12
  campos na partida. É a lição do P-107.
- **A hipótese do objeto vazio foi descartada.** Uma tabela estática mais um objeto vazio, cujo construtor
  `inline` grava os 4 campos, gera o inicializador **instrução por instrução**, com os mesmos
  registradores. Mas esse objeto ocupa 1 B de `.bss` (4 com alinhamento), e o original não tem esse
  espaço. Na região do `.bss` dos arquivos vizinhos, toda palavra tem dono: `0x08D9C75C` é do bloco 30
  (que grava nele no construtor), `0x08D9C760` e `0x08D9C768` do bloco 31, `0x08D9C764` do bloco 32.
- **Conclusão.** O fonte é o inicializador natural, e o compilador original o separa em parte estática
  e parte dinâmica. É o que o GCC faz a partir da `split_nonconstant_init` (GCC 3.4/4.0). O jogo declara
  o compilador 3.3.6 (`0x00030306`), mais novo que o 3.3.3 do psp-gcc 1.7.1. Isso se soma ao `ext`/`ins`
  do T-02: os dois apontam para o mesmo compilador que falta.
- **Fecha a pista do P-107.** O global de `0x08D83028` (bloco 32) tem o mesmo padrão: as funções estáticas
  no `.data`, só os nomes gravados na partida.
- **No build.** A tabela entra só com a parte estática, que é o que o `.data` original tem. O inicializador
  e o `_GLOBAL__I_` (`0x08A573A8`–`0x08A57420`) ficam em asm. O fonte provável está em
  `#ifdef NON_MATCHING` em `decomp/src/unknown/08A56F70.cpp`.

**2. `operator new` de classe declarado `throw()`.**
- **O que o original faz.** `new Unk08D05260(…)` aloca com `0x08AAF780` e testa o ponteiro nulo **logo
  depois**, antes de avaliar os argumentos do construtor.
- **O que o psp-gcc 1.7.1 faz** com o `operator new` comum: avalia os argumentos, chama o construtor sem
  testar e só depois testa.
- **A explicação.** O GCC só testa antes quando o `operator new` não pode lançar exceção. Declarar
  `static void* operator new(unsigned int) throw();` na classe dá o código do original, e o nome mangled
  sai em `0x08AAF780`. É um alocador da classe, não o global: o `operator delete` global é `0x08804858`, e
  os destrutores D0 dessas classes chamam `0x08AAF7DC`.

**3. Lições para decompilar:**
- **Ponteiro da base.** `Base* p = new Derivada(…)` converte o ponteiro com um teste de nulo a mais e muda
  a ordem dos blocos. Com `Derivada* p` sai como no original.
- **Inversão de `if`.** O GCC 3.3 põe o ramo `then` em linha. Se o original tem em linha o que o C pôs
  fora, inverta a condição.

**Reproduzir** (WSL, a partir de `rm3-decomp/`):

```
python3 decomp/configure.py && ninja -C decomp
~/rm3-toolchain/bin/objdiff-cli report generate -p decomp -o /tmp/report.json
```

## P-NOVO — 1.081 funções de 28 B são thunks de herança múltipla, que o psp-gcc 1.7.1 emite como função comum: não se decompilam, saem da classe  ✅ 14/12/2026

Pacote T-64 (LLM local). Achado ao montar a fila do laço: em ordem de tamanho, ela chegaria a centenas de
funções iguais a esta, mudando só o destino do `jal` e o `N`:

```
addiu $sp, $sp, -0x10
sw    $ra, 0x0($sp)
jal   <método>
addiu $a0, $a0, -N      # no delay slot: o this diminuído do deslocamento da base
lw    $ra, 0x0($sp)
jr    $ra
addiu $sp, $sp, 0x10
```

**1. Quantas são, e quem aponta para elas.**
- Das funções do jogo ainda em asm, **1.227** têm esse formato. Com `N` **negativo**, são **1.081**, e
  **todas** (100%) são apontadas por uma palavra do `.rodata`/`.data` do original: são slots de vtable.
- Com `N` positivo são 146, e só 17 (11%) são apontadas por dados. Essas são, quase todas, funções comuns
  que chamam um método de um membro (`this->m_50.f()`), que o GCC 3.3 também não transforma em salto.
- O deslocamento mais comum é `-0xAC` (769 funções), depois `-0x100` (130) e `-0x140` (76).

**2. O que o compilador faz.** Uma classe com duas bases polimórficas, que sobrescreve um virtual da
segunda base, compilada com as flags do jogo (P-102, P-108):

```cpp
struct A { virtual void f(); int a[42]; };
struct B { virtual void g(); int b; };
struct C : A, B { virtual void g(); int c; };
void C::g() { c = 1; }
```

gera, além de `_ZN1C1gEv`, o thunk `_ZThn172_N1C1gEv` em `.gnu.linkonce.t._ZThn172_N1C1gEv`: as mesmas 7
instruções, com `addiu $a0, $a0, -0xAC` (172 = o deslocamento de `B` dentro de `C`). O psp-gcc 1.7.1 não
escreve o thunk como um salto com o `this` ajustado: emite uma função comum, com quadro e `jal`.

**3. Consequências.**
- **Não se escreve um thunk à mão.** Escrito como `func_X` que chama `func_Y(this - 0xAC)`, ele casaria
  byte a byte e enganaria quem viesse depois: o fonte original não tem essa função. O thunk sai sozinho
  quando a hierarquia da classe é declarada e o virtual é definido, como cópia COMDAT, que o build já
  trata (P-108).
- **Cada thunk é uma pista de tipo.** O `N` é o deslocamento de uma base dentro da classe, e o slot que
  aponta para ele está na vtable secundária dessa base.
- **A fila do laço os deixa de fora** (`tools/llm_decomp.py fila`, função `eh_thunk`; `--com-thunks`
  inclui). A auditoria (`tools/llm_audit.py`) avisa quando qualquer candidato é apontado por dados do
  original. Das 1.269 funções de 8 B ainda em asm, 87 (6%) são apontadas assim.

**Reproduzir** (WSL, a partir de `rm3-decomp/`, com `decomp/configure.py` já rodado):

```
~/rm3-venv/bin/python tools/llm_decomp.py fila --n 0 --max 64                 # 4.945 funções
~/rm3-venv/bin/python tools/llm_decomp.py fila --n 0 --max 64 --com-thunks    # 6.026: 1.081 thunks
```

O teste do item 2: salvar a classe num `.cpp` numa pasta temporária do Linux, compilar com
`bash tools/psp_cc.sh t.o t.cpp -O2 -G0 -fno-exceptions -fno-rtti -ffunction-sections` e listar as seções do
objeto com `python3 tools/elf_obj.py t.o`: aparece `.gnu.linkonce.t._ZThn172_N1C1gEv`, de 28 B, com uma
relocação (o `jal`).
