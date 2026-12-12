/* Byte order for the clang/MSVC build: x86-64 Windows is little-endian. Leaving these undefined makes x.h pick the
   big-endian branch (0 == 0) and byte-swap every payload, so they must be defined here. */
#ifndef WIN_SHIM_SYS_PARAM_H
#define WIN_SHIM_SYS_PARAM_H
#define LITTLE_ENDIAN 1234
#define BIG_ENDIAN 4321
#define BYTE_ORDER LITTLE_ENDIAN
#endif
