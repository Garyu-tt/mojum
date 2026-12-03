"""Exercise the installed offline navigation and optional catalog consoles."""

from importlib.metadata import distribution
from importlib.resources import files
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile


# Run the installed modules in a clean interpreter with the offline contract
# enforced. Actual console executables are exercised separately, unmodified.
OFFLINE_MODULE = """
import runpy
import sys

class StdlibOnly:
    def find_spec(self, fullname, path=None, target=None):
        root = fullname.partition('.')[0]
        # CPython 3.11's copy module probes Jython's PyStringMap, expecting
        # ImportError when it is absent. Reject the import before any lookup.
        if fullname == 'org':
            raise ModuleNotFoundError("No module named 'org'", name=fullname)
        if root in {'tkinter', '_tkinter', 'turtle'} or (
            root != 'mojum_compat' and root not in sys.stdlib_module_names
        ):
            raise AssertionError(f'Unexpected integration import: {fullname}')
        return None

def offline(event, args):
    if event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn',
                         'os.posix_spawn')) or event == 'os.system':
        raise AssertionError(f'Unexpected external activity: {event}')

sys.meta_path.insert(0, StdlibOnly())
sys.addaudithook(offline)
module = sys.argv.pop(1)
runpy.run_module(module, run_name='__main__', alter_sys=True)
"""


def invoke(command, work, *args):
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {'PYTHONPATH', 'PYTHONHOME'}}
    env['PYTHONNOUSERSITE'] = '1'
    env['PYTHONUTF8'] = '1'
    return subprocess.run(
        [*map(str, command), *map(str, args)], cwd=work, env=env,
        capture_output=True, encoding='utf-8', timeout=60,
    )


def receipt(result):
    assert result.returncode == 0 and not result.stderr, result
    return json.loads(result.stdout)


def check_navigation(work, launcher):
    module = [sys.executable, '-I', '-c', OFFLINE_MODULE,
              'mojum_compat.vizdoom_offline_navigation']
    for seed, budget, policy in ((42, 32, 'frozen'), (9, 3, 'wait')):
        options = ('--seed', seed, '--max-steps', budget, '--policy', policy)
        result = invoke([launcher], work, *options)
        report = receipt(result)
        replay = invoke([launcher], work, *options)
        expected = invoke(module, work, *options)
        assert receipt(replay) == receipt(expected) == report
        assert replay.stdout == expected.stdout == result.stdout
        assert (report['schema'], report['source'], report['engine'],
                report['seed'], report['policy']) == (
                    'mojum.vizdoom-offline-navigation/1', 'PUBLIC_SYNTHETIC',
                    'stdlib-grid-fixture', seed, policy)
        observation = report['initial_observation']
        assert len(observation) == 7 and all(len(row) == 7 for row in observation)
        assert set(''.join(observation)) <= set('@G#.')
        assert observation[0][0] == '@' and observation[-1][-1] == 'G'
        trace = report['trace']
        assert len(trace) == report['steps']
        assert sum(frame['reward'] for frame in trace) == report['total_reward']
        if policy == 'frozen':
            assert report['success'] is True and report['truncated'] is False
            assert report['steps'] == 12 and trace[-1]['position'] == [6, 6]
            assert trace[-1]['terminated'] is True and trace[-1]['reward'] == 10
        else:
            assert report['success'] is False and report['truncated'] is True
            assert report['steps'] == 3 and report['total_reward'] == -3
            assert [frame['action'] for frame in trace] == ['WAIT'] * 3
            assert [frame['position'] for frame in trace] == [[0, 0]] * 3
            assert trace[-1]['truncated'] is True
        assert not list(work.iterdir())


def check_catalog(work, launcher):
    module = [sys.executable, '-I', '-c', OFFLINE_MODULE,
              'mojum_compat.optional_integrations']
    packaged = files('mojum_compat').joinpath('data', 'optional_integrations.json').read_bytes()
    expected = json.loads(packaged)
    result = invoke([launcher], work, '--json')
    report = receipt(result)
    module_result = invoke(module, work, '--json')
    assert receipt(module_result) == report == expected
    assert module_result.stdout == result.stdout
    assert (report['schema'], report['default_enabled'], report['cpu_baseline']) == (
        'mojum.optional-integrations/2', False, 'stdlib-unchanged')
    entries = report['entries']
    product_issues = {689, 690, 691, 692, 693, 694, 695, 698, 699, 700, 702}
    assert len(entries) == 11 and {entry['issue'] for entry in entries} == product_issues
    assert all(entry['optional'] is True and entry['status'] == 'planned'
               and entry['license_review'] == 'required' for entry in entries)
    assert not list(work.iterdir())

    catalog = work / 'catalog \u0436.json'
    catalog.write_bytes(packaged)
    assert receipt(invoke([launcher], work, '--catalog', catalog, '--json')) == report
    assert catalog.read_bytes() == packaged and set(work.iterdir()) == {catalog}

    invalid = work / 'invalid \u0436.json'
    invalid_bytes = json.dumps({**report, 'default_enabled': True}).encode('utf-8')
    invalid.write_bytes(invalid_bytes)
    rejected = invoke([launcher], work, '--catalog', invalid, '--json')
    assert rejected.returncode == 2 and not rejected.stdout, rejected
    assert rejected.stderr.strip() == 'integration catalog rejected: integrations must remain opt-in'
    assert catalog.read_bytes() == packaged and invalid.read_bytes() == invalid_bytes
    assert set(work.iterdir()) == {catalog, invalid}


def main():
    core = distribution('mojum-core')
    entries = {entry.name: entry.value for entry in core.entry_points
               if entry.group == 'console_scripts'}
    assert entries['mojum-vizdoom-offline'] == 'mojum_compat.vizdoom_offline_navigation:main'
    assert entries['mojum-optional-integrations'] == 'mojum_compat.optional_integrations:main'
    assert not core.requires and not core.metadata.get_all('Provides-Extra')
    scripts = Path(sysconfig.get_path('scripts'))
    suffix = '.exe' if os.name == 'nt' else ''
    with tempfile.TemporaryDirectory(prefix='offline fixtures ') as folder:
        work = Path(folder) / 'outside checkout \u0436'
        work.mkdir()
        check_navigation(work, scripts / ('mojum-vizdoom-offline' + suffix))
        check_catalog(work, scripts / ('mojum-optional-integrations' + suffix))
    print(f'INSTALLED_CORE_OPTIONAL_FIXTURES_OK os={os.name} episodes=2 entries=11')


if __name__ == '__main__':
    main()
