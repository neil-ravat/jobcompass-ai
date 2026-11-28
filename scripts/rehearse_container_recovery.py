"""Local, source-free recovery rehearsal using a genuine existing cache copy.

Not a CI job: requires --seed containing genuine snapshots and model weights.
Creates/removes only new random Compose projects; never attaches existing volumes.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
LEGACY = 'pgvector/pgvector@sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f'
FINGERPRINT = '''import hashlib,json
from jobcompass.database import connect
with connect() as c:
 result={}
 for name,sql in {
  'jobs':'SELECT record FROM jobs ORDER BY source,source_id',
  'vectors':'SELECT source,source_id,model,content_hash,embedding::text FROM job_embeddings ORDER BY source,source_id,model',
  'roles':"SELECT rolname,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolinherit FROM pg_roles WHERE rolname LIKE 'jobcompass_%' ORDER BY rolname",
  'owners':"SELECT tablename,tableowner FROM pg_tables WHERE schemaname='public' ORDER BY tablename",
  'acl':"SELECT relname,pg_get_userbyid(x.grantor),CASE x.grantee WHEN 0 THEN 'PUBLIC' ELSE pg_get_userbyid(x.grantee) END,x.privilege_type,x.is_grantable FROM pg_class JOIN pg_namespace n ON n.oid=relnamespace CROSS JOIN LATERAL aclexplode(COALESCE(relacl,acldefault('r',relowner))) x WHERE n.nspname='public' AND relkind='r' ORDER BY 1,2,3,4,5",
  'collation':"SELECT datcollate,datctype,datcollversion,pg_database_collation_actual_version(oid) FROM pg_database WHERE datname=current_database()"
 }.items():
  rows=c.execute(sql).fetchall()
  result[name]={'count':len(rows),'sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,default=str).encode()).hexdigest()}
 print(json.dumps(result))
'''
PROBES = '''import json,requests
paths=['/health','/ready','/ready?capability=semantic','/jobs?limit=3','/recommendations?q=python&limit=3','/search?q=python&limit=3']
result={}
for path in paths:
 r=requests.get('http://127.0.0.1:8000'+path,timeout=60)
 body=r.json()
 result[path]={'status':r.status_code,'body':body if path.startswith(('/ready','/health')) else {k:body[k] for k in ('total','count','mode') if k in body}}
print(json.dumps(result))
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=Path, required=True)
    parser.add_argument('--platform', choices=['linux/arm64', 'linux/amd64'], default='linux/arm64')
    args = parser.parse_args()
    seed = args.seed.resolve()
    for name in ('jobs.json', 'himalayas-feed.json', 'embeddings.json', 'models'):
        if not (seed / name).exists():
            raise SystemExit(f'Missing genuine seed input: {name}')
    arch = args.platform.split('/')[1]
    output = ROOT / 'data/security-jc6a'
    output.mkdir(parents=True, exist_ok=True)
    report = {'platform': args.platform, 'provider_network': 'blocked', 'steps': {}}
    base = 'jobcompass-rehearsal-' + secrets.token_hex(6)
    projects = [base + '-legacy', base + '-patched']
    with tempfile.TemporaryDirectory(dir=output, prefix='private-') as private:
        subprocess.run(['python3', 'scripts/container_setup.py', '--secrets', private + '/secrets', '--seed', private + '/empty'], cwd=ROOT, check=True)
        overlay = Path(private) / 'compose.yaml'
        overlay.write_text('''services:
  db:
    image: ${REHEARSAL_DB_IMAGE}
    platform: ${REHEARSAL_PLATFORM}
  bootstrap:
    image: ${REHEARSAL_APP_IMAGE}
    platform: ${REHEARSAL_PLATFORM}
  api:
    image: ${REHEARSAL_APP_IMAGE}
    platform: ${REHEARSAL_PLATFORM}
  frontend:
    image: ${REHEARSAL_APP_IMAGE}
    platform: ${REHEARSAL_PLATFORM}
  refresh:
    image: ${REHEARSAL_APP_IMAGE}
    platform: ${REHEARSAL_PLATFORM}
    networks: !override [database]
    environment:
      JOBCOMPASS_REFRESH_INTERVAL: "60"
      HF_HUB_OFFLINE: "1"
''')
        env = {k: v for k, v in os.environ.items() if not k.startswith(('PG', 'TEST_', 'JOBCOMPASS_', 'COMPOSE_', 'REHEARSAL_')) and k != 'DATABASE_URL'}
        env.update(JOBCOMPASS_CONTAINER_SECRETS=private + '/secrets', JOBCOMPASS_CONTAINER_SEED=str(seed),
                   JOBCOMPASS_FRONTEND_PORT='0', REHEARSAL_APP_IMAGE=f'jobcompass-ci-app:{arch}', REHEARSAL_PLATFORM=args.platform)
        def run(project, command, **kwargs):
            current = dict(env, REHEARSAL_DB_IMAGE=LEGACY if project == projects[0] else f'jobcompass-ci-db:{arch}')
            return subprocess.run(['docker', 'compose', '-p', project, '--env-file', '/dev/null', '-f', 'compose.yaml', '-f', str(overlay), *command],
                                  cwd=ROOT, env=current, check=kwargs.pop('check', True), **kwargs)
        def code(project, service, source, oneoff=False):
            command = ['run', '--rm', '-T', '--no-deps'] if oneoff else ['exec', '-T']
            return json.loads(run(project, [*command, service, 'python', '-c', source], capture_output=True, text=True).stdout)
        def fingerprint(project):
            return code(project, 'api', FINGERPRINT, oneoff=True)
        def wait_for(check, seconds=95):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                value = check()
                if value:
                    return value
                time.sleep(3)
            raise RuntimeError('Timed out waiting for recovery evidence')
        def worker():
            return code(projects[1], 'refresh', 'import json; from pathlib import Path; print(Path("/data/latest-ingestion-report.json").read_text())')
        started = []
        try:
            for project in projects:
                if run(project, ['ps', '-aq'], capture_output=True, text=True).stdout.strip():
                    raise RuntimeError('Refusing an existing rehearsal project')
                existing_volumes = subprocess.check_output(['docker', 'volume', 'ls', '-q', '--filter', f'label=com.docker.compose.project={project}']).strip()
                if existing_volumes:
                    raise RuntimeError('Refusing existing rehearsal volumes')
                started.append(project)
                run(project, ['up', '-d', '--no-build', '--wait', 'db'])
                run(project, ['run', '--rm', '--no-deps', 'bootstrap'])
            before = fingerprint(projects[0])
            dump = output / 'disposable-legacy.dump'
            with dump.open('wb') as stream:
                dump.chmod(0o600)
                run(projects[0], ['exec', '-T', 'db', 'sh', '-c',
                    'export PGPASSWORD="$(cat /run/secrets/db_admin)"; exec pg_dump -h 127.0.0.1 -U jobcompass -d jobcompass -Fc --no-password'], stdout=stream)
            with dump.open('rb') as stream:
                run(projects[1], ['exec', '-T', 'db', 'sh', '-c',
                    'export PGPASSWORD="$(cat /run/secrets/db_admin)"; exec pg_restore -h 127.0.0.1 -U jobcompass -d jobcompass --clean --if-exists --exit-on-error --no-password'], stdin=stream)
            restored = fingerprint(projects[1])
            report['steps']['restore_comparison'] = {'before': before, 'after': restored}
            assert before == restored, 'Logical restore changed records/vectors/roles/ACLs/collation'
            report['steps']['legacy_to_patched_restore'] = {'matched': True, 'fingerprints': restored}
            run(projects[1], ['run', '--rm', '--no-deps', 'bootstrap'])
            report['steps']['bootstrap_repeat'] = True
            run(projects[1], ['up', '-d', '--no-build', '--wait', '--wait-timeout', '180'])
            report['steps']['api_initial'] = code(projects[1], 'api', PROBES)
            assert all(v['status'] == 200 for v in report['steps']['api_initial'].values()), 'Genuine seed must still be current for positive retrieval evidence'
            inspect = json.loads(subprocess.check_output(['docker', 'inspect', projects[1] + '-frontend-1']))[0]
            port = inspect['NetworkSettings']['Ports']['8501/tcp'][0]
            assert port['HostIp'] == '127.0.0.1'
            with urlopen('http://127.0.0.1:' + port['HostPort'] + '/_stcore/health', timeout=10) as response:
                report['steps']['frontend_http'] = response.status
            report['steps']['frontend_backend'] = code(projects[1], 'frontend', 'import json,os,requests; r=requests.get(os.environ["JOBCOMPASS_API_URL"]+"/health",timeout=10); print(json.dumps({"status":r.status_code}))')
            report['steps']['worker_initial'] = worker()
            busy = subprocess.run(['docker', 'exec', projects[1] + '-refresh-1', 'python', '-m', 'jobcompass.worker', '--once'], capture_output=True, text=True)
            assert busy.returncode == 1 and 'WriterBusy' in busy.stdout
            report['steps']['second_writer_denied'] = True
            run(projects[1], ['stop', 'refresh'])
            persisted = fingerprint(projects[1])
            run(projects[1], ['up', '-d', '--no-build', '--no-deps', '--force-recreate', '--wait', 'db'])
            assert persisted == fingerprint(projects[1])
            report['steps']['recreation_persistence'] = {'matched': True, 'fingerprints': persisted}
            run(projects[1], ['start', 'refresh'])
            started_at = worker()['started_at']
            run(projects[1], ['stop', 'db'])
            report['steps']['database_down'] = code(projects[1], 'api', PROBES)
            assert report['steps']['database_down']['/ready']['status'] == 503
            assert report['steps']['database_down']['/ready?capability=semantic']['status'] == 503
            report['steps']['worker_database_failure'] = wait_for(lambda: (w if w['started_at'] != started_at and w['database']['outcome'] == 'failed' else None) if (w := worker()) else None)
            run(projects[1], ['up', '-d', '--no-build', '--no-deps', '--wait', 'db'])
            report['steps']['worker_recovered'] = wait_for(lambda: (w if w['database']['outcome'] == 'updated' else None) if (w := worker()) else None)
            report['steps']['api_recovered'] = code(projects[1], 'api', PROBES)
            assert all(v['status'] == 200 for v in report['steps']['api_recovered'].values())
            old = json.loads(subprocess.check_output(['docker', 'inspect', projects[1] + '-refresh-1']))[0]['RestartCount']
            killed = run(projects[1], ['exec', '-T', 'refresh', 'python', '-c', 'import json,os,signal; from pathlib import Path; os.kill(json.loads(Path("/data/worker-heartbeat.json").read_text())["pid"],signal.SIGKILL)'], check=False)
            assert killed.returncode in (0, 137), 'Unexpected process-kill result'
            report['steps']['worker_kill_exit'] = killed.returncode
            def restarted():
                state = json.loads(subprocess.check_output(['docker', 'inspect', projects[1] + '-refresh-1']))[0]
                return state['RestartCount'] if state['RestartCount'] > old and state['State'].get('Health', {}).get('Status') == 'healthy' else None
            report['steps']['worker_restart_count'] = wait_for(restarted)
            report['steps']['final_inspection'] = json.loads(subprocess.check_output(['python3', 'scripts/container_inspect.py', '--project', projects[1]], cwd=ROOT))
            for name in ('worker_initial', 'worker_database_failure', 'worker_recovered'):
                assert report['steps'][name]['http']['requests'] == 0, 'Rehearsal must reuse a current cache without provider attempts'
            report['status'] = 'passed'
        finally:
            for project in reversed(started):
                run(project, ['down', '--volumes', '--remove-orphans', '--timeout', '10'])
            report['cleaned_projects'] = started
            (output / f'recovery-{arch}.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': report['status'], 'report': f'data/security-jc6a/recovery-{arch}.json'}))


if __name__ == '__main__':
    main()
