// 0x0883DD94, 92 B: split value into decimal digits (lowest first), at most max of them.
// Returns the digit count. The first argument is unused (probably `this`).
// Several natural shapes match; one that folds % and /= into one expression does not.
extern "C" int f_0883DD94(void* self, int max, int value, int* out)
{
    int i;
    for (i = 0; i < max; i++) {
        *out = value % 10;
        out++;
        value /= 10;
        if (value == 0)
            break;
    }
    return i + 1;
}
