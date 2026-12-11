#!/usr/bin/env python3
"""Roda o splat com o ajuste do spimdisasm que o PSP precisa (T-61). Mesmos argumentos do splat:

    python3 tools/splat_psp.py split decomp/rm3.yaml

O spimdisasm põe `.align 3` antes de tabelas de `switch` e `double` quando a posição relativa ao
começo do arquivo de asm é múltipla de 8. Com o `.rodata` dividido em pedaços (um por arquivo C/C++),
um pedaço pode começar num endereço que não é múltiplo de 8, e aí o `.align` empurra os dados: o primeiro
teste do T-61 saiu 8 bytes maior. `SYMBOL_ALIGNMENT_REQUIRES_ALIGNED_SECTION` faz o spimdisasm só alinhar
quando o endereço real já está alinhado, como o próprio splat faz para o PS2.
"""
import runpy
import sys

import spimdisasm

spimdisasm.common.GlobalConfig.SYMBOL_ALIGNMENT_REQUIRES_ALIGNED_SECTION = True
sys.argv = ['splat'] + sys.argv[1:]
runpy.run_module('splat', run_name='__main__', alter_sys=True)
