#!/usr/bin/env python3
"""Levantamento do EBOOT descriptografado do RM3 para a decompilação (P-98).

Só leitura, só biblioteca padrão. Reproduz todos os números do LEVANTAMENTO.md:
seções do ELF, estimativa de funções, fronteiras exatas do .eh_frame, construtores
estáticos (.ctors), bibliotecas importadas/exportadas, NIDs da sceLibc resolvidos por
SHA-1 e caminhos de código-fonte que sobraram no .rodata.

Uso:
    py rm3-decomp/ferramentas/eboot_levantamento.py <EBOOT_dec_LIMPO.bin> [--nomes-libc saida.csv]

O arquivo do PPSSPP tem 336 bytes de cauda cifrada depois do ELF (P-41.2): o leitor corta
em ELF_SIZE e não altera o arquivo.
"""
import argparse
import csv
import hashlib
import re
import struct
import sys

ELF_SIZE = 5862704
SHA256_LIMPO = '59ada394a8e25894a1d44c1a62236c715e9f5ee4bea02513fc4f9e58ea94fb2a'  # dump inteiro
SHA256_ELF = 'd87163b520360cf1741fdd277f2bb3756f1bd1af4a0ca50f9fd35f1310a2462f'  # base/EBOOT.elf
NUL = b'\x00'

# Nomes de libc (newlib) candidatos. O NID de uma exportação PSP é os 4 primeiros bytes do
# SHA-1 do nome, lidos em little-endian. Nome que não está aqui só fica sem resolver.
LIBC = """
abort abs acos acosf acosh asin asinf asinh atan atan2 atan2f atanf atanh atexit atof atoi atol atoll
bcmp bcopy bsearch bzero calloc cbrt cbrtf ceil ceilf clearerr clock copysign copysignf cos cosf cosh
coshf ctime asctime difftime div erf erff exit _exit exp exp2 expf expm1 fabs fabsf fclose fdopen feof
ferror fflush ffs fgetc fgetpos fgets fileno finite finitef floor floorf fmax fmaxf fmin fminf fmod fmodf
fopen fprintf fputc fputs fread free freopen frexp frexpf fscanf fseek fsetpos ftell fwrite getc getchar
getenv gets gmtime gettimeofday hypot hypotf index isalnum isalpha isascii isblank iscntrl isdigit isgraph
isinf isinff islower isnan isnanf isprint ispunct isspace isupper isxdigit labs ldexp ldexpf ldiv llabs
lldiv localtime log log10 log10f log1p log2 logf longjmp lrint lrintf lround lroundf malloc memalign
mblen mbstowcs mbtowc memccpy memchr memcmp memcpy memmove memset mktime modf modff nan nanf
nearbyint perror pow powf printf putc putchar puts qsort rand rand_r random realloc remove rename
rewind rindex rint rintf round roundf scalbn scalbnf scanf setbuf setjmp setvbuf sin sinf sinh sinhf
snprintf sprintf sqrt sqrtf srand srandom sscanf strcasecmp strcat strchr strcmp strcoll strcpy strcspn
strdup strerror strftime strlen strlwr strncasecmp strncat strncmp strncpy strndup strnlen strpbrk
strrchr strsep strspn strstr strtod strtof strtok strtok_r strtol strtoll strtoul strtoull strupr strxfrm
tan tanf tanh tanhf time tmpfile tmpnam tolower toupper trunc truncf ungetc vfprintf vfscanf vprintf
vscanf vsnprintf vsprintf vsscanf wcslen wcscpy wcscmp wcstombs wctomb errno __errno _impure_ptr
__ctype_ptr _ctype_ environ __assert __assert_func _sbrk sbrk _malloc_r _free_r _realloc_r
_calloc_r _sprintf_r _vfprintf_r _printf_r _fopen_r _fclose_r _fread_r _fwrite_r _fseek_r _ftell_r
""".split()


def nid(nome):
    return struct.unpack('<I', hashlib.sha1(nome.encode()).digest()[:4])[0]


class Elf:
    def __init__(self, dados):
        self.d = dados
        self.entry, = struct.unpack_from('<I', dados, 0x18)
        shoff, = struct.unpack_from('<I', dados, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', dados, 0x2E)
        brutas = [struct.unpack_from('<IIIIIIIIII', dados, shoff + i * shentsize)
                  for i in range(shnum)]
        tab = brutas[shstrndx][4]
        self.secoes = {}
        for s in brutas:
            nome = dados[tab + s[0]:dados.index(NUL, tab + s[0])].decode()
            self.secoes[nome] = {'tipo': s[1], 'vaddr': s[3], 'off': s[4], 'tam': s[5]}
        # PT_LOAD único, vaddr = off + delta (P-41.3)
        phoff, = struct.unpack_from('<I', dados, 0x1C)
        _, p_off, p_vaddr = struct.unpack_from('<III', dados, phoff)
        self.delta = p_vaddr - p_off

    def bytes_secao(self, nome):
        s = self.secoes[nome]
        return self.d[s['off']:s['off'] + s['tam']]

    def u32(self, va):
        return struct.unpack_from('<I', self.d, va - self.delta)[0]

    def cstr(self, va):
        o = va - self.delta
        return self.d[o:self.d.index(NUL, o)].decode('latin1')


def bibliotecas(elf, secao, tam_fixo):
    """Lê .lib.ent ou .lib.stub. tam_fixo: formato do registro (ent=16 B / stub=20 B mínimos)."""
    s = elf.secoes[secao]
    off, fim = s['off'], s['off'] + s['tam']
    out = []
    while off < fim:
        if tam_fixo == 'ent':
            nome_p, _v, _a, entlen, nvar, nfunc, tab = struct.unpack_from('<IHHBBHI', elf.d, off)
        else:
            nome_p, _v, _a, entlen, nvar, nfunc, tab, _f = struct.unpack_from('<IHHBBHII', elf.d, off)
        if entlen == 0:
            break
        nome = elf.cstr(nome_p) if nome_p else '(modulo)'
        out.append((nome, nfunc, nvar, tab))
        off += entlen * 4
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('eboot')
    ap.add_argument('--nomes-libc', help='grava CSV endereco,nome das funções sceLibc resolvidas')
    a = ap.parse_args()

    bruto = open(a.eboot, 'rb').read()
    sha = hashlib.sha256(bruto).hexdigest()
    print(f'arquivo: {len(bruto)} B  sha256 {sha}')
    if sha not in (SHA256_LIMPO, SHA256_ELF):
        print('AVISO: não é o EBOOT limpo (nem o dump, nem base/EBOOT.elf). '
              'Os números abaixo não valem para a base.')
    d = bruto[:ELF_SIZE]
    elf = Elf(d)

    print(f'\nentry 0x{elf.entry:08X}  vaddr = off + 0x{elf.delta:08X}')
    for nome, s in elf.secoes.items():
        if nome:
            print(f'  {nome:24s} vaddr 0x{s["vaddr"]:08X}  {s["tam"]:>10,} B')

    # --- código ---
    txt = elf.bytes_secao('.text')
    palavras = struct.unpack(f'<{len(txt) // 4}I', txt[:len(txt) // 4 * 4])
    jr_ra = sum(1 for w in palavras if w == 0x03E00008)
    prologos = sum(1 for w in palavras if (w >> 16) == 0x27BD and (w & 0x8000))
    print(f'\n.text: {len(palavras):,} instruções; {prologos:,} prólogos "addiu sp,sp,-N"; '
          f'{jr_ra:,} "jr ra"  (estimativa de funções: entre os dois)')

    # --- .eh_frame: fronteiras exatas das funções C++ com tabela de exceção ---
    eh = elf.bytes_secao('.eh_frame')
    o = cie = fde = 0
    while o + 8 <= len(eh):
        ln, cid = struct.unpack_from('<II', eh, o)
        if ln == 0:
            break
        if cid == 0:
            cie += 1
        else:
            fde += 1
        o += 4 + ln
    print(f'.eh_frame: {cie} CIE, {fde} FDE (= {fde} funções com início e tamanho exatos)')

    ctors = elf.bytes_secao('.ctors')
    cs = struct.unpack(f'<{len(ctors) // 4}I', ctors)
    reais = [c for c in cs if c not in (0, 0xFFFFFFFF)]
    print(f'.ctors: {len(cs)} palavras, {len(reais)} construtores estáticos '
          f'(≈ unidades de compilação C++ com objeto global)')

    # --- importações ---
    imps = bibliotecas(elf, '.lib.stub', 'stub')
    sony = [(n, f) for n, f, _v, _t in imps if n.startswith('sce') or n[0].isupper()]
    outros = [n for n, f, _v, _t in imps if not (n.startswith('sce') or n[0].isupper())]
    print(f'\nimportações: {len(imps)} bibliotecas; {len(sony)} do sistema, '
          f'{len(outros)} de módulos do próprio jogo (battle_prx)')
    for n, f in sony:
        print(f'  {n:24s} {f:3d} funções')

    # --- exportações + NIDs da libc ---
    exps = bibliotecas(elf, '.lib.ent', 'ent')
    resolvidos = []
    tabela = {nid(n): n for n in LIBC}
    for nome, nfunc, nvar, tab in exps:
        n = nfunc + nvar
        nids = [elf.u32(tab + 4 * i) for i in range(n)]
        ends = [elf.u32(tab + 4 * (n + i)) for i in range(n)]
        acertos = [(e, tabela[x]) for x, e in zip(nids, ends) if x in tabela]
        print(f'exporta {nome:16s} {nfunc:5d} funções {nvar:4d} variáveis; '
              f'resolvidos por SHA-1 da libc: {len(acertos)}')
        if nome == 'sceLibc':
            resolvidos = acertos
    if a.nomes_libc:
        with open(a.nomes_libc, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['vaddr', 'nome'])
            for e, n in sorted(resolvidos):
                w.writerow([f'0x{e:08X}', n])
        print(f'  -> {len(resolvidos)} nomes gravados em {a.nomes_libc}')

    # --- caminhos de fonte no .rodata ---
    ro = elf.bytes_secao('.rodata')
    caminhos = sorted(set(m.decode() for m in re.findall(rb'[\w/.]+\.(?:cpp|c)(?=\x00)', ro)))
    jogo = [c for c in caminhos if '/trunk/src/' in c]
    print(f'\ncaminhos de código-fonte no .rodata: {len(caminhos)} '
          f'({len(jogo)} do jogo, {len(caminhos) - len(jogo)} de biblioteca de terceiros)')
    for c in jogo:
        print('  ' + c.split('/trunk/')[1])
    gcc = [s for s in ('.eh_frame', '.gcc_except_table', '.jcr', '.ctors') if s in elf.secoes]
    print(f'\nmarcas de GCC/C++: seções {", ".join(gcc)}; '
          f'"__cxxabiv1" x{ro.count(b"__cxxabiv1")}; "FontCache.cpp" x{ro.count(b"FontCache.cpp")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
