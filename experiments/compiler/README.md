# Experimento: identificar o compilador (Fase 1.4, P-101)

Roda no WSL, a partir de `rm3-decomp/`. Precisa de `~/rm3-toolchain/` (psp-gcc 1.3.1, 1.7.1, 4.0.4a)
e `~/rm3-venv/` (ver `00_READ_FIRST.md`), mais `libc6-i386`.

| Arquivo | O que faz |
|---|---|
| `compilers.sh` | configuração comum: montador da Sony para todos, `CC[sony-1.3.1|sony-1.7.1|gcc-4.0.4a]` |
| `test_compilers.sh <árvore> <fonte> <função> <endereço> <bytes>` | uma função × 3 compiladores × 5 otimizações |
| `match_library.sh <árvore> <versão> <-Ox> <de> <até> <saida.csv>` | compila todos os `.c` de uma árvore e casa por tamanho |
| `ltc_run.sh` | a rodada da LibTomCrypt 1.17 que está em `resultados/ltc_*.csv` |
| `ltc_variants.sh <versão> <arquivos>` | testa opções de configuração da LibTomCrypt |
| `match_sony_libs.sh <1.3.1|1.7.1>` | casa libc/libm/libstdc++/libsupc++/libgcc pré-compiladas → `resultados/libs_*.csv` |
| `fetch_third_party.py` | baixa a LibTomCrypt 1.17 (SHA-256 fixo) para `third_party/` (ignorado no git) |
| `minimal_libc/` | cabeçalhos mínimos (só declarações) para compilar código de terceiros |
| `ltc/` | o primeiro teste: `zeromem.c` original + cabeçalho mínimo |

Os `resultados/*.csv` alimentam `tools/eboot_labels.py` (nomes por casamento 1:1).

Exemplo, a primeira função idêntica:

```
bash experiments/compiler/test_compilers.sh experiments/compiler/ltc src/misc/zeromem.c zeromem 0x08AB85C4 112
```
