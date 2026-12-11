#ifndef _TIME_H_
#define _TIME_H_
#include <stddef.h>
typedef long clock_t;
typedef long time_t;
#define CLOCKS_PER_SEC 1000000
clock_t clock(void);
time_t time(time_t *);
#endif
