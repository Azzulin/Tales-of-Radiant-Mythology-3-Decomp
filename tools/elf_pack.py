#!/usr/bin/env python3
"""Escreve o EBOOT no formato de ELF do PSP a partir do que o build linkou (T-51, T-52).

O linker monta a imagem carregável (código e dados nos endereços originais), mas o arquivo ELF em
volta dela segue a forma do original, que não é a do `ld`:
  - um único `PT_LOAD` em 0x1000, com `p_paddr` = posição do `.rodata.sceModuleInfo` no arquivo
    (convenção do PSP);
  - cada seção na posição `0x1000 + (endereço - início da imagem)`, vãos com zero;
  - `.shstrtab` logo depois da imagem, na ordem: `.shstrtab` e os nomes das seções na ordem da
    tabela, sem os que são sufixo de outro (`.text` aproveita o fim de `.sceStub.text`);
  - tabela de seções no fim, alinhada em 4.
Os metadados (nome, tipo, flags, endereço, tamanho e alinhamento de cada seção, entrada, flags do
ELF, SHA-256 esperado) ficam num JSON versionado, tirado do original com `extrair`: não é dado do
jogo, é a forma do arquivo. Os bytes vêm todos do build.

    python3 tools/elf_pack.py extrair base/EBOOT.elf decomp/eboot_layout.json
    python3 tools/elf_pack.py empacotar build/eboot_linked.elf decomp/eboot_layout.json build/EBOOT.elf
    python3 tools/elf_pack.py conferir build/EBOOT.elf decomp/eboot_layout.json [--original base/EBOOT.elf]

`conferir` sai 0 se o SHA-256 bate (marco M0); senão 1, e com `--original` diz em que seções estão
as diferenças. Só biblioteca padrão.
"""
import argparse
import hashlib
import json
import struct
import sys

NUL = b'\x00'
SHT_NOBITS, SHT_STRTAB, SHF_ALLOC = 8, 3, 2


def ler_secoes(d):
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
    brutas = [struct.unpack_from('<10I', d, shoff + i * shentsize) for i in range(shnum)]
    tab = brutas[shstrndx][4]
    out = []
    for s in brutas:
        nome = d[tab + s[0]:d.index(NUL, tab + s[0])].decode()
        out.append({'nome': nome, 'tipo': s[1], 'flags': s[2], 'addr': s[3], 'off': s[4], 'tam': s[5],
                    'link': s[6], 'info': s[7], 'align': s[8], 'entsize': s[9]})
    return out


def extrair(a):
    d = open(a.elf, 'rb').read()
    phoff, = struct.unpack_from('<I', d, 0x1C)
    p = struct.unpack_from('<8I', d, phoff)
    spec = {
        'sha256': hashlib.sha256(d).hexdigest(),
        'tamanho': len(d),
        'ident': d[:16].hex(),
        'e_type': struct.unpack_from('<H', d, 0x10)[0],
        'e_machine': struct.unpack_from('<H', d, 0x12)[0],
        'e_entry': f'0x{struct.unpack_from("<I", d, 0x18)[0]:08X}',
        'e_flags': f'0x{struct.unpack_from("<I", d, 0x24)[0]:08X}',
        'p_flags': p[6], 'p_align': p[7],
        'secoes': [{k: (f'0x{v:08X}' if k in ('addr', 'tam') else v) for k, v in s.items() if k != 'off'}
                   for s in ler_secoes(d)[1:] if s['tipo'] != SHT_STRTAB],
    }
    with open(a.spec, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(spec, f, indent=1)
        f.write('\n')
    print(f'{a.spec}: {len(spec["secoes"])} seções, SHA-256 {spec["sha256"][:16]}...')


def carregar_spec(caminho):
    spec = json.load(open(caminho, encoding='utf-8'))
    for s in spec['secoes']:
        s['addr'], s['tam'] = int(s['addr'], 16), int(s['tam'], 16)
    return spec


def imagem_do_link(caminho, base, fim):
    """Bytes de [base, fim) montados a partir das seções PROGBITS alocadas do ELF linkado."""
    d = open(caminho, 'rb').read()
    img = bytearray(fim - base)
    coberto = bytearray(fim - base)
    for s in ler_secoes(d):
        if not s['flags'] & SHF_ALLOC or s['tipo'] == SHT_NOBITS or s['tam'] == 0:
            continue
        lo, hi = max(s['addr'], base), min(s['addr'] + s['tam'], fim)
        if lo >= hi:
            continue
        o = s['off'] + (lo - s['addr'])
        img[lo - base:hi - base] = d[o:o + hi - lo]
        coberto[lo - base:hi - base] = b'\x01' * (hi - lo)
    faltam = coberto.count(0)
    return bytes(img), faltam


def shstrtab(nomes):
    """Tabela de nomes como o GNU ld escreve: sem guardar o nome que é sufixo de outro."""
    guardados = []
    for n in ['.shstrtab'] + nomes:
        if n and n not in guardados and not any(g != n and g.endswith(n) for g in ['.shstrtab'] + nomes):
            guardados.append(n)
    buf = b'\x00'
    pos = {}
    for n in guardados:
        pos[n] = len(buf)
        buf += n.encode() + NUL
    for n in ['.shstrtab'] + nomes:
        if n not in pos:
            g = next(g for g in guardados if g.endswith(n))
            pos[n] = pos[g] + len(g) - len(n)
    return buf, pos


def empacotar(a):
    spec = carregar_spec(a.spec)
    sec = spec['secoes']
    alocadas = [s for s in sec if s['flags'] & SHF_ALLOC]
    base = min(s['addr'] for s in alocadas)
    fim_arq = max(s['addr'] + s['tam'] for s in alocadas if s['tipo'] != SHT_NOBITS)
    fim_mem = max(s['addr'] + s['tam'] for s in alocadas)
    img, faltam = imagem_do_link(a.linkado, base, fim_arq)
    if faltam:
        print(f'aviso: {faltam} bytes da imagem não vieram de nenhuma seção do link (ficam 0)')
    off_img = 0x1000
    strtab, pos = shstrtab([s['nome'] for s in sec])
    off_str = off_img + len(img)
    off_sh = (off_str + len(strtab) + 3) & ~3
    shnum = len(sec) + 2  # nula + seções + .shstrtab

    modinfo = next(s for s in sec if s['nome'] == '.rodata.sceModuleInfo')
    out = bytearray()
    out += bytes.fromhex(spec['ident'])
    out += struct.pack('<HHIIIIIHHHHHH', spec['e_type'], spec['e_machine'], 1, int(spec['e_entry'], 16),
                       0x34, off_sh, int(spec['e_flags'], 16), 0x34, 0x20, 1, 0x28, shnum, shnum - 1)
    out += struct.pack('<8I', 1, off_img, base, off_img + modinfo['addr'] - base, len(img), fim_mem - base,
                       spec['p_flags'], spec['p_align'])
    out += bytes(off_img - len(out))
    out += img
    out += strtab
    out += bytes(off_sh - len(out))
    out += bytes(40)
    for s in sec:
        off = off_img + s['addr'] - base if s['tipo'] != SHT_NOBITS else off_str
        out += struct.pack('<10I', pos[s['nome']], s['tipo'], s['flags'], s['addr'], off, s['tam'],
                           s['link'], s['info'], s['align'], s['entsize'])
    out += struct.pack('<10I', pos['.shstrtab'], SHT_STRTAB, 0, 0, off_str, len(strtab), 0, 0, 1, 0)
    with open(a.saida, 'wb') as f:
        f.write(out)
    print(f'{a.saida}: {len(out):,} bytes, SHA-256 {hashlib.sha256(out).hexdigest()[:16]}...')


def conferir(a):
    spec = carregar_spec(a.spec)
    d = open(a.elf, 'rb').read()
    h = hashlib.sha256(d).hexdigest()
    if h == spec['sha256']:
        print(f'OK: {a.elf} é idêntico ao original (SHA-256 {h[:16]}...)')
        return 0
    print(f'DIFERENTE: SHA-256 {h[:16]}..., esperado {spec["sha256"][:16]}...; tamanho {len(d):,} / {spec["tamanho"]:,}')
    if a.original:
        o = open(a.original, 'rb').read()
        dif = [i for i in range(min(len(d), len(o))) if d[i] != o[i]]
        print(f'  {len(dif):,} bytes diferentes')
        base_off = 0x1000
        base = min(s['addr'] for s in spec['secoes'] if s['flags'] & SHF_ALLOC)
        por_secao = {}
        for i in dif:
            va = base + i - base_off
            nome = next((s['nome'] for s in spec['secoes'] if s['addr'] <= va < s['addr'] + s['tam']
                         and s['tipo'] != SHT_NOBITS), 'cabeçalho/tabelas')
            por_secao.setdefault(nome, []).append(va if nome != 'cabeçalho/tabelas' else i)
        for nome, xs in por_secao.items():
            print(f'  {nome}: {len(xs)} bytes, primeiro em 0x{xs[0]:08X}')
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('extrair', help='tira os metadados do ELF original para o JSON')
    e.add_argument('elf')
    e.add_argument('spec')
    p = sub.add_parser('empacotar', help='escreve o ELF no formato do PSP a partir do ELF linkado')
    p.add_argument('linkado')
    p.add_argument('spec')
    p.add_argument('saida')
    c = sub.add_parser('conferir', help='compara o SHA-256 com o do original')
    c.add_argument('elf')
    c.add_argument('spec')
    c.add_argument('--original', help='base/EBOOT.elf, para dizer onde estão as diferenças')
    a = ap.parse_args()
    if a.cmd == 'extrair':
        extrair(a)
    elif a.cmd == 'empacotar':
        empacotar(a)
    else:
        sys.exit(conferir(a))


if __name__ == '__main__':
    main()
