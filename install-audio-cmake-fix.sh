#!/usr/bin/env bash
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
script="$root/tools/build-unix.sh"
[[ -f "$script" ]] || { echo "ERROR: tools/build-unix.sh is missing. Extract ZIP over repository root." >&2; exit 1; }
[[ -f "$root/tools/cmake/unix-audio-modules.cmake" ]] || { echo "ERROR: Extract full fix package first." >&2; exit 1; }
python3 - "$script" <<'PYFIX'
from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
needle='-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES="$root/tools/cmake/unix-audio-modules.cmake"'
if needle in s:
    print('Audio discovery hook already installed; leaving launcher unchanged.')
else:
    lines=s.splitlines(keepends=True)
    count=0
    for i,line in enumerate(lines):
        if line.lstrip().startswith('cmake -S '):
            lines[i]=line.replace('cmake -S ',f'cmake {needle} -S ',1)
            count+=1
    if count<1:
        raise SystemExit('ERROR: No cmake -S invocation found in tools/build-unix.sh. No changes made.')
    backup=p.with_name(p.name+'.before-audio-fix')
    backup.write_text(s)
    p.write_text(''.join(lines))
    print(f'Added audio CMake discovery hook to {count} CMake configure invocation(s).')
    print(f'Backup: {backup}')
PYFIX
bash -n "$script"
echo 'Audio CMake discovery is ready. Run: bash build-linux.sh'
