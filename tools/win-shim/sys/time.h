#ifndef WIN_SHIM_SYS_TIME_H
#define WIN_SHIM_SYS_TIME_H
#include <winsock2.h>

static inline int gettimeofday(struct timeval * tv, void * tz)
{
	FILETIME ft;
	unsigned long long t;
	(void)tz;
	GetSystemTimeAsFileTime(&ft);
	t = (((unsigned long long)ft.dwHighDateTime << 32) | ft.dwLowDateTime) / 10 - 11644473600000000ULL;
	tv->tv_sec = (long)(t / 1000000ULL);
	tv->tv_usec = (long)(t % 1000000ULL);
	return 0;
}
#endif
