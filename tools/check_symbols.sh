#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
# Fail if the target library depends on anything outside an explicit allowlist.
#
#   tools/check_symbols.sh build-m7/libswort_avionics.a arm-none-eabi-nm
#
# The drivers promise no heap, no stdio and no hidden runtime. This is the
# gate that keeps the promise: every undefined symbol in the archive must be
# a mem* routine, pow() (the ISA helper), or a compiler runtime helper
# (__aeabi_*: software floating point and integer division on Cortex-M).
# A malloc, printf, assert or abort that sneaks in fails the build.
set -euo pipefail

lib="${1:?usage: check_symbols.sh <archive> [nm]}"
nm="${2:-nm}"

allowed='^(memcpy|memmove|memset|memchr|pow|__aeabi_[a-z0-9_]+)$'

undefined="$("$nm" --undefined-only "$lib" | awk 'NF==2 && $1=="U" {print $2}' | sort -u)"
bad="$(printf '%s\n' "$undefined" | grep -Ev "$allowed" | grep -v '^$' || true)"

echo "undefined symbols in $(basename "$lib"):"
printf '  %s\n' $undefined
if [[ -n "$bad" ]]; then
  echo "::error::symbols outside the allowlist:"
  printf '  %s\n' $bad
  exit 1
fi
echo "symbol gate: OK"
