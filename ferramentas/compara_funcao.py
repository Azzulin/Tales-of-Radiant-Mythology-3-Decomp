#!/usr/bin/env python3
"""Compara uma função compilada (.o) com a mesma função no EBOOT, instrução por instrução (Fase 1.4).

Só leitura. Biblioteca padrão; se o `rabbitizer` estiver instalado (venv do WSL), mostra o
disassembly das diferenças.

    python3 ferramentas/compara_funcao.py --obj zeromem.o --func zeromem --addr 0x08AB85C4 [--tam 112]
        [--elf base/EBOOT.elf] [--quieto]

Normalização: onde o .o tem relocação, o campo que o linker preenche é ignorado nos dois lados
(R_MIPS_26: 26 bits de destino de `jal`/`j`; R_MIPS_HI16/LO16: os 16 bits de `lui`/`addiu`/load/store).
Todo o resto tem de ser igual bit a bit. Saída: IGUAL, ou o número de instruções diferentes.
Código de saída 0 = igual, 1 = diferente, 2 = erro.
"""
import argparse
import os
import struct
import sys

ELF_SIZE = 5862704
R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16 = 4, 5, 6
MASCARA = {R_MIPS_26: 0xFC000000, R_MIPS_HI16: 0xFFFF0000, R_MIPS_LO16: 0xFFFF0000}

try:
    import rabbitizer
except ImportError:
    rabbitizer = None


def secoes(d):
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
    sec = [struct.unpack_from('<IIIIIIIIII', d, shoff + i * shentsize) for i in range(shnum)]
    tab = sec[shstrndx][4]
    nomes = [d[tab + s[0]:d.index(b'\0', tab + s[0])].decode() for s in sec]
    return sec, nomes


def funcao_do_objeto(caminho, nome):
    """Devolve (palavras, {indice: mascara}) da função `nome` num .o MIPS little-endian."""
    d = open(caminho, 'rb').read()
    sec, nomes = secoes(d)
    isym = nomes.index('.symtab')
    symtab, strtab = sec[isym], sec[sec[isym][6]]
    alvo = None
    for i in range(symtab[5] // 16):
        st_name, st_value, st_size, _info, _other, st_shndx = struct.unpack_from(
            '<IIIBBH', d, symtab[4] + 16 * i)
        n = d[strtab[4] + st_name:d.index(b'\0', strtab[4] + st_name)].decode()
        if n == nome:
            alvo = (st_value, st_size, st_shndx)
            break
    if alvo is None:
        raise SystemExit(f'símbolo {nome} não está em {caminho}')
    valor, tam, ish = alvo
    corpo = d[sec[ish][4] + valor:sec[ish][4] + valor + tam]
    palavras = list(struct.unpack(f'<{len(corpo) // 4}I', corpo))
    mascaras = {}
    for i, s in enumerate(sec):
        if s[1] in (9, 4) and s[7] == ish:  # SHT_REL / SHT_RELA que se aplicam à seção da função
            ent = 8 if s[1] == 9 else 12
            for k in range(s[5] // ent):
                r_off, r_info = struct.unpack_from('<II', d, s[4] + ent * k)
                tipo = r_info & 0xFF
                if valor <= r_off < valor + tam and tipo in MASCARA:
                    mascaras[(r_off - valor) // 4] = MASCARA[tipo]
    return palavras, mascaras


def funcao_do_elf(caminho, addr, n):
    d = open(caminho, 'rb').read()[:ELF_SIZE]
    phoff, = struct.unpack_from('<I', d, 0x1C)
    _t, p_off, p_vaddr = struct.unpack_from('<III', d, phoff)
    o = addr - p_vaddr + p_off
    return list(struct.unpack(f'<{n}I', d[o:o + 4 * n]))


def dis(w, va):
    if rabbitizer is None:
        return f'{w:08x}'
    return rabbitizer.Instruction(w, vram=va,
                                  category=rabbitizer.InstrCategory.R4000ALLEGREX).disassemble()


def main():
    raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--obj', required=True)
    ap.add_argument('--func', required=True)
    ap.add_argument('--addr', required=True, type=lambda x: int(x, 0))
    ap.add_argument('--tam', type=lambda x: int(x, 0), help='bytes no EBOOT (padrão: o do .o)')
    ap.add_argument('--elf', default=os.path.join(raiz, 'base', 'EBOOT.elf'))
    ap.add_argument('--quieto', action='store_true', help='só a linha de resultado')
    a = ap.parse_args()

    cand, masc = funcao_do_objeto(a.obj, a.func)
    n_alvo = (a.tam or 4 * len(cand)) // 4
    alvo = funcao_do_elf(a.elf, a.addr, n_alvo)

    difs = []
    for i in range(max(len(cand), n_alvo)):
        c = cand[i] if i < len(cand) else None
        t = alvo[i] if i < n_alvo else None
        m = masc.get(i, 0xFFFFFFFF)
        if c is None or t is None or (c & m) != (t & m):
            difs.append(i)
    if not difs:
        print(f'IGUAL  {a.func}: {len(cand)} instruções ({len(masc)} com relocação ignorada)')
        return 0
    print(f'DIFERENTE  {a.func}: {len(difs)} de {max(len(cand), n_alvo)} instruções '
          f'(candidato {len(cand)}, EBOOT {n_alvo})')
    if not a.quieto:
        for i in range(max(len(cand), n_alvo)):
            va = a.addr + 4 * i
            c = dis(cand[i], va) if i < len(cand) else '-'
            t = dis(alvo[i], va) if i < n_alvo else '-'
            marca = '!!' if i in difs else '  '
            print(f'{marca} {va:08X}  {t:34s} | {c}')
    return 1


if __name__ == '__main__':
    sys.exit(main())
