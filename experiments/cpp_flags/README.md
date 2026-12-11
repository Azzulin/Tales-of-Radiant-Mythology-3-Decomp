# Experimento: as flags do C++ do jogo (T-01)

Roda no WSL, a partir de `rm3-decomp/`, com o mesmo ambiente de `experiments/compiler/` (`~/rm3-toolchain/`,
`~/rm3-venv/`, `libc6-i386`). Resultado registrado no **P-102** (`docs/FINDINGS.md`).

**Resultado:** o código C++ do próprio jogo foi compilado com **`-O2 -G0 -fno-exceptions -fno-rtti`**
(psp-gcc da Sony, GCC 3.3.3). As 11 funções de `src/` saem idênticas ao EBOOT em `-O2`, e só em `-O2`.

| Arquivo | O que é |
|---|---|
| `candidates.txt` | uma linha por função: fonte, símbolo, endereço no EBOOT, bytes |
| `run.sh [flags extras]` | compila cada candidata com psp-gcc 1.7.1 e 1.3.1 em `-O1`/`-O2`/`-O3`/`-Os` e compara com `tools/compare_function.py` |
| `src/*.cpp` | as funções do jogo escritas em C++, cada uma com o endereço e o que faz |

```
bash experiments/cpp_flags/run.sh                              # a matriz
bash experiments/cpp_flags/run.sh -fno-exceptions -fno-rtti    # com as flags do jogo: o mesmo resultado
CAND=outra_lista.txt bash experiments/cpp_flags/run.sh         # outra lista de candidatas
```

Saída: uma linha por função, com as combinações que deram `IGUAL` e, para as outras, quantas
instruções diferem. Para ver a diferença instrução por instrução, compilar uma vez e rodar
`tools/compare_function.py` sem `--quieto`.

**Como as candidatas foram escolhidas:** `tools/function_features.py` marca cada função pelo que o código
usa (folha ou não, `ext`/`ins`, branch-likely, divisão, VFPU...). Foram escolhidas funções de formatos
diferentes, porque formatos diferentes separam melhor os níveis de otimização: acesso a vetor de bits,
laço com saída antecipada, divisão com checagem de zero, divisão por constante, construtor com vtable,
cópia de campos (sensível ao escalonamento), chamada virtual e chamadas simples.

**O que aprendemos sobre escrever as funções:**
- a ordem das atribuições no fonte aparece na ordem das gravações (a cópia de campos só casa com os
  dois zeros na ordem certa);
- o construtor casa como **lista de inicialização na ordem de declaração dos membros**; a maioria das
  ordens escritas no corpo não casa;
- `*out = value % 10; out++; value /= 10;` casa; juntar `%` e `/=` numa expressão só, não.

A pasta `try/` (variantes geradas durante a busca) é local e não vai para o git.

**Desde 11/12/2026 as 11 funções estão no build de verdade**, em `decomp/src/unknown/<endereço>.cpp`
(com a segunda cópia do construtor, `0x0882C2EC`), e o `progress/decompiled.csv` aponta para lá. Este
experimento fica como o registro de como as flags foram achadas: `run.sh` continua rodando com os
fontes de `src/`.
