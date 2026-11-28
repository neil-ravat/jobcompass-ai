"""Run the real SQL suite in an isolated Compose cluster's dedicated _test DB.

Build the Dockerfile test target as jobcompass-test:jc6a first.
Never puts passwords in CLI arguments or container environment values.
"""
import argparse
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    parser.add_argument('--env-file', default='/dev/null')
    parser.add_argument('--secrets', type=Path, default=Path('data/container-secrets'))
    parser.add_argument('--full', action='store_true', help='Run the complete offline regression suite in Linux, including SQL tests')
    args = parser.parse_args()
    compose = ['docker', 'compose', '-p', args.project, '--env-file', args.env_file]
    create = '''from pathlib import Path
from jobcompass.database import connect
with connect('postgresql://jobcompass@db:5432/postgres', password=Path('/run/secrets/db_admin').read_text().strip()) as conn:
    conn.autocommit = True
    if not conn.execute("SELECT 1 FROM pg_database WHERE datname='jobcompass_test'").fetchone():
        conn.execute('CREATE DATABASE jobcompass_test')
print('Dedicated jobcompass_test database available')
'''
    subprocess.run(compose + ['run', '--rm', '--no-deps', 'bootstrap', 'python', '-c', create], check=True)
    subprocess.run(compose + ['run', '--rm', '--no-deps', '-e', 'DATABASE_URL=postgresql://jobcompass@db:5432/jobcompass_test',
        '-e', 'JOBCOMPASS_DATA_DIR=/tmp/test-data', '-e', 'JOBCOMPASS_MODEL_CACHE=/tmp/test-models',
        '-e', 'JOBCOMPASS_SEED_DIR=/empty', 'bootstrap'], check=True)
    command = ['docker', 'run', '--rm', '--read-only', '--tmpfs', '/tmp', '--cap-drop=ALL',
        '--security-opt=no-new-privileges', '--network', args.project + '_database']
    for role in ('migrate', 'writer', 'reader'):
        command += ['--mount', f'type=bind,src={(args.secrets / (role + "_password")).resolve()},dst=/run/secrets/db_{role},readonly',
                    '-e', f'TEST_{role.upper()}_URL=postgresql://jobcompass_test_{role}@db:5432/jobcompass_test',
                    '-e', f'TEST_{role.upper()}_PASSWORD_FILE=/run/secrets/db_{role}']
    command += ['-e', 'TEST_DATABASE_URL=postgresql://jobcompass_test_migrate@db:5432/jobcompass_test',
                '-e', 'PGPASSWORD_FILE=/run/secrets/db_migrate', 'jobcompass-test:jc6a']
    if args.full:
        command += ['python', '-m', 'pytest', '-q', '-ra', '-p', 'no:cacheprovider']
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()
