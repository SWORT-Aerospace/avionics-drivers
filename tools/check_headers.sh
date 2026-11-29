#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 SWORT LLC
# Every tracked source file carries an SPDX header in its first three lines,
# and the harness package ships the same LICENSE as the repository.
set -euo pipefail
missing=0
while IFS= read -r f; do
  if ! head -n 3 "$f" | grep -q 'SPDX-License-Identifier: Apache-2.0'; then
    echo "::error file=$f::missing SPDX header"
    missing=1
  fi
done < <(git ls-files '*.c' '*.h' '*.py' '*.cmake' '*.sh' '*.toml' '*.yml' 'CMakeLists.txt')
if ! cmp -s LICENSE harness/LICENSE; then
  echo "::error::harness/LICENSE differs from LICENSE"
  missing=1
fi
[ "$missing" -eq 0 ] && echo "license headers: OK"
exit "$missing"
