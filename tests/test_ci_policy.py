"""Reject realistic container-policy regressions using test-only Compose objects."""
from copy import deepcopy
import pytest
from ci.check_compose import violations


def safe_config():
    roles = {'db': ['db_admin'], 'bootstrap': ['db_admin','db_migrate','db_writer','db_reader'],
             'api': ['db_reader'], 'refresh': ['db_writer'], 'frontend': []}
    networks = {'db': ['database'], 'bootstrap': ['database'], 'api': ['web','database'],
                'refresh': ['database','source'], 'frontend': ['web','edge']}
    services = {name: {'user': '999:999' if name == 'db' else '10001:10001',
                      'read_only': True, 'cap_drop': ['ALL'], 'security_opt': ['no-new-privileges:true'],
                      'secrets': [{'source': role} for role in secrets], 'networks': networks[name],
                      'environment': {}} for name, secrets in roles.items()}
    services['api']['environment']['DATABASE_URL'] = 'postgresql://jobcompass_reader@db/jobcompass'
    services['refresh']['environment']['DATABASE_URL'] = 'postgresql://jobcompass_writer@db/jobcompass'
    services['frontend']['environment'] = {'JOBCOMPASS_API_URL': 'http://api:8000'}
    services['frontend']['ports'] = [{'host_ip': '127.0.0.1', 'target': 8501}]
    return {'services': services, 'networks': {'web': {'internal': True}, 'database': {'internal': True}}}


def test_scoped_private_nonroot_compose_is_accepted():
    assert violations(safe_config()) == []


@pytest.mark.parametrize('service,key,value', [
    ('db','ports',[{'host_ip':'0.0.0.0','target':5432}]),
    ('api','ports',[{'host_ip':'127.0.0.1','target':8000}]),
    ('frontend','ports',[{'host_ip':'0.0.0.0','target':8501}]),
    ('api','user','0:0'),
    ('db','privileged',True),
    ('refresh','cap_add',['SYS_ADMIN']),
    ('api','read_only',False),
    ('frontend','security_opt',[]),
    ('api','network_mode','host'),
    ('api','networks',['database','web','source']),
    ('frontend','secrets',[{'source':'db_admin'}]),
    ('api','environment',{'DATABASE_URL':'postgresql://jobcompass@db/jobcompass'}),
    ('refresh','environment',{'PGPASSWORD':'unit-test-only'}),
    ('api','volumes',[{'source':'/var/run/docker.sock','target':'/var/run/docker.sock'}]),
    ('api','env_file',[{'path':'.env.admin'}]),
])
def test_security_regressions_are_rejected(service, key, value):
    config = deepcopy(safe_config())
    config['services'][service][key] = value
    assert violations(config)


def test_private_network_cannot_gain_external_routing():
    config = safe_config()
    config['networks']['database']['internal'] = False
    assert violations(config)
