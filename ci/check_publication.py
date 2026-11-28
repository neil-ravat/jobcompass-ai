"""Audit candidate files without exposing any matched private values."""
from pathlib import Path
import re
import subprocess


def main():
    files = subprocess.check_output(['git', 'ls-files', '-co', '--exclude-standard', '-z']).decode().split('\0')
    problems = []
    count = 0
    for name in sorted(set(files) - {''}):
        path = Path(name)
        if not path.is_file():
            continue  # A reviewed deletion in the working candidate.
        count += 1
        if name != '.env.example' and (any(part.startswith('.env') for part in path.parts) or
                path.suffix in {'.pem', '.key', '.sqlite', '.db', '.dump', '.onnx', '.safetensors'} or
                path.parts[0] in {'data', 'models', 'logs', 'secrets', 'credentials'}):
            problems.append(f'{name}: private/runtime file')
        content = path.read_bytes()
        if re.search(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/', content):
            problems.append(f'{name}: workstation path')
        if path.suffix in {'.md', '.yaml', '.yml', '.toml'}:
            contacts = re.findall(rb'[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})', content)
            if any(domain not in {b'example.com', b'example.invalid', b'users.noreply.github.com'} for domain in contacts):
                problems.append(f'{name}: review contact metadata')
    if problems:
        raise SystemExit('\n'.join(problems))
    print(f'Publication tree audit passed: {count} files; no private paths, contact metadata or runtime files detected')


if __name__ == '__main__':
    main()
