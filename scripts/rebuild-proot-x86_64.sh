#!/usr/bin/env bash
# Experimental PRoot build for Android x86_64. Writes only to the supplied directory.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:?Supply an output directory}
NDK=${ANDROID_NDK_HOME:-${ANDROID_NDK_LATEST_HOME:-}}
if [[ -z "$NDK" ]]; then
  NDK=$(find "$ANDROID_HOME/ndk" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)
fi
TOOL="$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
test -x "$TOOL/x86_64-linux-android26-clang"
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/inc/linux" "$WORK/inc/sys" "$WORK/lib"
tar -xzf "$ROOT/third_party/sources/termux-proot-v5.1.107.102.tar.gz" -C "$WORK"
# This upstream source uses strcmp/memset without the required header; Clang 17 rejects it.
sed -i '/#include <stdlib.h>/a #include <string.h>' "$WORK/proot-5.1.107.102/src/extension/ashmem_memfd/ashmem_memfd.c"
# Experimental fix: replaying the i386 AMD compat SYSCALL instruction uses
# EBP (not ECX) for argument two. Restore arg six at the following ptrace stop.
python3 - "$WORK/proot-5.1.107.102/src/tracee/seccomp.c" <<'PYCODE'
import sys
p=sys.argv[1]
s=open(p).read()
# The kernel's SIGSYS siginfo is authoritative: a synthesized sysexit
# can overwrite RAX with a fake result before PRoot handles the signal.
s=s.replace('int handle_seccomp_event(Tracee* tracee)','int handle_seccomp_event(Tracee* tracee, int blocked_syscall)',1)
needle_sig='tracee->_regs[CURRENT].orig_rax = tracee->_regs[CURRENT].rax;'
assert needle_sig in s
s=s.replace(needle_sig, 'tracee->_regs[CURRENT].orig_rax = (word_t) blocked_syscall;',1)
needle="\tinstr_pointer = peek_reg(tracee, CURRENT, INSTR_POINTER);\n\tpoke_reg(tracee, INSTR_POINTER, instr_pointer - get_systrap_size(tracee));"
replacement="""\tinstr_pointer = peek_reg(tracee, CURRENT, INSTR_POINTER);
#if defined(ARCH_X86)
\tunsigned char opcode[2] = {0};
\tif (read_data(tracee, opcode, instr_pointer - 2, 2) == 0
\t    && opcode[0] == 0x0f && opcode[1] == 0x05) {
\t\ttracee->nemesis_restart_arg6 = peek_reg(tracee, CURRENT, SYSARG_6);
\t\ttracee->nemesis_restart_arg6_pending = true;
\t\ttracee->_regs[CURRENT].ebp = peek_reg(tracee, CURRENT, SYSARG_2);
\t}
#endif
\tpoke_reg(tracee, INSTR_POINTER, instr_pointer - get_systrap_size(tracee));"""
assert needle in s
s=s.replace(needle,replacement,1)
open(p,'w').write(s)
base=p.rsplit('/',1)[0]
hdr=base+'/seccomp.h'
s=open(hdr).read(); old='int handle_seccomp_event(Tracee* tracee);'
assert old in s
open(hdr,'w').write(s.replace(old,'int handle_seccomp_event(Tracee* tracee, int blocked_syscall);',1))
ev=base+'/event.c'
s=open(ev).read();old='signal = handle_seccomp_event(tracee);'
assert old in s
open(ev,'w').write(s.replace(old,'signal = handle_seccomp_event(tracee, siginfo.si_syscall);',1))
h=base+'/tracee.h'
s=open(h).read()
needle='\tbool restore_original_regs_after_seccomp_event;'
assert needle in s
s=s.replace(needle,needle+'\n\tbool nemesis_restart_arg6_pending;\n\tword_t nemesis_restart_arg6;',1)
open(h,'w').write(s)
c=base.rsplit('/',1)[0]+'/syscall/syscall.c'
s=open(c).read()
needle='\tif (is_enter_stage) {\n\t\t/* Never restore original register values'
replacement="""\tif (is_enter_stage) {
#if defined(ARCH_X86)
\t\tif (tracee->nemesis_restart_arg6_pending) {
\t\t\ttracee->nemesis_restart_arg6_pending = false;
\t\t\tpoke_reg(tracee, SYSARG_6, tracee->nemesis_restart_arg6);
\t\t}
#endif
\t\t/* Never restore original register values"""
assert needle in s
s=s.replace(needle,replacement,1)
open(c,'w').write(s)
PYCODE
tar -xOf "$ROOT/third_party/sources/talloc-2.5.0.tar.gz" talloc-2.5.0/talloc.h > "$WORK/inc/talloc.h"
tar -xOf "$ROOT/third_party/sources/termux-libandroid-shmem-v0.7.tar.gz" libandroid-shmem-0.7/shm.h > "$WORK/inc/sys/shm.h"
cp "$ROOT/third_party/native_headers/linux/ashmem.h" "$WORK/inc/linux/ashmem.h"
cp "$ROOT/app/src/main/jniLibs/x86_64/libtalloc.so" "$ROOT/app/src/main/jniLibs/x86_64/libandroid-shmem.so" "$WORK/lib/"
export CFLAGS="-I$WORK/inc -fPIE"
export LDFLAGS="-L$WORK/lib -pie"
make -C "$WORK/proot-5.1.107.102/src" -j2 V=1 \
  CC="$TOOL/x86_64-linux-android26-clang" STRIP="$TOOL/llvm-strip" \
  OBJCOPY="$TOOL/llvm-objcopy" OBJDUMP="$TOOL/llvm-objdump" \
  PROOT_WITH_LIBANDROID_SHMEM=1 PROOT_UNBUNDLE_LOADER=/nemesis-private-loader
cp "$WORK/proot-5.1.107.102/src/proot" "$OUT/libproot.so"
cp "$WORK/proot-5.1.107.102/src/loader/loader" "$OUT/libproot-loader.so"
"$TOOL/llvm-readelf" -h -d "$OUT/libproot.so"
sha256sum "$OUT"/*.so
