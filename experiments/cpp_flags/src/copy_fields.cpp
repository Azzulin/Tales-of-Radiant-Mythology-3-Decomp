// 0x088065DC, 84 B: keep the current vector, set a new target, raise a flag, clear two fields.
struct Vec4 {
    int x, y, z, w;
};

struct Mover {
    char pad[0x420];
    Vec4 cur;       // +0x420
    char pad2[0x00];
    Vec4 target;    // +0x430
    char pad3[0x45C - 0x440];
    int a;          // +0x45C
    int b;          // +0x460
    char pad4[0x470 - 0x464];
    Vec4 prev;      // +0x470
    char flag;      // +0x480
};

extern "C" void f_088065DC(Mover* m, const Vec4* v)
{
    m->target = *v;
    m->flag = 1;
    m->prev = m->cur;
    m->b = 0;
    m->a = 0;
}
