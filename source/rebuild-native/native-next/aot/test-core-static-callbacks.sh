#!/usr/bin/env bash
# GLFW and GL include roots should contain GLFW/glfw3.h and GL/glcorearb.h respectively.
set -eu
if [[ $# != 2 && $# != 3 ]]; then
    echo 'Usage: test-core-static-callbacks.sh GLFW_INCLUDE GL_INCLUDE [LIBFFI_USR_PREFIX]' >&2
    exit 2
fi
stage=$(cd -- "$(dirname -- "$0")" && pwd -P)
cc=${HOST_CC:-cc}
if [[ $# == 3 ]]; then
    multiarch=$("$cc" -print-multiarch)
    cflags=("-I$3/include/$multiarch")
    libs=("$3/lib/$multiarch/libffi.a")
else
    read -ra cflags <<< "$(pkg-config --cflags libffi)"
    read -ra libs <<< "$(pkg-config --libs libffi)"
fi
output=$(mktemp "${TMPDIR:-/tmp}/mineswitch-typed-callback.XXXXXXXX")
trap 'rm -f -- "$output"' EXIT
"$cc" -std=c11 -O2 -Wall -Wextra -Werror -pthread "${cflags[@]}" -I"$1" -I"$2" \
    "$stage/core-static-callbacks.c" "$stage/test-core-static-callbacks.c" "${libs[@]}" -o "$output"
"$output"
