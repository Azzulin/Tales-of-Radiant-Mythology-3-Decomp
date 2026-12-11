// 0x08A56F70, 952 of 1,200 B: block 29 of the map, one file. A small menu: a table of two entries
// (0x08D82E28) whose functions each open a window of class Unk08D05260 or Unk08D05450, sized from a float
// range that one of two flags picks; two functions that draw a random value in the same ranges; and the
// function that shows the menu.
//
// Still in assembly: the static initializer (0x08A573A8) and _GLOBAL__I_ (0x08A57400). The labels of the
// table come from string pointers of another file, so they are not constant. The original keeps the rest
// of the table as static data and stores only the four labels at startup; psp-gcc 1.7.1 (GCC 3.3.3)
// initializes the whole table at startup and puts it in .bss (P-NOVO). Here the table holds only its
// static part, which is what the original .data has; NON_MATCHING shows the probable source.
#include "unknown.h"

extern "C" int func_08A56F70();
extern "C" int func_08A570FC();
extern "C" int func_08A55778();

extern "C" int func_08A56F70()
{
    func_08A59C48(func_08A548E8(), 0x8D);
    func_08A58914(func_08A548F4());
    func_08A9CBA8(func_088053B8());
    unsigned char kind = func_08A548F4()->m_7B2;
    float lo, hi;
    if (kind) {
        lo = 0.8f;
        hi = 1.2f;
    } else {
        lo = 0.9f;
        hi = 1.1f;
    }
    Unk08D05260* w = new Unk08D05260(kind, func_08A58654(func_08A548F4()), lo, hi);
    if (w) {
        w->v9(0x78, 0x30);
        func_088053B8()->v42(w);
        w->v17();
        func_08A9CBB4(func_088053B8());
        if (!func_08A5DEB8(w))
            func_08A548F4()->m_7AC = 2;
        else
            func_08A548F4()->m_7B0 = 0;
        w->v18();
        delete w;
        func_08A59C48(func_08A548E8(), 0x89);
    }
    return 0;
}

extern "C" int func_08A570FC()
{
    func_08A59C48(func_08A548E8(), 0x8B);
    func_08A58914(func_08A548F4());
    func_08A9CBA8(func_088053B8());
    unsigned char kind = func_08A548F4()->m_7B3;
    float lo, hi;
    if (kind) {
        lo = 0.8f;
        hi = 1.2f;
    } else {
        lo = 0.9f;
        hi = 1.1f;
    }
    Unk08D05450* w = new Unk08D05450(kind, func_08A586B4(func_08A548F4()), lo, hi);
    if (w) {
        w->v9(0x78, 0x30);
        func_088053B8()->v42(w);
        w->v17();
        func_08A9CBB4(func_088053B8());
        if (!func_08A5DEB8(w))
            func_08A548F4()->m_7AC = 3;
        else
            func_08A548F4()->m_7B0 = 0;
        w->v18();
        delete w;
        func_08A59C48(func_08A548E8(), 0x89);
    }
    return 0;
}

#ifdef NON_MATCHING
Unk08A558F4 g_08D82E28[] = {
    { D_08D65838, func_08A56F70, 0, D_08D65840 },
    { D_08D6583C, func_08A570FC, 0, D_08D65844 },
    { 0, func_08A55778, 0, 0 },
};
#else
Unk08A558F4 g_08D82E28[] = {
    { 0, func_08A56F70, 0, 0 },
    { 0, func_08A570FC, 0, 0 },
    { 0, func_08A55778, 0, 0 },
};
#endif

extern "C" int func_08A57288()
{
    func_08A555E8(0);
    func_08A558F4(g_08D82E28, func_08A55AA4, 0x78, 0x30, 0x78, 0x20, -1, 1, 0);
    return 0;
}

extern "C" float func_08A572D8()
{
    float lo, hi;
    if (func_08A548F4()->m_7B2) {
        lo = 0.8f;
        hi = 1.2f;
    } else {
        lo = 0.9f;
        hi = 1.1f;
    }
    return lo + (hi - lo) * func_08AB2ED8();
}

extern "C" float func_08A57340()
{
    float lo, hi;
    if (func_08A548F4()->m_7B3) {
        lo = 0.8f;
        hi = 1.2f;
    } else {
        lo = 0.9f;
        hi = 1.1f;
    }
    return lo + (hi - lo) * func_08AB2ED8();
}
