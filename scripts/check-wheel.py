"""Verify import layout and exact runtime payload; this is not dependency acceptance."""
from pathlib import Path
import sys
import zipfile
root = Path(__file__).resolve().parents[1]
wheel, = Path(sys.argv[1]).glob('*.whl')
expected = {p.relative_to(root / 'src').as_posix(): p.read_bytes()
            for p in (root / 'src').rglob('*.py')}
with zipfile.ZipFile(wheel) as archive:
    names = archive.namelist()
    runtime = {name for name in names if '.dist-info/' not in name}
    if len(names) != len(set(names)) or runtime != set(expected):
        raise SystemExit(f'Unexpected wheel layout: {sorted(runtime)}')
    for filename in ('LICENSE', 'NOTICE'):
        bundled, = [name for name in names if name.endswith('.dist-info/licenses/' + filename)]
        if archive.read(bundled) != (root / filename).read_bytes():
            raise SystemExit('Owner legal text differs in wheel: ' + filename)
    for name, content in expected.items():
        if archive.read(name) != content:
            raise SystemExit(f'Runtime bytes changed in wheel: {name}')
print('Wheel import layout and runtime bytes verified')
