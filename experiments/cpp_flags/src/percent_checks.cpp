// Three callers of 0x0883B1F8 (src/percent.cpp, a * 100 / b) on the object found by 0x08837DA4.
struct Ratio;
extern Ratio* Find_08837DA4(void* key);
extern "C" int f_0883B1F8(Ratio* r);
extern int Check_0883ACD4(Ratio* r, int what);

// 0x0881E2D4, 40 B: below 40 %?
extern "C" int f_0881E2D4(void* key)
{
    return f_0883B1F8(Find_08837DA4(key)) < 40;
}

// 0x0881F1CC, 40 B: below 20 %? (the first argument is unused, probably `this`)
extern "C" int f_0881F1CC(void* self, void* key)
{
    return f_0883B1F8(Find_08837DA4(key)) < 20;
}

// 0x0881FE64, 44 B: check 3 on the same object is not positive.
extern "C" int f_0881FE64(void* self, void* key)
{
    return Check_0883ACD4(Find_08837DA4(key), 3) <= 0;
}
