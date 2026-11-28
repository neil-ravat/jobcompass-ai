"""Print redacted, read-only evidence from a named Compose project's containers."""
import argparse
import json
import subprocess


def execute(project, service, code):
    result = subprocess.run(['docker', 'exec', '-i', f'{project}-{service}-1', 'python', '-'],
                            input=code, check=True, text=True, capture_output=True, timeout=90)
    return json.loads(result.stdout)


def inspect(project):
    evidence = {'project': project, 'services': {}}
    for service in ('db', 'bootstrap', 'api', 'frontend', 'refresh'):
        value = json.loads(subprocess.check_output(['docker', 'inspect', f'{project}-{service}-1']))[0]
        evidence['services'][service] = {
            'user': value['Config']['User'], 'state': value['State']['Status'],
            'health': value['State'].get('Health', {}).get('Status'),
            'exit_code': value['State']['ExitCode'], 'restart_count': value['RestartCount'],
            'networks': sorted(value['NetworkSettings']['Networks']),
            'published_ports': value['NetworkSettings']['Ports'],
            'readonly_root': value['HostConfig']['ReadonlyRootfs'],
            'cap_drop': value['HostConfig']['CapDrop'],
            'secret_mounts': sorted(m['Destination'] for m in value['Mounts'] if m['Destination'].startswith('/run/secrets/')),
            'environment_names': sorted(v.split('=', 1)[0] for v in value['Config']['Env']),
        }
    evidence['database'] = execute(project, 'api', '''import hashlib,json
from jobcompass.database import connect
with connect() as c:
    jobs=c.execute('SELECT record FROM jobs ORDER BY source,source_id').fetchall()
    vectors=c.execute('SELECT source,source_id,model,content_hash,embedding::text FROM job_embeddings ORDER BY source,source_id,model').fetchall()
    roles=c.execute("SELECT rolname,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolinherit FROM pg_roles WHERE rolname IN ('jobcompass_reader','jobcompass_writer','jobcompass_migrate') ORDER BY rolname").fetchall()
    owners=c.execute("SELECT tablename,tableowner FROM pg_tables WHERE schemaname='public' ORDER BY tablename").fetchall()
    grants=c.execute("SELECT grantee,table_name,privilege_type FROM information_schema.role_table_grants WHERE table_schema='public' ORDER BY grantee,table_name,privilege_type").fetchall()
    fingerprint=lambda v:hashlib.sha256(json.dumps(v,sort_keys=True,default=str).encode()).hexdigest()
    print(json.dumps({'jobs':len(jobs),'vectors':len(vectors),'records_sha256':fingerprint(jobs),'vectors_sha256':fingerprint(vectors),'roles':roles,'table_owners':owners,'reader_visible_grants':grants}))
''')
    evidence['readiness'] = execute(project, 'api', '''import requests,json
result={}
for path in ('/health','/ready','/ready?capability=semantic'):
    r=requests.get('http://127.0.0.1:8000'+path,timeout=30)
    result[path]={'status':r.status_code,'body':r.json()}
print(json.dumps(result))
''')
    evidence['worker'] = execute(project, 'refresh', '''import json
from pathlib import Path
print(json.dumps({name:json.loads(Path('/data/'+name).read_text()) for name in ('worker-heartbeat.json','latest-ingestion-report.json')}))
''')
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.project), indent=2))
