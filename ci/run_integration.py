"""Build and test in a new disposable cluster, with no source/model network access."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=['linux/amd64', 'linux/arm64'], default='linux/amd64')
    args = parser.parse_args()
    arch = args.platform.split('/')[1]
    report_dir = ROOT / 'data/ci/reports'
    report_dir.mkdir(parents=True, exist_ok=True)
    project = 'jobcompass-ci-' + secrets.token_hex(6)
    app_image, test_image, db_image = f'jobcompass-ci-app:{arch}', f'jobcompass-ci-test:{arch}', f'jobcompass-ci-db:{arch}'
    identities = {}
    for target, image in [('application', app_image), ('test', test_image), ('database', db_image)]:
        print(f'Building {target} for {args.platform}', flush=True)
        with (report_dir / f'build-{target}-{arch}.txt').open('w') as log:
            selection = ['-f', 'Dockerfile.postgres'] if target == 'database' else ['--target', target]
            subprocess.run(['docker', 'build', '--platform', args.platform, *selection, '-t', image, '.'],
                           cwd=ROOT, check=True, stdout=log, stderr=subprocess.STDOUT)
        actual = json.loads(subprocess.check_output(['docker', 'image', 'inspect', image]))[0]
        expected_user = '999:999' if target == 'database' else '10001:10001'
        identities[target] = actual['Id']
        if actual['Architecture'] != arch or actual['Config']['User'] != expected_user:
            raise RuntimeError('Built image has an unexpected architecture or runtime user')
    # These credentials exist only inside this temporary directory, never in env values.
    with tempfile.TemporaryDirectory(prefix='credentials-', dir=ROOT / 'data/ci') as private:
        subprocess.run([sys.executable, 'scripts/container_setup.py', '--secrets', private + '/secrets',
                        '--seed', private + '/empty-seed'], cwd=ROOT, check=True)
        results = Path(private) / 'results'
        results.mkdir(mode=0o777)
        results.chmod(0o777)  # Non-root container writes; private parent stays 0700.
        env = {k: v for k, v in os.environ.items() if not k.startswith(('PG', 'TEST_', 'JOBCOMPASS_', 'COMPOSE_')) and k != 'DATABASE_URL'}
        env.update(CI_PLATFORM=args.platform, CI_APP_IMAGE=app_image, CI_TEST_IMAGE=test_image, CI_DB_IMAGE=db_image,
                   CI_RESULTS_DIR=str(results), JOBCOMPASS_CONTAINER_SECRETS=private + '/secrets', JOBCOMPASS_CONTAINER_SEED=private + '/empty-seed')
        compose = ['docker', 'compose', '-p', project, '--env-file', '/dev/null', '-f', 'compose.yaml', '-f', 'ci/compose.yaml']
        def run(command, **kwargs):
            return subprocess.run(compose + command, cwd=ROOT, env=env, check=True, **kwargs)
        existing = subprocess.check_output(compose + ['ps', '-aq'], cwd=ROOT, env=env, text=True).strip()
        if existing:
            raise RuntimeError('Refusing to reuse an existing CI project')
        try:
            run(['config', '--quiet'])
            run(['up', '-d', '--wait', '--wait-timeout', '120', 'db'])
            run(['run', '--rm', '--no-deps', 'bootstrap'])
            run(['run', '--rm', '--no-deps', 'tests', 'python', '-c',
                 'import fastembed,onnxruntime,psycopg; assert "CPUExecutionProvider" in onnxruntime.get_available_providers(); print("Native SQL and embedding imports passed; no model downloaded")'])
            name = project + '-tests'
            print('Running full suite on the internal test-only network', flush=True)
            result = subprocess.run(compose + ['run', '--rm', '--no-deps', '--name', name, 'tests'], cwd=ROOT, env=env)
            output = report_dir / f'pytest-{arch}.xml'
            shutil.copyfile(results / 'results.xml', output)
            suites = list(ET.parse(output).getroot().iter('testsuite'))
            counts = {k: sum(int(s.get(k, 0)) for s in suites) for k in ('tests', 'failures', 'errors', 'skipped')}
            permissions = sum('test_database_permissions' in case.get('classname', '') for s in suites for case in s.findall('testcase'))
            database_tests = sum(case.get('classname', '') in ('tests.test_database', 'tests.test_database_permissions')
                                 for s in suites for case in s.findall('testcase'))
            network = json.loads(subprocess.check_output(['docker', 'network', 'inspect', project + '_database']))[0]
            report = {'platform': args.platform, 'counts': counts, 'permission_tests': permissions, 'database_tests': database_tests,
                      'network_internal': network['Internal'], 'native_dependency_imports': True, 'provider_calls': 'blocked by internal network and offline fixtures',
                      'application_image': app_image, 'test_image': test_image, 'database_image': db_image, 'image_ids': identities}
            (report_dir / f'integration-{arch}.json').write_text(json.dumps(report, indent=2) + '\n')
            print(json.dumps(report), flush=True)
            if result.returncode or counts['tests'] < 310 or permissions < 38 or database_tests < 43 or any(counts[k] for k in ('failures', 'errors', 'skipped')) or not network['Internal']:
                raise RuntimeError('Regression/integration acceptance failed; inspect the test report')
        finally:
            # Only this randomly named, verified-new CI project is removed.
            run(['down', '--volumes', '--remove-orphans', '--timeout', '10'])


if __name__ == '__main__':
    main()
