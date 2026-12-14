#ifndef RM3_UNKNOWN_FUNCTIONS_H
#define RM3_UNKNOWN_FUNCTIONS_H

/*
 * Functions still in assembly, and globals of files not decompiled yet, that C/C++ code calls or reads.
 * They keep splat's names (func_XXXXXXXX, D_XXXXXXXX) with C linkage, so C++ and assembly refer to the
 * same symbol; the address comes from the original binary at each use. Sorted by address. A member
 * function goes in its class's header instead.
 */

struct Unk0883B1F8;
struct Unk088053B8;
struct Unk08A548F4;
struct Unk08A558F4;
class Unk08D05260;

extern "C" {
Unk088053B8* func_088053B8();
int func_0881B344(void* a, void* b, void (*cb)());
void func_0881B484();
Unk0883B1F8* func_08837DA4(void* key);
int func_0883ACD4(Unk0883B1F8* r, int what);
int func_0883B1F8(Unk0883B1F8* r);
void* func_08A548E8();
Unk08A548F4* func_08A548F4();
void func_08A555E8(int a);
int func_08A55AA4();
void func_08A558F4(Unk08A558F4* items, int (*cb)(), int x, int y, int w, int h, int a, int b, int c);
float func_08A58654(Unk08A548F4* o);
float func_08A586B4(Unk08A548F4* o);
void func_08A58914(Unk08A548F4* o);
void func_08A59C48(void* o, int id);
int func_08A5DEB8(Unk08D05260* o);
void func_08A9CBA8(Unk088053B8* o);
void func_08A9CBB4(Unk088053B8* o);
void func_08AAF5D0(void* p);
void func_08AAF62C(void* p);
float func_08AB2ED8();

extern int D_08D46CF0;   /* three globals of other files that 0x0895136C adds up */
extern int D_08D46CF4;
extern int D_08D46D08;
extern const char* D_08D65838;   /* string pointers of another file that block 29's table uses */
extern const char* D_08D6583C;
extern const char* D_08D65840;
extern const char* D_08D65844;
extern int D_08D9A11C;   /* the pair that func_088055A0 sets */
extern int D_08D9A120;
}

#endif
