"""Offline container boundary checks; real database permissions have their own suite."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock, Mock

import pytest

from jobcompass import container_health, database, environment
from jobcompass.runtime import writer_lock, worker_heartbeat, WriterBusy
from scripts.container_setup import prepare


def test_writer_lock_is_reentrant_but_excludes_other_processes(tmp_path):
    code = ('import sys; from jobcompass.runtime import writer_lock, WriterBusy\n'
            'try:\n with writer_lock(sys.argv[1]): print("acquired")\n'
            'except WriterBusy: print("busy")\n')
    with writer_lock(tmp_path), writer_lock(tmp_path):
        result = subprocess.run([sys.executable, '-c', code, str(tmp_path)], capture_output=True, text=True, check=True)
        assert result.stdout.strip() == 'busy'
    result = subprocess.run([sys.executable, '-c', code, str(tmp_path)], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == 'acquired'


def test_crashed_writer_releases_lock(tmp_path):
    code = ('import sys; from jobcompass.runtime import writer_lock\n'
            'with writer_lock(sys.argv[1]):\n print("locked", flush=True)\n sys.stdin.read()\n')
    child = subprocess.Popen([sys.executable, '-c', code, str(tmp_path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == 'locked'
        with pytest.raises(WriterBusy):
            with writer_lock(tmp_path):
                pass
    finally:
        child.kill()
        child.communicate(timeout=5)
    with writer_lock(tmp_path):
        pass


def test_heartbeat_lifecycle_and_health(tmp_path, monkeypatch):
    monkeypatch.setenv('JOBCOMPASS_DATA_DIR', str(tmp_path))
    with worker_heartbeat(tmp_path):
        assert container_health.check('worker')
    assert not container_health.check('worker')
    assert json.loads((tmp_path / 'worker-heartbeat.json').read_text())['status'] == 'stopped'


@pytest.mark.parametrize('age,status,expected', [(0,'running',True),(89,'running',True),(91,'running',False),(-5,'running',False),(0,'stopped',False)])
def test_heartbeat_freshness(tmp_path, monkeypatch, age, status, expected):
    monkeypatch.setenv('JOBCOMPASS_DATA_DIR', str(tmp_path))
    (tmp_path / 'worker-heartbeat.json').write_text(json.dumps({'pid': os.getpid(), 'status': status,
        'heartbeat_at': (datetime.now(timezone.utc)-timedelta(seconds=age)).isoformat()}))
    assert container_health.check('worker') is expected


def test_unreadable_heartbeat_health_fails_without_details(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('JOBCOMPASS_DATA_DIR', str(tmp_path))
    monkeypatch.setattr(sys, 'argv', ['health', 'worker'])
    assert container_health.main() == 1
    assert capsys.readouterr().out == ''


def test_file_secret_is_not_exported_and_missing_file_fails_closed(tmp_path, monkeypatch, capsys):
    secret = tmp_path / 'secret'
    secret.write_text('test-only-file-value\n')
    monkeypatch.setenv('JC_TEST_SECRET', 'test-only-environment-value')
    monkeypatch.setenv('JC_TEST_SECRET_FILE', str(secret))
    assert environment.secret_value('JC_TEST_SECRET') == 'test-only-file-value'
    assert os.environ['JC_TEST_SECRET'] == 'test-only-environment-value'
    secret.unlink()
    with pytest.raises(FileNotFoundError):
        environment.secret_value('JC_TEST_SECRET')
    assert capsys.readouterr().out == ''


def test_database_explicit_password_overrides_mounted_secret(tmp_path, monkeypatch):
    import psycopg
    path = tmp_path / 'password'
    path.write_text('unit-test-only')
    monkeypatch.setenv('PGPASSWORD_FILE', str(path))
    connect = Mock()
    monkeypatch.setattr(psycopg, 'connect', connect)
    database.connect('postgresql://unit-test/db')
    assert connect.call_args.kwargs['password'] == 'unit-test-only'
    database.connect('postgresql://unit-test/db', password='explicit-test-only')
    assert connect.call_args.kwargs['password'] == 'explicit-test-only'


def test_setup_preserves_credentials_and_existing_seed(tmp_path, capsys):
    private, seed, source = (tmp_path / name for name in ('private','seed','source'))
    source.mkdir()
    (source / 'jobs.json').write_text('{"test_only":true}')
    prepare(private, seed, source)
    originals = {p.name: p.read_bytes() for p in private.iterdir()}
    (source / 'jobs.json').write_text('{}')
    prepare(private, seed, source)
    assert {p.name: p.read_bytes() for p in private.iterdir()} == originals
    assert len(set(originals.values())) == 4
    assert private.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o444 for p in private.iterdir())
    assert json.loads((seed / 'jobs.json').read_text()) == {'test_only': True}
    assert capsys.readouterr().out == ''


def test_repeated_bootstrap_leaves_persistence_with_active_writer(monkeypatch):
    from jobcompass import container_bootstrap
    from contextlib import contextmanager
    monkeypatch.setenv('DATABASE_URL', 'postgresql://test-only@db/jobcompass_test')
    monkeypatch.setattr(Path, 'read_text', lambda path: 'unit-test-only')
    monkeypatch.setattr(database, 'connect', MagicMock())
    monkeypatch.setattr(database, 'migrate', Mock(return_value=[]))
    persist = Mock()
    monkeypatch.setattr(database, 'upsert_snapshot', persist)
    monkeypatch.setattr(container_bootstrap, 'configure_database', Mock(return_value={'database':'jobcompass_test'}))
    monkeypatch.setattr(container_bootstrap, 'grant_runtime_access', Mock())
    @contextmanager
    def busy(path):
        raise WriterBusy('test-only active writer')
        yield
    monkeypatch.setattr(container_bootstrap, 'writer_lock', busy)
    result = container_bootstrap.bootstrap()
    assert result['seed_import'] == 'skipped_active_writer'
    assert result['migrations_applied'] == []
    persist.assert_not_called()
