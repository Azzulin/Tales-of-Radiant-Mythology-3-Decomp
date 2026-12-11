# Experimento: identificar o compilador (Fase 1.4, P-101)

Roda no WSL, a partir de `rm3-decomp/`. Precisa de `~/rm3-toolchain/` (psp-gcc 1.3.1, 1.7.1, 4.0.4a)
e `~/rm3-venv/` (ver `00_LEIA_PRIMEIRO.md`), mais `libc6-i386`.

| Arquivo | O que faz |
|---|---|
| `compiladores.sh` | configuração comum: montador da Sony para todos, `CC[sony-1.3.1|sony-1.7.1|gcc-4.0.4a]` |
| `testa_compiladores.sh <árvore> <fonte> <função> <endereço> <bytes>` | uma função × 3 compiladores × 5 otimizações |
| `casa_biblioteca.sh <árvore> <versão> <-Ox> <de> <até> <saida.csv>` | compila todos os `.c` de uma árvore e casa por tamanho |
| `rodada_ltc.sh` | a rodada da LibTomCrypt 1.17 que está em `resultados/ltc_*.csv` |
| `variantes_ltc.sh <versão> <arquivos>` | testa opções de configuração da LibTomCrypt |
| `casa_libs_sony.sh <1.3.1|1.7.1>` | casa libc/libm/libstdc++/libsupc++/libgcc pré-compiladas → `resultados/libs_*.csv` |
| `baixa_terceiros.py` | baixa a LibTomCrypt 1.17 (SHA-256 fixo) para `terceiros/` (ignorado no git) |
| `libc_minima/` | cabeçalhos mínimos (só declarações) para compilar código de terceiros |
| `ltc/` | o primeiro teste: `zeromem.c` original + cabeçalho mínimo |

Os `resultados/*.csv` alimentam `ferramentas/rotulos_eboot.py` (nomes por casamento 1:1).

Exemplo, a primeira função idêntica:

```
bash experimentos/compilador/testa_compiladores.sh experimentos/compilador/ltc src/misc/zeromem.c zeromem 0x08AB85C4 112
```
