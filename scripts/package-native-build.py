"""Snapshot the non-secret SDK tree and build output for Linux-native I/O."""
from pathlib import Path
import tarfile
import os

root = Path(__file__).resolve().parent.parent
def keep(info):
    if '.git' in Path(info.name).parts or '__pycache__' in Path(info.name).parts:
        return None
    return info
with tarfile.open(root / 'output' / 'native-build-input.tar', 'w') as archive:
    for name in ('muse-gadget-sdk', 'config'):
        for folder, dirs, files in os.walk(root / name):
            dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__')]
            for filename in files:
                path = Path(folder) / filename
                try:
                    archive.add(path, arcname=str(path.relative_to(root)), recursive=False, filter=keep)
                except OSError:
                    if 'build-muse-175c-realtime' not in path.parts:
                        raise
                    print('Skipped generated build symlink:', filename)
print('Build snapshot ready')
