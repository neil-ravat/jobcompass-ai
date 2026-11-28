"""Fail on security regressions in the resolved production Compose configuration."""
import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit


def violations(config):
    errors = []
    expected_secrets = {'db': {'db_admin'}, 'bootstrap': {'db_admin', 'db_migrate', 'db_writer', 'db_reader'},
                        'api': {'db_reader'}, 'refresh': {'db_writer'}, 'frontend': set()}
    expected_networks = {'db': {'database'}, 'bootstrap': {'database'}, 'api': {'web', 'database'},
                         'frontend': {'web', 'edge'}, 'refresh': {'database', 'source'}}
    services = config.get('services', {})
    if set(services) != set(expected_secrets):
        errors.append('Unexpected production service inventory')
    for name, service in services.items():
        if name not in expected_secrets:
            continue
        if service.get('privileged') or service.get('cap_add') or service.get('devices'):
            errors.append(f'{name}: elevated container privileges')
        if any(service.get(key) == 'host' for key in ('network_mode', 'pid', 'ipc')):
            errors.append(f'{name}: host namespace sharing')
        expected_user = '999:999' if name == 'db' else '10001:10001'
        if service.get('user') != expected_user:
            errors.append(f'{name}: unexpected OS user')
        if not service.get('read_only') or 'ALL' not in service.get('cap_drop', []):
            errors.append(f'{name}: missing filesystem/capability restriction')
        options = service.get('security_opt', [])
        if not any(value in options for value in ('no-new-privileges:true', 'no-new-privileges')):
            errors.append(f'{name}: privilege escalation allowed')
        ports = service.get('ports', [])
        if (name != 'frontend' and ports) or any(p.get('host_ip') != '127.0.0.1' or p.get('target') != 8501 for p in ports):
            errors.append(f'{name}: unsafe published port')
        if service.get('env_file'):
            errors.append(f'{name}: unscoped environment file')
        secrets = {item['source'] for item in service.get('secrets', [])}
        if secrets != expected_secrets[name]:
            errors.append(f'{name}: unexpected secret scope')
        if set(service.get('networks', {})) != expected_networks[name]:
            errors.append(f'{name}: unexpected network membership')
        env = service.get('environment', {})
        for key in env:
            if any(word in key for word in ('PASSWORD', 'API_KEY', 'TOKEN')) and not key.endswith('_FILE'):
                errors.append(f'{name}: secret value configured in environment')
        if name == 'frontend' and set(env) != {'JOBCOMPASS_API_URL'}:
            errors.append('frontend: configuration exceeds HTTP settings')
        url = urlsplit(env.get('DATABASE_URL', ''))
        if url.password:
            errors.append(f'{name}: credentials embedded in URL')
        if name in ('api', 'refresh') and url.username != {'api': 'jobcompass_reader', 'refresh': 'jobcompass_writer'}[name]:
            errors.append(f'{name}: incorrect runtime database role')
        if any('docker.sock' in str(v.get('source', '')) for v in service.get('volumes', [])):
            errors.append(f'{name}: Docker socket mount')
    for network in ('web', 'database'):
        if not config.get('networks', {}).get(network, {}).get('internal'):
            errors.append(f'{network}: private network is not internal')
    return errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, help='Previously resolved Compose JSON; default resolves without reading .env')
    args = parser.parse_args()
    data = args.config.read_text() if args.config else subprocess.check_output(
        ['docker', 'compose', '--env-file', '/dev/null', 'config', '--format', 'json'], text=True)
    problems = violations(json.loads(data))
    if problems:
        raise SystemExit('\n'.join(problems))
    print('Compose policy passed: non-root, private DB/API, scoped secrets and restricted containers')
