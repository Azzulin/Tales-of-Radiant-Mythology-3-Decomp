#!/usr/bin/env python3
"""Corrige o `sh_info` do `.symtab` dos objetos que o montador da Sony (binutils 2.14) grava (Fase 3).

O montador antigo põe o símbolo `FILE` (local) no fim da tabela, depois de marcar em `sh_info` que os
locais acabaram antes dele. O `ld` 2.14 aceitava; o `ld` moderno recusa ("local symbol at index N (>=
sh_info of N)"). Quando todos os locais vêm antes de todos os globais, basta acertar o `sh_info` para o
primeiro global: nenhum índice muda, então as relocações continuam valendo. Se houver local depois
de global, a ferramenta para com erro em vez de reordenar.

    python3 tools/elf_fix_symtab.py objeto.o [...]   # altera no lugar; rodar de novo não muda nada

Só biblioteca padrão. Chamado por tools/psp_cc.sh.
"""
import struct
import sys

SHT_SYMTAB = 2
STB_LOCAL = 0


def corrigir(caminho):
    d = bytearray(open(caminho, 'rb').read())
    if d[:4] != b'\x7fELF' or d[4] != 1 or d[5] != 1:
        sys.exit(f'{caminho}: não é ELF de 32 bits little-endian')
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, shnum = struct.unpack_from('<HH', d, 0x2E)
    for i in range(shnum):
        h = shoff + i * shentsize
        tipo, = struct.unpack_from('<I', d, h + 4)
        if tipo != SHT_SYMTAB:
            continue
        off, tam, _link, info, _al, ent = struct.unpack_from('<IIIIII', d, h + 16)
        binds = [d[off + k * ent + 12] >> 4 for k in range(tam // ent)]
        ultimo_local = max(k for k, b in enumerate(binds) if b == STB_LOCAL)
        primeiro_global = next((k for k, b in enumerate(binds) if b != STB_LOCAL), len(binds))
        if ultimo_local > primeiro_global:
            sys.exit(f'{caminho}: símbolo local {ultimo_local} depois do global {primeiro_global}; '
                     'precisa reordenar (não implementado)')
        if info != primeiro_global:
            struct.pack_into('<I', d, h + 28, primeiro_global)
            open(caminho, 'wb').write(d)
            return info, primeiro_global
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for c in sys.argv[1:]:
        corrigir(c)


if __name__ == '__main__':
    main()
