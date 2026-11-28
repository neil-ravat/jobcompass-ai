"""Install reviewed release binaries only after matching committed SHA-256 pins."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import tarfile
from urllib.request import urlopen


def install(name, destination):
    manifest = json.loads(Path(__file__).with_name('tools.json').read_text())
    machine = {'x86_64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}[platform.machine()]
    spec = manifest[name]['platforms'][f'{platform.system().lower()}-{machine}']
    with urlopen(spec['url'], timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != spec['sha256']:
        raise ValueError(f'{name} release checksum mismatch')
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive)) as package:
        member = next(item for item in package if Path(item.name).name == name and item.isfile())
        target = destination / name
        target.write_bytes(package.extractfile(member).read())
        target.chmod(0o755)
    print(f'{name} {manifest[name]["version"]}: checksum verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tools', nargs='+', choices=['actionlint', 'gitleaks', 'trivy', 'uv'])
    parser.add_argument('--destination', type=Path, default=Path('data/ci/tools'))
    args = parser.parse_args()
    for tool in args.tools:
        install(tool, args.destination)
