#!/usr/bin/env python3
"""Monta a pasta base/ da decompilação a partir da ISO original e do dump do EBOOT (Fase 0.4).

Só biblioteca padrão. A ISO e o dump são abertos só em 'rb' e conferidos por hash antes de tudo:
qualquer outro arquivo (uma build enNN, outro dump) é recusado.

    py -X utf8 ferramentas/base_prepara.py --iso <ISO original> --eboot-dump <EBOOT_dec_LIMPO.bin>
        sem --aplicar: confere os hashes e mostra o que seria gravado; se base/ já existe,
        confere cada arquivo contra base/MANIFESTO.tsv
    ... --aplicar: grava base/EBOOT.elf, base/prx/... e base/MANIFESTO.tsv

O que vai para base/:
  EBOOT.elf                 o dump cortado no elf_size (5.862.704 B; os 336 B finais são cauda
                            cifrada, P-41.2). É o alvo do build da Fase 2.
  prx/battle_prx/*.prx      os 153 módulos de batalha, como estão na ISO
  prx/module/*.prx          browser.prx (claro) e libfont.prx (Sony, cifrado: fica só registrado)
  MANIFESTO.tsv             caminho, bytes, sha256, magic e origem de cada arquivo
"""
import argparse
import hashlib
import os
import struct
import sys

ISO_MD5 = '5d63d1652b851e005d27fe42db7d6241'
DUMP_SHA256 = '59ada394a8e25894a1d44c1a62236c715e9f5ee4bea02513fc4f9e58ea94fb2a'
ELF_SIZE = 5862704
SETOR = 2048
NUL = b'\x00'


def hash_arquivo(caminho, algo):
    h = hashlib.new(algo)
    with open(caminho, 'rb') as f:
        for bloco in iter(lambda: f.read(1 << 22), b''):
            h.update(bloco)
    return h.hexdigest()


def sha256(dados):
    return hashlib.sha256(dados).hexdigest()


def magic(dados):
    if dados[:4] == b'\x7fELF':
        return 'ELF'
    if dados[:4] in (b'~PSP', b'~SCE'):
        return dados[:4].decode() + '(cifrado)'
    return dados[:4].hex()


class Iso9660:
    """Leitor mínimo de ISO 9660: só o necessário para listar e ler arquivos."""

    def __init__(self, f):
        self.f = f
        pvd = self.ler(16 * SETOR, SETOR)
        if pvd[0] != 1 or pvd[1:6] != b'CD001':
            raise ValueError('ISO sem Primary Volume Descriptor no setor 16')
        self.raiz = self.registro(pvd, 156)

    def ler(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    @staticmethod
    def registro(buf, o):
        lba, = struct.unpack_from('<I', buf, o + 2)
        tam, = struct.unpack_from('<I', buf, o + 10)
        flags = buf[o + 25]
        nlen = buf[o + 32]
        nome = buf[o + 33:o + 33 + nlen].decode('ascii', 'replace').split(';')[0]
        return {'lba': lba, 'tam': tam, 'dir': bool(flags & 2), 'nome': nome}

    def listar(self, d):
        buf = self.ler(d['lba'] * SETOR, d['tam'])
        o = 0
        while o < len(buf):
            ln = buf[o]
            if ln == 0:  # resto do setor vazio: pula para o próximo
                o = (o // SETOR + 1) * SETOR
                continue
            r = self.registro(buf, o)
            if r['nome'] not in ('\x00', '\x01'):
                yield r
            o += ln

    def achar(self, caminho):
        atual = self.raiz
        for parte in caminho.strip('/').split('/'):
            filhos = {r['nome'].upper(): r for r in self.listar(atual)}
            if parte.upper() not in filhos:
                raise FileNotFoundError(caminho)
            atual = filhos[parte.upper()]
        return atual

    def conteudo(self, r):
        return self.ler(r['lba'] * SETOR, r['tam'])


def planejar(iso_path, dump_path):
    """Devolve [(caminho_relativo, bytes, origem)] sem gravar nada."""
    itens = []
    with open(dump_path, 'rb') as f:
        dump = f.read()
    itens.append(('EBOOT.elf', dump[:ELF_SIZE], f'dump[:{ELF_SIZE}]'))
    with open(iso_path, 'rb') as f:
        iso = Iso9660(f)
        for pasta, destino in (('/PSP_GAME/USRDIR/battle_prx', 'prx/battle_prx'),
                               ('/PSP_GAME/USRDIR/module', 'prx/module')):
            for r in sorted(iso.listar(iso.achar(pasta)), key=lambda r: r['nome']):
                if r['dir'] or not r['nome'].lower().endswith('.prx'):
                    continue
                itens.append((f'{destino}/{r["nome"].lower()}', iso.conteudo(r),
                              f'ISO LBA {r["lba"]}{pasta}/{r["nome"]}'))
    return itens


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--iso', required=True, help='ISO japonesa original (MD5 5D63D165...)')
    ap.add_argument('--eboot-dump', required=True, help='EBOOT_dec_LIMPO.bin (dump do PPSSPP)')
    ap.add_argument('--saida', default=os.path.join(os.path.dirname(__file__), '..', 'base'))
    ap.add_argument('--aplicar', action='store_true', help='grava base/ (sem isto: só confere)')
    a = ap.parse_args()
    saida = os.path.normpath(a.saida)

    print('conferindo a ISO (MD5 de 1,8 GB, alguns segundos)...')
    md5 = hash_arquivo(a.iso, 'md5')
    if md5 != ISO_MD5:
        print(f'RECUSADO: a ISO tem MD5 {md5}; a original é {ISO_MD5}. Não use uma build enNN.')
        return 2
    sha = hash_arquivo(a.eboot_dump, 'sha256')
    if sha != DUMP_SHA256:
        print(f'RECUSADO: o dump tem SHA-256 {sha}; o EBOOT limpo é {DUMP_SHA256}.')
        return 2
    print('ISO e dump conferidos: são a base limpa.')

    itens = planejar(a.iso, a.eboot_dump)
    n_battle = sum(1 for c, _, _ in itens if c.startswith('prx/battle_prx/'))
    print(f'{len(itens)} arquivos: EBOOT.elf, {n_battle} battle_prx, '
          f'{len(itens) - n_battle - 1} em module/')

    manifesto = os.path.join(saida, 'MANIFESTO.tsv')
    if not a.aplicar:
        if not os.path.exists(manifesto):
            print(f'(simulação) gravaria em {saida}. Rode com --aplicar.')
            return 0
        esperado = {}
        with open(manifesto, encoding='utf-8') as fh:
            next(fh)
            for linha in fh:
                c, _n, s, _m, _o = linha.rstrip('\n').split('\t')
                esperado[c] = s
        erros = 0
        for c, dados, _ in itens:
            p = os.path.join(saida, c)
            atual = hash_arquivo(p, 'sha256') if os.path.exists(p) else 'AUSENTE'
            if esperado.get(c) != sha256(dados) or atual != sha256(dados):
                print(f'DIVERGE: {c} (manifesto {esperado.get(c, "-")[:12]}, disco {atual[:12]})')
                erros += 1
        print(f'base/ conferida: {len(itens) - erros} ok, {erros} divergentes')
        return 1 if erros else 0

    linhas = ['caminho\tbytes\tsha256\tmagic\torigem']
    for c, dados, origem in itens:
        p = os.path.join(saida, c)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as fh:
            fh.write(dados)
        linhas.append(f'{c}\t{len(dados)}\t{sha256(dados)}\t{magic(dados)}\t{origem}')
    with open(manifesto, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(linhas) + '\n')
    elf = next(l for l in linhas if l.startswith('EBOOT.elf'))
    print(f'gravado em {saida}. EBOOT.elf sha256 = {elf.split(chr(9))[2]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
