#!/usr/bin/env python3
"""Ajustes no asm que o splat gera, para o binutils montar byte a byte igual (T-51, T-61).

1. VFPU vira `.word`. O binutils (2.41 em diante, `-march=allegrex`) monta todo o Allegrex menos a VFPU.
   Cada linha de instrução do spimdisasm traz os bytes originais no comentário (`/* ROM VRAM BYTES */`);
   quando o opcode desses bytes é da VFPU, a instrução vira `.word 0x........` com o texto original no
   comentário. Um desvio da VFPU (`bvf`/`bvt`) deixa de acompanhar se o código mudar de lugar:
   irrelevante para o build idêntico.
2. `.align 0` depois de cada `.section`. O gas do MIPS alinha `.word`/`.float`/`.double` sozinho,
   relativo ao começo da seção. Com os dados divididos em pedaços (um por arquivo C/C++, T-61), um
   pedaço pode começar num endereço que não é múltiplo de 8, e aí um `.double` ganharia 4 bytes de
   enchimento. `.align 0` desliga isso até a próxima seção; no asm do splat toda posição já é explícita.

    python3 tools/asm_fixes.py <pasta asm> [...]     # altera os .s no lugar; rodar de novo não muda nada

Só biblioteca padrão.
"""
import os
import re
import sys

# opcodes (bits 31..26) da VFPU: COP2 (mfv/mtv/bvf...), VFPU0..7, lv/sv (.s, .q, lvl/lvr, svl/svr)
VFPU = {0x12, 0x18, 0x19, 0x1B, 0x32, 0x34, 0x35, 0x36, 0x37, 0x3A, 0x3C, 0x3D, 0x3E, 0x3F}
LINHA = re.compile(r'^(\s*)/\* ([0-9A-F]+) ([0-9A-F]{8}) ([0-9A-F]{8}) \*/(\s+)(\S.*)$')


vfpu = [0]


def corrigir(caminho):
    with open(caminho, encoding='utf-8') as f:
        linhas = f.read().split('\n')
    n = 0
    novas = []
    for i, ln in enumerate(linhas):
        novas.append(ln)
        if ln.startswith('.section') and (i + 1 >= len(linhas) or linhas[i + 1].strip() != '.align 0'):
            novas.append('.align 0')
            n += 1
    linhas = novas
    for i, ln in enumerate(linhas):
        m = LINHA.match(ln)
        if not m or m.group(6).startswith('.'):
            continue
        b = bytes.fromhex(m.group(4))
        w = int.from_bytes(b, 'little')
        if w >> 26 in VFPU:
            ind, rom, vram, raw, esp, texto = m.groups()
            linhas[i] = f'{ind}/* {rom} {vram} {raw} */{esp}.word 0x{w:08X} /* {texto} */'
            n += 1
            vfpu[0] += 1
    if n:
        with open(caminho, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(linhas))
    return n


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    total = arquivos = 0
    for raiz in sys.argv[1:]:
        for pasta, _d, nomes in os.walk(raiz):
            for nome in nomes:
                if nome.endswith('.s'):
                    n = corrigir(os.path.join(pasta, nome))
                    total += n
                    arquivos += 1 if n else 0
    print(f'asm_fixes: {vfpu[0]} instruções da VFPU viraram .word; {arquivos} arquivos ajustados')


if __name__ == '__main__':
    main()
