// 0x0883B1F8 (alfa_6C73AD38), 52 B: a * 100 / b, 0 when a is 0 (signed division, zero check).
struct Ratio {
    char pad[0x1C];
    int a;
    int b;
};

extern "C" int f_0883B1F8(Ratio* r)
{
    if (r->a == 0)
        return 0;
    return r->a * 100 / r->b;
}
