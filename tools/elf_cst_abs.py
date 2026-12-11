#!/usr/bin/env python3
"""Aponta as constantes float/double de um objeto C/C++ para onde o original as tem (T-62).

O GCC 3.3 põe cada constante `float` em `.rodata.cst4` (`double` em `.rodata.cst8`), e o linker original
mesclou as iguais entre arquivos: cada uma ficou no primeiro arquivo, na ordem de link, que a usa
(P-103). Um arquivo compilado sozinho traz cópia de todas as que usa. Em vez de reproduzir a mescla, as
constantes ficam onde já estão (no asm do `.rodata`) e o objeto passa a usá-las lá:

  para cada par `%hi`/`%lo` que aponta para a seção de constantes do próprio objeto, lê o par de
  instruções original no mesmo lugar do EBOOT (o arquivo começa em `--inicio`), confere que as
  instruções são as mesmas (fora o imediato) e que o valor no endereço original é o da constante, e
  então passa a relocação para um símbolo externo com o nome de dado do splat (`D_08B2B150`, adendo
  zero), acrescentado à tabela de símbolos. O `tools/splat_config.py` resolve esse nome pelo original,
  como qualquer símbolo de fora. A seção de constantes fica sem uso e deixa de ser alocada: o linker a
  descarta. (Tirar a relocação e gravar o imediato também daria os bytes certos, mas o objdiff precisa
  de relocação dos dois lados para comparar.)

    python3 tools/elf_cst_abs.py objeto.o --inicio 0x08A67FA4 --elf base/EBOOT.elf

Altera o objeto no lugar; rodar de novo não muda nada. Erro (sai 1) se uma instrução ou uma constante não
for a do original. Só biblioteca padrão. Chamado por tools/psp_cc.sh.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import elf_obj  # noqa: E402

R_MIPS_HI16, R_MIPS_LO16 = 5, 6
SHF_ALLOC = 2
SHT_SYMTAB = 2


def ler_original(caminho):
    d = open(caminho, 'rb').read()
    phoff, = struct.unpack_from('<I', d, 0x1C)
    _t, p_off, p_vaddr = struct.unpack_from('<III', d, phoff)
    return d, p_vaddr - p_off


def sext(v):
    return v - 0x10000 if v & 0x8000 else v


def corrigir(caminho, inicio, elf):
    obj = elf_obj.Objeto(caminho)
    cst = {s['i'] for s in obj.secoes if s['nome'].startswith('.rodata.cst') and s['tam']}
    if not cst:
        return 0
    d = bytearray(open(caminho, 'rb').read())
    orig, delta = ler_original(elf)
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, = struct.unpack_from('<H', d, 0x2E)
    off_sec = {s['i']: struct.unpack_from('<I', d, shoff + s['i'] * shentsize + 16)[0] for s in obj.secoes}
    novo_sim = {}   # (seção de código, índice da relocação) -> nome do símbolo externo
    trocas = 0
    # cada seção de código (com -ffunction-sections, uma por função; P-NOVO), no lugar dela no EBOOT
    for texto, desloc in obj.codigo():
        trocas += corrigir_secao(d, obj, texto, off_sec[texto['i']], cst, inicio + desloc, orig, delta,
                                 caminho, novo_sim)
    # alguma relocação de seção alocada ainda aponta para as constantes? (dados, ou um par que não fechou)
    for s in obj.secoes:
        if not s['flags'] & SHF_ALLOC:
            continue  # uma cópia COMDAT descartada (tools/elf_comdat.py) não vai para o EBOOT
        for k, (o, tipo, si) in enumerate(obj.relocs.get(s['i'], [])):
            if obj.simbolos[si]['secao'] in cst and (s['i'], k) not in novo_sim:
                sys.exit(f'{caminho}: {s["nome"]}+0x{o:X} usa uma constante de um jeito não suportado (tipo {tipo})')
    if novo_sim:
        rel_de = {s['info']: off_sec[s['i']] for s in obj.secoes if s['tipo'] == elf_obj.SHT_REL}
        acrescentar_simbolos(d, obj, {rel_de[si] + 8 * k + 4: n for (si, k), n in novo_sim.items()},
                             shoff, shentsize)
    for i in cst:  # a seção fica sem uso: deixa de ser alocada
        h = shoff + i * shentsize
        flags, = struct.unpack_from('<I', d, h + 8)
        struct.pack_into('<I', d, h + 8, flags & ~SHF_ALLOC)
    open(caminho, 'wb').write(d)
    return trocas


def corrigir_secao(d, obj, texto, base_txt, cst, inicio, orig, delta, caminho, novo_sim):
    """Troca as relocações de constante de uma seção de código, que fica em `inicio` no EBOOT."""
    def instr(o):
        return struct.unpack_from('<I', d, base_txt + o)[0]

    def instr_orig(o):
        return struct.unpack_from('<I', orig, inicio + o - delta)[0]

    trocas = 0
    pend = {}       # símbolo -> HI16 que esperam o próximo LO16: [(índice da relocação, offset)]
    ultimo = {}     # símbolo -> último HI16 usado (um LO16 pode reaproveitá-lo)
    hi_comp = {}    # offset do HI16 -> imediato compilado (antes da troca)
    for k, (o, tipo, si) in enumerate(obj.relocs.get(texto['i'], [])):
        sim = obj.simbolos[si]
        if sim['secao'] not in cst or tipo not in (R_MIPS_HI16, R_MIPS_LO16):
            continue
        if tipo == R_MIPS_HI16:
            pend.setdefault(si, []).append((k, o))
            hi_comp.setdefault(o, instr(o) & 0xFFFF)
            continue
        his = pend.pop(si, None) or ([ultimo[si]] if si in ultimo else None)
        if not his:
            sys.exit(f'{caminho}: LO16 em {texto["nome"]}+0x{o:X} sem HI16 antes')
        ultimo[si] = his[-1]
        lo_c, lo_o = instr(o), instr_orig(o)
        for oo, c, g in [(o, lo_c, lo_o)] + [(oh, instr(oh), instr_orig(oh)) for _k, oh in his]:
            if c & 0xFFFF0000 != g & 0xFFFF0000:
                sys.exit(f'{caminho}: a instrução em {texto["nome"]}+0x{oo:X} (0x{inicio + oo:08X}) não é a do '
                         f'original (compilado {c:08X}, original {g:08X})')
        o_hi = his[-1][1]
        hi_o = instr_orig(o_hi)
        sec = obj.secoes[sim['secao']]
        pos = sim['valor'] + (hi_comp[o_hi] << 16) + sext(lo_c & 0xFFFF)
        final = (((hi_o & 0xFFFF) << 16) + sext(lo_o & 0xFFFF)) & 0xFFFFFFFF
        valor = sec['dados'][pos:pos + 4]
        valor_orig = orig[final - delta:final - delta + 4]
        if valor != valor_orig:
            sys.exit(f'{caminho}: a constante em {texto["nome"]}+0x{o:X} vale {valor.hex()} no C e '
                     f'{valor_orig.hex()} no original (0x{final:08X})')
        # adendo zero (no REL ele fica no imediato) e relocação para D_<endereço>
        for kh, oh in his:
            struct.pack_into('<I', d, base_txt + oh, instr(oh) & 0xFFFF0000)
            novo_sim[(texto['i'], kh)] = f'D_{final:08X}'
        struct.pack_into('<I', d, base_txt + o, lo_c & 0xFFFF0000)
        novo_sim[(texto['i'], k)] = f'D_{final:08X}'
        trocas += 1
    if any(pend.values()):
        sys.exit(f'{caminho}: HI16 de constante sem LO16 depois, em {texto["nome"]}')
    return trocas


def acrescentar_simbolos(d, obj, novo_sim, shoff, shentsize):
    """Acrescenta os símbolos externos (globais, indefinidos) no fim da tabela de símbolos e aponta as
    relocações para eles (`novo_sim`: offset do r_info no arquivo -> nome). `.symtab` e `.strtab` são regravadas no fim do arquivo (crescem)."""
    tab = next(s for s in obj.secoes if s['tipo'] == SHT_SYMTAB)
    strs = obj.secoes[tab['link']]
    symtab, strtab = bytearray(tab['dados']), bytearray(strs['dados'])
    indice = {x['nome']: k for k, x in enumerate(obj.simbolos) if x['secao'] == 0 and x['nome']}
    for nome in sorted(set(novo_sim.values())):
        if nome not in indice:
            indice[nome] = len(symtab) // 16
            symtab += struct.pack('<IIIBBH', len(strtab), 0, 0, (1 << 4) | 0, 0, 0)  # GLOBAL NOTYPE UND
            strtab += nome.encode() + b'\0'
    for p, nome in novo_sim.items():
        r_info, = struct.unpack_from('<I', d, p)
        struct.pack_into('<I', d, p, (indice[nome] << 8) | (r_info & 0xFF))
    for sec, dados in ((tab, symtab), (strs, strtab)):
        while len(d) % 4:
            d.append(0)
        h = shoff + sec['i'] * shentsize
        struct.pack_into('<II', d, h + 16, len(d), len(dados))
        d.extend(dados)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('objeto')
    ap.add_argument('--inicio', type=lambda x: int(x, 0), required=True, help='endereço do arquivo no EBOOT')
    ap.add_argument('--elf', required=True, help='base/EBOOT.elf')
    a = ap.parse_args()
    corrigir(a.objeto, a.inicio, a.elf)


if __name__ == '__main__':
    main()
