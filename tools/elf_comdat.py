#!/usr/bin/env python3
"""Decide quais cópias COMDAT (`.gnu.linkonce.*`) de um objeto C++ o original manteve, e descarta as outras (T-63).

Um arquivo C++ emite numa seção `.gnu.linkonce.<x>.<nome>` cada função inline que não foi expandida, cada
instância de template e cada vtable de classe sem função-chave. Vários arquivos emitem a mesma, e o linker
original manteve só a primeira, na ordem de link (P-NOVO). Compilado sozinho, o objeto traz todas. Este
script olha o original e:

  - código (`.gnu.linkonce.t.*`): o arquivo ocupa [--inicio, --fim) no EBOOT, e as seções de código
    entram na ordem da tabela de seções (o jogo foi compilado com `-ffunction-sections`, então cada função
    é uma seção). Procura quais cópias estão ali dentro: os bytes têm de ser os do original (palavras com
    relocação não contam), o total tem de fechar em --fim, e toda relocação tem de concordar com o
    original. Uma chamada (ou um slot de vtable) para uma cópia mantida aponta para ela; para uma cópia
    descartada, aponta para fora do arquivo. A solução tem de ser única. A cópia mantida passa a se
    chamar `.text.<função>`, como as outras funções do arquivo;
  - dados (`.gnu.linkonce.r.*`, `.d.*`, `.b.*`: vtables, por exemplo): sempre descartados. Ficam onde o
    original os tem, no asm de dados, como as constantes `float` (T-62); os bytes são conferidos.

Descartar uma seção é deixá-la sem SHF_ALLOC e com o nome `.comdat_descartada<nome>` (o `/DISCARD/` do
linker script a joga fora) e transformar cada símbolo dela em símbolo global indefinido, com o mesmo nome. Quem o usa passa a apontar para a cópia
que o original manteve: o `tools/splat_config.py` lê o endereço no original, no mesmo lugar, como faz com
qualquer símbolo de fora.

    python3 tools/elf_comdat.py objeto.o --inicio 0x08A98A2C --fim 0x08A98B30 --elf base/EBOOT.elf

Altera o objeto no lugar; rodar de novo não muda nada. Erro (sai 1) se nenhuma escolha, ou mais de uma,
reproduz o original. Só biblioteca padrão. Chamado por tools/psp_cc.sh antes de tools/elf_cst_abs.py.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import elf_obj  # noqa: E402

STT_SECTION = 3
STB_LOCAL, STB_GLOBAL = 0, 1
MAX_SOLUCOES = 64
PREFIXO = '.comdat_descartada'  # nome de uma seção descartada: PREFIXO + nome original


def comdat(nome):
    return nome.startswith('.gnu.linkonce.')


class Problema:
    def __init__(self, obj, ini, fim, orig):
        self.obj, self.ini, self.fim, self.orig = obj, ini, fim, orig
        self.codigo = [s for s in obj.secoes
                       if s['flags'] & elf_obj.SHF_ALLOC and s['tam'] and elf_obj.eh_codigo(s['nome'])]
        self.dados = [s for s in obj.secoes if s['flags'] & elf_obj.SHF_ALLOC and s['tam']
                      and comdat(s['nome']) and not elf_obj.eh_codigo(s['nome'])]
        self.mascaras = {s['i']: obj.mascara(s['nome']) for s in self.codigo + self.dados}

    def bate(self, s, va):
        """Os bytes da seção `s` (sem as palavras com relocação) são os do original em `va`?"""
        dados, masc = self.mascaras[s['i']]
        orig = self.orig.bytes(va, len(dados))
        return len(orig) == len(dados) and all(m == 0 or a == b for a, b, m in zip(orig, dados, masc))

    def disposicoes(self):
        """Toda escolha de cópias mantidas cujos bytes reproduzem [ini, fim): [{índice da seção: endereço}]."""
        out = []

        def busca(k, pos, mantidas):
            if len(out) > MAX_SOLUCOES:
                return
            if k == len(self.codigo):
                if pos == self.fim:
                    out.append(dict(mantidas))
                return
            s = self.codigo[k]
            al = max(s['align'], 1)
            va = (pos + al - 1) // al * al
            if va + s['tam'] <= self.fim and self.bate(s, va):
                mantidas[s['i']] = va
                busca(k + 1, va + s['tam'], mantidas)
                del mantidas[s['i']]
            if comdat(s['nome']):
                busca(k + 1, pos, mantidas)
        busca(0, self.ini, {})
        return out

    def conferir(self, mantidas):
        """Confere as relocações de uma escolha contra o original. Devolve (lista de contradições,
        {símbolo descartado: endereço no original}, {seção de dados COMDAT: endereço no original})."""
        obj = self.obj
        erros, fora = [], {}
        dados_vistos = {}
        fila = [(obj.secoes[i], va) for i, va in mantidas.items()]
        while fila:
            sec, base = fila.pop()
            for k, adendo, final, off in elf_obj.relocacoes(obj, sec, base, self.orig.u32):
                simb = obj.simbolos[k]
                si = simb['secao']
                if si == 0 or si >= len(obj.secoes):
                    continue
                alvo_sec = obj.secoes[si]
                onde = f'{sec["nome"]}+0x{off:X}'
                if si in mantidas:
                    esperado = (mantidas[si] + simb['valor'] + adendo) & 0xFFFFFFFF
                    if esperado != final:
                        erros.append(f'{onde} aponta para 0x{final:08X} no original, e {simb["nome"] or alvo_sec["nome"]} '
                                     f'ficaria em 0x{esperado:08X}')
                    continue
                if not comdat(alvo_sec['nome']):
                    continue  # .rodata/.data/.bss do arquivo: o tools/splat_config.py confere
                endereco = (final - adendo) & 0xFFFFFFFF
                nome = simb['nome'] if simb['tipo'] != STT_SECTION else ''
                if not nome:
                    erros.append(f'{onde} usa a seção {alvo_sec["nome"]} sem nome de símbolo (não suportado)')
                    continue
                if elf_obj.eh_codigo(alvo_sec['nome']) and self.ini <= endereco < self.fim:
                    erros.append(f'{onde} aponta para {nome} em 0x{endereco:08X}, dentro do arquivo, mas essa '
                                 'cópia não foi mantida')
                if fora.setdefault(nome, endereco) != endereco:
                    erros.append(f'{nome} aparece em 0x{fora[nome]:08X} e em 0x{endereco:08X} no original')
                # dados COMDAT: ficam no original; as relocações deles também têm de concordar
                if not elf_obj.eh_codigo(alvo_sec['nome']):
                    inicio_sec = (endereco - simb['valor']) & 0xFFFFFFFF
                    if si not in dados_vistos:
                        dados_vistos[si] = inicio_sec
                        fila.append((alvo_sec, inicio_sec))
                    elif dados_vistos[si] != inicio_sec:
                        erros.append(f'{alvo_sec["nome"]} aparece em dois lugares do original')
        return erros, fora, dados_vistos

    def resolver(self):
        candidatas = self.disposicoes()
        if not candidatas:
            raise SystemExit(f'{self.obj.caminho}: nenhuma escolha de cópias COMDAT reproduz o original em '
                             f'0x{self.ini:08X}-0x{self.fim:08X} (o código não bate, ou o arquivo tem outro tamanho)')
        boas, motivos = [], []
        for m in candidatas[:MAX_SOLUCOES]:
            erros, fora, dados = self.conferir(m)
            (motivos if erros else boas).append((m, erros or fora, dados))
        if len(boas) == 1:
            return boas[0]
        if not boas:
            raise SystemExit(f'{self.obj.caminho}: os bytes batem, mas as relocações contradizem o original:\n  '
                             + '\n  '.join(motivos[0][1][:8]))
        desc = ['  mantidas: ' + ', '.join(self.obj.secoes[i]['nome'] for i in sorted(m)) for m, _f, _d in boas]
        raise SystemExit(f'{self.obj.caminho}: mais de uma escolha de cópias COMDAT reproduz o original:\n'
                         + '\n'.join(desc[:6]))


def aplicar(caminho, obj, secoes, mantidas):
    """Descarta as `secoes`: tira o SHF_ALLOC, renomeia cada uma para `.comdat_descartada<nome>` e torna os
    símbolos delas globais indefinidos (mesmo nome). O nome novo é preciso porque o ld põe uma seção que o
    linker script pede pelo nome mesmo sem SHF_ALLOC; com outro nome ela cai no `/DISCARD/`.

    As cópias de código `mantidas` passam a se chamar `.text.<função>`, o nome que o -ffunction-sections dá
    a uma função comum: o linker script as pega com as outras (`.text.*`), na ordem do objeto; o objdiff as
    compara como as outras funções; e o ld moderno não aplica a elas a deduplicação por nome que faz com
    `.gnu.linkonce.*`."""
    d = bytearray(open(caminho, 'rb').read())
    shoff, = struct.unpack_from('<I', d, 0x20)
    shentsize, _shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
    nomes = bytearray(obj.secoes[shstrndx]['dados'])
    for i in secoes:
        h = shoff + i * shentsize
        flags, = struct.unpack_from('<I', d, h + 8)
        struct.pack_into('<I', d, h + 8, flags & ~elf_obj.SHF_ALLOC)
        struct.pack_into('<I', d, h, len(nomes))
        nomes += (PREFIXO + obj.secoes[i]['nome']).encode() + b'\0'
    for i in mantidas:
        struct.pack_into('<I', d, shoff + i * shentsize, len(nomes))
        nomes += ('.text.' + obj.secoes[i]['nome'][len('.gnu.linkonce.t.'):]).encode() + b'\0'
    # a tabela de nomes de seção cresce: vai para o fim do arquivo
    while len(d) % 4:
        d.append(0)
    struct.pack_into('<II', d, shoff + shstrndx * shentsize + 16, len(d), len(nomes))
    d.extend(nomes)
    tab = next(s for s in obj.secoes if s['tipo'] == elf_obj.SHT_SYMTAB)
    off_tab, = struct.unpack_from('<I', d, shoff + tab['i'] * shentsize + 16)
    vivas = {s['i'] for s in obj.secoes if s['flags'] & elf_obj.SHF_ALLOC and s['i'] not in secoes}
    for k, simb in enumerate(obj.simbolos):
        if simb['secao'] not in secoes:
            continue
        if simb['bind'] == STB_LOCAL:
            # um símbolo local de seção descartada só pode ser usado por ela mesma
            for s in obj.secoes:
                if s['info'] in vivas and s['tipo'] == elf_obj.SHT_REL and any(
                        si == k for _o, _t, si in obj.relocs.get(s['info'], [])):
                    sys.exit(f'{caminho}: {obj.secoes[s["info"]]["nome"]} usa o símbolo local '
                             f'"{simb["nome"]}" de {obj.secoes[simb["secao"]]["nome"]}, que é descartada')
            continue
        struct.pack_into('<IIBBH', d, off_tab + 16 * k + 4, 0, 0, (STB_GLOBAL << 4) | 0, 0, 0)
    open(caminho, 'wb').write(d)


def corrigir(caminho, ini, fim, elf):
    obj = elf_obj.Objeto(caminho)
    if not any(comdat(s['nome']) and s['flags'] & elf_obj.SHF_ALLOC for s in obj.secoes):
        return None
    p = Problema(obj, ini, fim, elf_obj.Original(elf))
    mantidas, fora, dados = p.resolver()
    for si, va in dados.items():
        if not p.bate(obj.secoes[si], va):
            sys.exit(f'{caminho}: {obj.secoes[si]["nome"]} não é o que o original tem em 0x{va:08X}')
    descartadas = {s['i'] for s in p.codigo if s['i'] not in mantidas} | {s['i'] for s in p.dados}
    aplicar(caminho, obj, descartadas, [i for i in mantidas if comdat(obj.secoes[i]['nome'])])
    return mantidas, fora


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('objeto')
    ap.add_argument('--inicio', type=lambda x: int(x, 0), required=True, help='endereço do arquivo no EBOOT')
    ap.add_argument('--fim', type=lambda x: int(x, 0), required=True, help='fim do código do arquivo no EBOOT')
    ap.add_argument('--elf', required=True, help='base/EBOOT.elf')
    ap.add_argument('-v', action='store_true', help='mostra o que foi mantido e descartado')
    a = ap.parse_args()
    r = corrigir(a.objeto, a.inicio, a.fim, a.elf)
    if a.v and r:
        mantidas, fora = r
        obj = elf_obj.Objeto(a.objeto)
        for i, va in sorted(mantidas.items(), key=lambda x: x[1]):
            print(f'  0x{va:08X} {obj.secoes[i]["nome"]}')
        for s in obj.secoes:
            if s['nome'].startswith(PREFIXO):
                print(f'  descartada {s["nome"][len(PREFIXO):]}')
        for n, va in sorted(fora.items(), key=lambda x: x[1]):
            print(f'  fora    {n} = 0x{va:08X}')


if __name__ == '__main__':
    main()
