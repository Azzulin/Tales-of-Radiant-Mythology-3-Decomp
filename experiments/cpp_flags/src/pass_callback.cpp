// 0x0881B514 (alfa_6D8BDF09), 32 B: forward both arguments to 0x0881B344 with a fixed callback
// (the function at 0x0881B484).
extern int Register_0881B344(void* a, void* b, void (*cb)());
extern void Callback_0881B484();

extern "C" int f_0881B514(void* a, void* b)
{
    return Register_0881B344(a, b, Callback_0881B484);
}
