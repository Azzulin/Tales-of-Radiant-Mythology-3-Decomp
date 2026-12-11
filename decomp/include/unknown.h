#ifndef RM3_UNKNOWN_H
#define RM3_UNKNOWN_H

/*
 * Types and functions not identified yet.
 *
 * A type here is a partial view: only the fields that decompiled code touches, at their offsets. It is
 * named after the first function (or vtable) that shows it, `UnkXXXXXXXX`, until its real name is
 * known. Then the real type replaces the view here, never inside a .cpp (CONVENTIONS.md, package T-60).
 *
 * Functions that are still assembly keep splat's name, `func_XXXXXXXX`, with C linkage, so C++ code
 * and assembly refer to the same symbol.
 */

struct Vec4i {
    int x, y, z, w;
};

/* func_088065DC: something that moves towards a target vector. */
struct Unk088065DC {
    char pad000[0x420];
    Vec4i cur;      /* +0x420 */
    Vec4i target;   /* +0x430 */
    char pad440[0x45C - 0x440];
    int a;          /* +0x45C */
    int b;          /* +0x460 */
    char pad464[0x470 - 0x464];
    Vec4i prev;     /* +0x470 */
    char flag;      /* +0x480 */
};

/* func_0880B5FC: an object that calls slot 4 of a handler it holds. */
struct Unk0880B5FCHandler {
    virtual void v0();
    virtual void v1();
    virtual void v2();
    virtual void v3();
    virtual void v4();
};

struct Unk0880B5FC {
    int m_00;
    Unk0880B5FCHandler* m_handler;   /* +0x04 */
};

/* Class whose vtable slots start at 0x08B2E8D0 (the vtable itself, _ZTV, starts 8 bytes earlier).
 * Its two constructor copies are at 0x0882C2C4 (C2) and 0x0882C2EC (C1). The vtable symbol is defined
 * in decomp/undefined_syms.txt. */
class Unk08B2E8D0 {
public:
    Unk08B2E8D0(int owner);
    virtual ~Unk08B2E8D0();
    int m_owner;   /* +0x04 */
    int m_08;
    int m_0C;
    int m_kind;    /* +0x10 */
    int m_14;
};

/* func_088386B0: owner of a bit array at +0x144. */
struct Unk088386B0 {
    char pad000[0x144];
    unsigned int bits[8];
};

/* func_0883B1F8: two counters at +0x1C and +0x20 (value and total). */
struct Unk0883B1F8 {
    char pad000[0x1C];
    int a;   /* +0x1C */
    int b;   /* +0x20 */
};

/* func_08845D28: owner of 16 pointer slots at +0x104. */
struct Unk08845D28 {
    char pad000[0x104];
    void* slot[16];
};

/* func_0887CE58: two floats at +0x108 and +0x10C. */
struct Unk0887CE58 {
    char pad000[0x108];
    float m_108;
    float m_10C;
};

/* func_08947278: a vector of three floats. */
struct Vec3f {
    float x, y, z;
};

extern "C" {
extern int D_08D46CF0;   /* three globals of other files that 0x0895136C adds up */
extern int D_08D46CF4;
extern int D_08D46D08;
int func_0881B344(void* a, void* b, void (*cb)());
void func_0881B484();
Unk0883B1F8* func_08837DA4(void* key);
int func_0883ACD4(Unk0883B1F8* r, int what);
int func_0883B1F8(Unk0883B1F8* r);
}

#endif
