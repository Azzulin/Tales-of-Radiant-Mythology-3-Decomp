#!/usr/bin/env python3
"""Corrige o `sh_info` do `.symtab` dos objetos que o montador da Sony (binutils 2.14) grava (Fase 3).

O montador antigo põe símbolos locais depois dos globais (o `FILE`, e as funções locais que o GCC emite
no fim do arquivo, como `_GLOBAL__I_`) e marca em `sh_info` um fim de locais que não confere. O `ld` 2.14
aceitava; o `ld` moderno recusa ("local symbol at index N (>= sh_info of N)"). A ferramenta reordena a
tabela (locais primeiro, na ordem em que estavam, depois os globais), remapeia o índice do símbolo em
toda relocação e acerta o `sh_info`.

    python3 tools/elf_fix_symtab.py objeto.o [...]   # altera no lugar; rodar de novo não muda nada

Só biblioteca padrão. Chamado por tools/psp_cc.sh.
"""
import struct
import sys

SHT_SYMTAB, SHT_REL = 2, 9
STB_LOCAL = 0


def corrigir(caminho):
    d = bytearray(open(caminho, 'rb').read())
    if d[:4] != b'\x7fELF' or d[4] != 1 or d[5] != 1:
        sys.exit(f'{caminho}: não é ELF de 32 bits little-endian')
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, shnum = struct.unpack_from('<HH', d, 0x2E)
    hdr = [shoff + i * shentsize for i in range(shnum)]
    tab = next((h for h in hdr if struct.unpack_from('<I', d, h + 4)[0] == SHT_SYMTAB), None)
    if tab is None:
        return None
    off, tam, _link, info, _al, ent = struct.unpack_from('<IIIIII', d, tab + 16)
    n = tam // ent
    binds = [d[off + k * ent + 12] >> 4 for k in range(n)]
    locais = [k for k in range(n) if binds[k] == STB_LOCAL]
    ordem = locais + [k for k in range(n) if binds[k] != STB_LOCAL]
    if ordem == list(range(n)) and info == len(locais):
        return None
    novo_de = {velho: novo for novo, velho in enumerate(ordem)}
    entradas = [bytes(d[off + k * ent:off + (k + 1) * ent]) for k in range(n)]
    for novo_i, velho in enumerate(ordem):
        d[off + novo_i * ent:off + (novo_i + 1) * ent] = entradas[velho]
    struct.pack_into('<I', d, tab + 28, len(locais))
    for h in hdr:  # relocações: o índice do símbolo fica nos 24 bits de cima de r_info
        tipo, = struct.unpack_from('<I', d, h + 4)
        if tipo != SHT_REL:
            continue
        roff, rtam = struct.unpack_from('<II', d, h + 16)
        for k in range(rtam // 8):
            p = roff + 8 * k + 4
            r_info, = struct.unpack_from('<I', d, p)
            struct.pack_into('<I', d, p, (novo_de[r_info >> 8] << 8) | (r_info & 0xFF))
    open(caminho, 'wb').write(d)
    return info, len(locais)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for c in sys.argv[1:]:
        corrigir(c)


if __name__ == '__main__':
    main()
