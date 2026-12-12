#!/usr/bin/env bash
# Experimental PRoot build for Android x86. Writes only to the supplied directory.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:?Supply an output directory}
NDK=${ANDROID_NDK_HOME:-${ANDROID_NDK_LATEST_HOME:-}}
if [[ -z "$NDK" ]]; then
  NDK=$(find "$ANDROID_HOME/ndk" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
fi
TOOL="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
test -x "$TOOL/i686-linux-android26-clang"
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/inc/linux" "$WORK/inc/sys" "$WORK/lib"
tar -xzf "$ROOT/third_party/sources/termux-proot-v5.1.107.102.tar.gz" -C "$WORK"
# This upstream source uses strcmp/memset without the required header; Clang 17 rejects it.
sed -i '/#include <stdlib.h>/a #include <string.h>' "$WORK/proot-5.1.107.102/src/extension/ashmem_memfd/ashmem_memfd.c"
# Log cached registers before writing them back to Android for this diagnostic build.
python3 - "$WORK/proot-5.1.107.102/src/tracee/seccomp.c" <<'PYCODE'
import sys
p=sys.argv[1]
s=open(p).read()
a=s.index('\tcase PR_chmod:'); b=s.index('\n\tcase PR_chown:',a)
chunk=s[a:b]
chunk=chunk.replace('\t\trestart_syscall_after_seccomp(tracee);','\t\tprint_current_regs(tracee, 1, "NEMESIS_CHMOD_REWRITE");\n\t\trestart_syscall_after_seccomp(tracee);')
s=s[:a]+chunk+s[b:]
needle = "\tinstr_pointer = peek_reg(tracee, CURRENT, INSTR_POINTER);\n\tpoke_reg(tracee, INSTR_POINTER, instr_pointer - get_systrap_size(tracee));"
replacement = """\tinstr_pointer = peek_reg(tracee, CURRENT, INSTR_POINTER);
#if defined(ARCH_X86)
\tif (get_sysnum(tracee, CURRENT) == PR_fchmodat) {
\t\tunsigned char bytes[16] = {0};
\t\tword_t sp = peek_reg(tracee, CURRENT, STACK_POINTER);
\t\tint ok = read_data(tracee, bytes, instr_pointer - 8, sizeof(bytes));
\t\tVERBOSE(tracee, 1, "NEMESIS_IP ip=%lx sp=%lx read=%d code=%02x%02x%02x%02x%02x%02x%02x%02x|%02x%02x%02x%02x%02x%02x%02x%02x stack=%lx,%lx,%lx,%lx",
\t\t    instr_pointer, sp, ok, bytes[0],bytes[1],bytes[2],bytes[3],bytes[4],bytes[5],bytes[6],bytes[7],bytes[8],bytes[9],bytes[10],bytes[11],bytes[12],bytes[13],bytes[14],bytes[15],
\t\t    peek_word(tracee, sp),peek_word(tracee, sp+4),peek_word(tracee, sp+8),peek_word(tracee, sp+12));
\t}
#endif
#if defined(ARCH_X86)
\t/* Linux i386 compat SYSCALL (0f 05) takes argument 2 in EBP,
\t * not ECX; the kernel populates ECX from EBP in ptrace regs.
\t * This diagnostic patch does not yet handle changed argument 6. */
\tunsigned char opcode[2] = {0};
\tif (read_data(tracee, opcode, instr_pointer - 2, 2) == 0
\t    && opcode[0] == 0x0f && opcode[1] == 0x05) {
\t\ttracee->_regs[CURRENT].ebp = peek_reg(tracee, CURRENT, SYSARG_2);
\t}
#endif
\tpoke_reg(tracee, INSTR_POINTER, instr_pointer - get_systrap_size(tracee));"""
assert needle in s
s=s.replace(needle,replacement,1)
needle="\tpush_specific_regs(tracee, false);\n}"
replacement="""\tint pushed = push_specific_regs(tracee, false);
#if defined(ARCH_X86)
\tif (get_sysnum(tracee, CURRENT) == PR_fchmodat) {
\t\tint fetched = fetch_regs(tracee);
\t\tVERBOSE(tracee, 1, "NEMESIS_PUSH push=%d fetch=%d", pushed, fetched);
\t\tprint_current_regs(tracee, 1, "NEMESIS_PUSHED_REGS");
\t}
#else
\t(void) pushed;
#endif
}"""
assert needle in s
s=s.replace(needle,replacement,1)
open(p,'w').write(s)
PYCODE
tar -xOf "$ROOT/third_party/sources/talloc-2.5.0.tar.gz" talloc-2.5.0/talloc.h > "$WORK/inc/talloc.h"
tar -xOf "$ROOT/third_party/sources/termux-libandroid-shmem-v0.7.tar.gz" libandroid-shmem-0.7/shm.h > "$WORK/inc/sys/shm.h"
cp "$ROOT/third_party/native_headers/linux/ashmem.h" "$WORK/inc/linux/ashmem.h"
cp "$ROOT/app/src/main/jniLibs/x86/libtalloc.so" "$ROOT/app/src/main/jniLibs/x86/libandroid-shmem.so" "$WORK/lib/"
export CFLAGS="-I$WORK/inc -fPIE"
export LDFLAGS="-L$WORK/lib -pie"
make -C "$WORK/proot-5.1.107.102/src" -j2 V=1 \
  CC="$TOOL/i686-linux-android26-clang" STRIP="$TOOL/llvm-strip" \
  OBJCOPY="$TOOL/llvm-objcopy" OBJDUMP="$TOOL/llvm-objdump" \
  PROOT_WITH_LIBANDROID_SHMEM=1 PROOT_UNBUNDLE_LOADER=/nemesis-private-loader
cp "$WORK/proot-5.1.107.102/src/proot" "$OUT/libproot.so"
cp "$WORK/proot-5.1.107.102/src/loader/loader" "$OUT/libproot-loader.so"
"$TOOL/llvm-readelf" -h -d "$OUT/libproot.so"
sha256sum "$OUT"/*.so
