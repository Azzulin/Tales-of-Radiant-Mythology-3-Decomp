#!/usr/bin/env python3
"""Casa cada função de um ou mais .o com as funções do EBOOT do mesmo tamanho (Fase 1.4).

Para cada símbolo de função dos objetos, procura no EBOOT (lista exportada do Ghidra,
`symbols/ghidra_functions.csv`) as funções da faixa [--de, --ate) com o mesmo tamanho e compara com a
normalização do `compare_function.py`. Só leitura.

    python3 tools/match_object.py a.o b.o ... --de 0x08AB3600 --ate 0x08ACC368 [--csv saida.csv]

Saída: uma linha por função do objeto: IGUAL <endereço>, DIFERENTE (o melhor candidato e quantas
instruções diferem) ou SEM_CANDIDATO (nenhuma função desse tamanho na faixa).
"""
import argparse
import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_function import ELF_SIZE, funcao_do_objeto, secoes  # noqa: E402

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def funcoes_do_objeto(caminho):
    d = open(caminho, 'rb').read()
    sec, nomes = secoes(d)
    isym = nomes.index('.symtab')
    symtab, strtab = sec[isym], sec[sec[isym][6]]
    for i in range(symtab[5] // 16):
        st_name, _v, st_size, info, _o, shndx = struct.unpack_from('<IIIBBH', d, symtab[4] + 16 * i)
        if info & 0xF == 2 and st_size > 0:  # STT_FUNC
            yield d[strtab[4] + st_name:d.index(b'\0', strtab[4] + st_name)].decode(), st_size


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('objetos', nargs='+')
    ap.add_argument('--de', type=lambda x: int(x, 0), required=True)
    ap.add_argument('--ate', type=lambda x: int(x, 0), required=True)
    ap.add_argument('--funcoes', default=os.path.join(RAIZ, 'symbols', 'ghidra_functions.csv'))
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--csv', help='grava os resultados')
    a = ap.parse_args()

    d = open(a.elf, 'rb').read()[:ELF_SIZE]
    phoff, = struct.unpack_from('<I', d, 0x1C)
    _t, p_off, p_vaddr = struct.unpack_from('<III', d, phoff)

    por_tam = {}
    with open(a.funcoes, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            va = int(r['vaddr'], 16)
            if a.de <= va < a.ate:
                for t in {int(r['tamanho_corpo']), int(r['ate_proxima'])}:
                    por_tam.setdefault(t, []).append(va)

    linhas, cont = [], {'IGUAL': 0, 'DIFERENTE': 0, 'SEM_CANDIDATO': 0}
    for obj in a.objetos:
        for nome, tam in funcoes_do_objeto(obj):
            cand, masc = funcao_do_objeto(obj, nome)
            melhor = None
            for va in por_tam.get(tam, []):
                o = va - p_vaddr + p_off
                alvo = struct.unpack(f'<{len(cand)}I', d[o:o + 4 * len(cand)])
                ndif = sum(1 for i, (c, t) in enumerate(zip(cand, alvo))
                           if (c & masc.get(i, 0xFFFFFFFF)) != (t & masc.get(i, 0xFFFFFFFF)))
                if melhor is None or ndif < melhor[1]:
                    melhor = (va, ndif)
                if ndif == 0:
                    break
            if melhor is None:
                res, va, nd = 'SEM_CANDIDATO', '', ''
            elif melhor[1] == 0:
                res, va, nd = 'IGUAL', f'0x{melhor[0]:08X}', 0
            else:
                res, va, nd = 'DIFERENTE', f'0x{melhor[0]:08X}', melhor[1]
            cont[res] += 1
            linhas.append((os.path.basename(obj), nome, tam, res, va, nd))
            print(f'{res:13s} {nome:32s} {tam:6d} B  {va} {"(" + str(nd) + " instr.)" if nd else ""}')
    print(f'total: {sum(cont.values())} funções; ' + ', '.join(f'{k} {v}' for k, v in cont.items()))
    if a.csv:
        with open(a.csv, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh, lineterminator='\n')
            w.writerow(['objeto', 'funcao', 'bytes', 'resultado', 'vaddr', 'instr_diferentes'])
            w.writerows(linhas)
    return 0


if __name__ == '__main__':
    sys.exit(main())
