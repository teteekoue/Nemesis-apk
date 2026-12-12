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
