#!/usr/bin/env python3
"""Marca cada função do EBOOT pelo que o código dela usa (T-01, T-02, T-03).

Só leitura, só biblioteca padrão; com o `rabbitizer` (venv do WSL) também mostra o disassembly.
Lê `symbols/ghidra_functions.csv` (início e tamanho do corpo) e o `base/EBOOT.elf`.

    python3 tools/function_features.py [--de 0x08804040] [--ate 0x08AB3600]
        [--min 8] [--max 200] [--folha] [--sem MARCAS] [--com MARCAS] [--dis N] [--csv saida.csv]

Marcas (decididas só pelos bits da instrução, sem desmontar):
  call   chama outra função (`jal`/`jalr`); sem ela, a função é folha
  extins usa `ext`/`ins` do Allegrex (o GCC 3.3.3 da Sony não emite: T-02)
  gp     lê ou escreve relativo a `$gp` (dado pequeno: indica `-G` maior que 0)
  likely usa branch-likely (`beql`, `bnel`, ...)
  frame  abre quadro na pilha (`addiu sp, sp, -N`)
  muldiv usa `mult`/`div` (e as checagens de divisão por zero, se houver `teq`/`break`)
  fpu    usa a FPU (COP1)
  vfpu   usa a VFPU do Allegrex
  allegx usa outras instruções só do Allegrex (`seb`, `seh`, `wsbh`, `bitrev`, `min`, `max`, `clz`...)

Sem --dis: uma linha por função (endereço, bytes, marcas) e o resumo por marca. Com --dis N: o
disassembly das N primeiras funções que passaram pelos filtros.
"""
import argparse
import csv
import os
import struct
import sys
from collections import Counter

ELF_SIZE = 5862704
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

try:
    import rabbitizer
except ImportError:
    rabbitizer = None


def ler_elf(caminho):
    d = open(caminho, 'rb').read()[:ELF_SIZE]
    phoff, = struct.unpack_from('<I', d, 0x1C)
    _t, p_off, p_vaddr = struct.unpack_from('<III', d, phoff)
    return d, p_off - p_vaddr


def marcas(palavras):
    m = set()
    for w in palavras:
        op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        fn = w & 63
        if op == 0x03 or (op == 0 and fn == 0x09):
            m.add('call')
        elif op == 0x1F:  # SPECIAL3
            m.add('extins' if fn in (0x00, 0x04) else 'allegx')
        elif op in (0x14, 0x15, 0x16, 0x17) or (op == 0x01 and rt in (0x02, 0x03, 0x12, 0x13)):
            m.add('likely')
        elif op == 0 and fn in (0x18, 0x19, 0x1A, 0x1B):
            m.add('muldiv')
        elif op == 0 and fn in (0x2C, 0x2D, 0x16, 0x17):  # max, min, clz, clo no Allegrex
            m.add('allegx')
        elif op == 0x11 or op in (0x31, 0x39):  # COP1, lwc1, swc1
            m.add('fpu')
        elif op in (0x12, 0x18, 0x19, 0x1B, 0x32, 0x34, 0x35, 0x36, 0x37, 0x3A, 0x3C, 0x3D, 0x3E, 0x3F):
            m.add('vfpu')
        if op in (0x09, 0x23, 0x2B, 0x21, 0x25, 0x29, 0x20, 0x24, 0x28, 0x31, 0x39, 0x0F) and rs == 28:
            m.add('gp')
        if op == 0x09 and rs == 29 and rt == 29 and (w & 0x8000):
            m.add('frame')
    return m


def dis(w, va):
    if rabbitizer is None:
        return f'{w:08x}'
    return rabbitizer.Instruction(w, vram=va, category=rabbitizer.InstrCategory.R4000ALLEGREX).disassemble()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    num = lambda x: int(x, 0)
    ap.add_argument('--elf', default=os.path.join(RAIZ, 'base', 'EBOOT.elf'))
    ap.add_argument('--funcoes', default=os.path.join(RAIZ, 'symbols', 'ghidra_functions.csv'))
    ap.add_argument('--de', type=num, default=0x08804040, help='padrão: início do código do jogo')
    ap.add_argument('--ate', type=num, default=0x08AB3600, help='padrão: fim do código do jogo')
    ap.add_argument('--min', type=num, default=8, help='bytes')
    ap.add_argument('--max', type=num, default=1 << 30, help='bytes')
    ap.add_argument('--folha', action='store_true', help='só funções que não chamam outras')
    ap.add_argument('--sem', default='', help='marcas proibidas, separadas por vírgula')
    ap.add_argument('--com', default='', help='marcas obrigatórias, separadas por vírgula')
    ap.add_argument('--dis', type=int, default=0, help='mostra o disassembly das N primeiras')
    ap.add_argument('--csv', help='grava endereço, bytes e marcas de cada função filtrada')
    a = ap.parse_args()

    d, delta = ler_elf(a.elf)
    sem = {x for x in a.sem.split(',') if x} | ({'call'} if a.folha else set())
    com = {x for x in a.com.split(',') if x}
    lista, total = [], Counter()
    with open(a.funcoes, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            va, tam = int(r['vaddr'], 16), int(r['tamanho_corpo'])
            if not (a.de <= va < a.ate) or tam % 4:
                continue
            ws = list(struct.unpack_from(f'<{tam // 4}I', d, va + delta))
            m = marcas(ws)
            total.update(m)
            total['(funções)'] += 1
            if a.min <= tam <= a.max and not (m & sem) and com <= m:
                lista.append((va, tam, m, ws, r['nome']))

    print(f'faixa 0x{a.de:08X}-0x{a.ate:08X}: {total["(funções)"]} funções; com cada marca: '
          + ', '.join(f'{k} {v}' for k, v in sorted(total.items()) if k != '(funções)'))
    print(f'passaram pelos filtros: {len(lista)}')
    if a.csv:
        with open(a.csv, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['vaddr', 'bytes', 'marcas', 'nome'])
            for va, tam, m, _ws, nome in lista:
                w.writerow([f'0x{va:08X}', tam, ' '.join(sorted(m)), nome])
    if not a.dis:
        por_tam = Counter(min(t // 16 * 16, 256) for _va, t, _m, _ws, _n in lista)
        print('por tamanho (bytes, de 16 em 16; 256 = 256 ou mais): '
              + ', '.join(f'{k}:{v}' for k, v in sorted(por_tam.items())))
        return 0
    for va, tam, m, ws, nome in lista[:a.dis]:
        print(f'\n== {nome} 0x{va:08X}  {tam} B  [{" ".join(sorted(m)) or "-"}]')
        for i, w in enumerate(ws):
            print(f'  {va + 4 * i:08X}  {w:08X}  {dis(w, va + 4 * i)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
