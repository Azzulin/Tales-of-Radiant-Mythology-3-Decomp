// 0x08AAF3F8, 24 B: setter and getter of a one-byte flag that only these two functions use.
// The flag is the first T-61 test of a file that owns its .bss.

static unsigned char s_flag;   /* 0x099AAF5C */

extern "C" void func_08AAF3F8(unsigned char v)
{
    s_flag = v;
}

extern "C" unsigned char func_08AAF404()
{
    return s_flag;
}
