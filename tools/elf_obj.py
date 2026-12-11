#!/usr/bin/env python3
"""Leitor mínimo de objeto ELF relocável (.o) MIPS de 32 bits little-endian (T-61).

Só biblioteca padrão. Dá as seções (nome, tipo, flags, tamanho, bytes), as relocações de cada seção e
os símbolos. Usado por `tools/splat_config.py` para achar no EBOOT original os dados de cada arquivo
C/C++ do build.

    python3 tools/elf_obj.py objeto.o      # lista as seções alocadas e quantas relocações cada uma tem
"""
import struct
import sys

SHT_NOBITS, SHT_REL, SHT_SYMTAB = 8, 9, 2
SHF_ALLOC = 2


class Objeto:
    def __init__(self, caminho):
        d = open(caminho, 'rb').read()
        if d[:4] != b'\x7fELF' or d[4] != 1 or d[5] != 1:
            raise ValueError(f'{caminho}: não é ELF de 32 bits little-endian')
        self.caminho = caminho
        shoff, = struct.unpack_from('<I', d, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
        brutas = [struct.unpack_from('<10I', d, shoff + i * shentsize) for i in range(shnum)]
        tab = brutas[shstrndx][4]
        self.secoes = []
        for i, s in enumerate(brutas):
            nome = d[tab + s[0]:d.index(b'\0', tab + s[0])].decode()
            dados = b'' if s[1] == SHT_NOBITS else d[s[4]:s[4] + s[5]]
            self.secoes.append({'i': i, 'nome': nome, 'tipo': s[1], 'flags': s[2], 'tam': s[5],
                                'link': s[6], 'info': s[7], 'align': s[8], 'dados': dados})
        self.simbolos = []
        for s in self.secoes:
            if s['tipo'] == SHT_SYMTAB:
                strtab = self.secoes[s['link']]['dados']
                for k in range(s['tam'] // 16):
                    nome_o, valor, tam, info, _o, shndx = struct.unpack_from('<IIIBBH', s['dados'], 16 * k)
                    nome = strtab[nome_o:strtab.index(b'\0', nome_o)].decode()
                    self.simbolos.append({'nome': nome, 'valor': valor, 'tam': tam, 'tipo': info & 15,
                                          'bind': info >> 4, 'secao': shndx})
        self.relocs = {}  # índice da seção -> [(offset, tipo, índice do símbolo)]
        for s in self.secoes:
            if s['tipo'] == SHT_REL:
                rs = []
                for k in range(s['tam'] // 8):
                    off, info = struct.unpack_from('<II', s['dados'], 8 * k)
                    rs.append((off, info & 0xFF, info >> 8))
                self.relocs.setdefault(s['info'], []).extend(rs)

    def secao(self, nome):
        return next((s for s in self.secoes if s['nome'] == nome), None)

    def alocadas(self):
        """Seções alocadas e não vazias: [(nome, tamanho)]."""
        return [(s['nome'], s['tam']) for s in self.secoes if s['flags'] & SHF_ALLOC and s['tam']]

    def mascara(self, nome):
        """Bytes da seção com as palavras que têm relocação zeradas, e a máscara correspondente
        (1 = byte comparável)."""
        s = self.secao(nome)
        dados = bytearray(s['dados'])
        masc = bytearray(b'\x01' * len(dados))
        for off, _tipo, _sim in self.relocs.get(s['i'], []):
            for k in range(off, min(off + 4, len(dados))):
                dados[k] = 0
                masc[k] = 0
        return bytes(dados), bytes(masc)


def main():
    for c in sys.argv[1:]:
        o = Objeto(c)
        print(c)
        for s in o.secoes:
            if s['flags'] & SHF_ALLOC:
                print(f'  {s["nome"]:24s} {s["tam"]:6d} B  align {s["align"]:2d}  '
                      f'{len(o.relocs.get(s["i"], []))} relocações')


if __name__ == '__main__':
    main()
