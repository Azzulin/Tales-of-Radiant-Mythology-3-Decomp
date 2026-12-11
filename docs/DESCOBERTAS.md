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
`py -X utf8 ferramentas/eboot_levantamento.py base/EBOOT.elf`, que confere o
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

**Importações:** 178 bibliotecas: 25 da Sony (lista no `LEVANTAMENTO.md` da decomp) e 153 de
módulos do próprio jogo, uma função de cada `battle_prx` (`cless`, `rubia`, `daos`, `bom105`...).

**Exportações e NIDs.** `EXP_ALFASYSTEM` exporta **2.921 funções e 112 variáveis** (endereços
`0x08808C1C`–`0x08AB356C`, todas distintas): a API que os módulos de batalha chamam (P-39.2 contou
968 em uso). `sceLibc` exporta 469 funções e 18 variáveis, e **o NID de exportação é o SHA-1 do nome**
(4 primeiros bytes, little-endian): um dicionário de nomes da newlib resolveu **170 das 487** com
endereço (`memset` = `0x08B0DC84`, `qsort` = `0x08B111C0`, `strstr` = `0x08B15F9C`...). O mesmo
dicionário não resolve nenhum NID de `EXP_ALFASYSTEM`, como esperado: são nomes do jogo.

**O que isto muda:** antes de abrir o Ghidra já há ~3.700 entradas de função com endereço exato,
170 com nome, 784 fronteiras exatas (da biblioteca C++, ver a correção no P-99) e 42 marcos de unidade de compilação. O plano que usa isso está
em `PLANO_DE_ACAO.md`.

---

## P-99 — Primeira análise no Ghidra: 18 mil funções, toda importação da Sony nomeada, e a fronteira que o Ghidra erra  ✅ 11/12/2026

Ghidra 12.2 + `ghidra-allegrex` v21.6 sobre `base/EBOOT.elf` (SHA-256 `d87163b5…`, o
LIMPO cortado no `elf_size`). Reproduzir: `00_LEIA_PRIMEIRO.md`, seção "Do zero".

**Contagem.** A análise automática acha **17.057 funções** e decodifica 98,6% do `.text`. Com os
rótulos de `simbolos/eboot.csv` aplicados (`Rm3AplicaRotulos.java`), são **18.257** (17.865 no
`.text`) e 89,8% do `.text` fica dentro de corpo de função. A estimativa por prólogo do P-98
(16.356) estava no lugar certo.

**Nomes.** O `ghidra-allegrex` não traz banco de NID. O PPSSPP traz: cada função do sistema que ele
emula está registrada com NID e nome em `Core/HLE/*.cpp`. `ferramentas/nids_ppsspp.py`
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

Experimento em `experimentos/compilador/` (leia-me lá). Compiladores testados: psp-gcc
**1.3.1** e **1.7.1** da Sony (GCC 3.3.3 + Allegrex 2.2.1 / 2.2.2, do decomp.me) e **4.0.4a**. O
comparador (`ferramentas/compara_funcao.py`, `casa_objeto.py`) exige igualdade bit a bit, ignorando só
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

**4. As bibliotecas pré-compiladas dos pacotes da Sony** (`casa_libs_sony.sh`), funções idênticas:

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
