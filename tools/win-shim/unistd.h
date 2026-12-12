#ifndef WIN_SHIM_UNISTD_H
#define WIN_SHIM_UNISTD_H
#include <windows.h>

static inline void usleep(unsigned long us)
{
	Sleep((DWORD)((us + 999) / 1000));
}
#endif
