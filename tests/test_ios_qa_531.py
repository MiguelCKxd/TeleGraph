"""Contract checks for the simulator-only harness. These do not launch Xcode."""
import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ios_qa_531', ROOT / 'tools' / 'ios_qa_531.py')
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


class SimulatorQA(unittest.IsolatedAsyncioTestCase):
    async def test_simulator_install_retries_only_the_transient_helper_error_once(self):
        lost = RuntimeError('domain=NSCocoaErrorDomain, code=4097')
        invalid = RuntimeError('invalid bundle')
        with patch.object(qa, 'run', side_effect=[lost, None, invalid, lost, lost]) as run, \
                patch.object(qa.asyncio, 'sleep') as sleep:
            await qa.install('device', 'bundle')
            self.assertEqual(run.await_count, 2)
            run.assert_awaited_with('xcrun', 'simctl', 'install', 'device', 'bundle')
            with self.assertRaisesRegex(RuntimeError, 'invalid bundle'):
                await qa.install('device', 'bundle')
            with self.assertRaisesRegex(RuntimeError, '4097'):
                await qa.install('device', 'bundle')
            self.assertEqual(run.await_count, 5)
            self.assertEqual(sleep.await_count, 2)

    async def test_retries_a_missing_simulator_asset_but_not_other_installation_errors(self):
        domain = '(domain=IXErrorDomain, code=3)'
        missing = RuntimeError(f'{domain}: Failed to locate app asset data promise')
        rejected = RuntimeError(f'{domain}: rejected bundle')
        with patch.object(qa, 'run', side_effect=[missing, None, rejected]) as run, patch.object(qa.asyncio, 'sleep'):
            await qa.install('device', 'bundle')
            self.assertEqual(run.await_count, 2)
            with self.assertRaisesRegex(RuntimeError, 'rejected bundle'):
                await qa.install('device', 'bundle')
            self.assertEqual(run.await_count, 3)

    async def test_process_failure_is_not_hidden_by_a_successful_last_log_line(self):
        with tempfile.TemporaryDirectory() as work:
            log = Path(work) / 'test.log'
            with self.assertRaisesRegex(RuntimeError, 'exited 65'):
                await qa.run(sys.executable, '-c', 'print("** TEST SUCCEEDED **"); raise SystemExit(65)', log=log)
            self.assertIn('TEST SUCCEEDED', log.read_text())

    async def test_hung_teardown_is_an_error_and_keeps_diagnostics(self):
        with tempfile.TemporaryDirectory() as work:
            log = Path(work) / 'test.log'
            with self.assertRaisesRegex(TimeoutError, 'exceeded'):
                await qa.run(sys.executable, '-c', 'import time; print("Tear Down", flush=True); time.sleep(120)',
                             timeout=1, log=log)
            self.assertIn('Tear Down', log.read_text())
            self.assertIn('NOT a pass', log.read_text())

    def test_require_the_named_cases_once_each_and_clean_simulator_results(self):
        summary = dict(result='Passed', totalTestCount=len(qa.EXPECTED), passedTests=len(qa.EXPECTED), failedTests=0, expectedFailures=0,
                       skippedTests=0, runtimeWarnings=[], testFailures=[])
        cases = [dict(nodeType='Test Case', nodeIdentifier=name, result='Passed') for name in qa.EXPECTED]
        report = dict(devices=[dict(platform='iOS Simulator')], testNodes=[dict(children=cases)])
        qa.verify(summary, report)
        for changes in (dict(result='Failed'), dict(totalTestCount=0), dict(failedTests=1), dict(expectedFailures=1),
                        dict(skippedTests=1), dict(runtimeWarnings=['warning']), dict(testFailures=['failure'])):
            with self.assertRaises(RuntimeError):
                qa.verify({**summary, **changes}, report)
        for key, value in (('nodeIdentifier', 'Checks/testUnexpected()'), ('nodeIdentifier', qa.EXPECTED[-1]),
                           ('result', 'Failed')):
            changed = copy.deepcopy(report)
            changed['testNodes'][0]['children'][0][key] = value
            with self.assertRaises(RuntimeError):
                qa.verify(summary, changed)
        with self.assertRaises(RuntimeError):
            qa.verify(summary, {**report, 'devices': [dict(platform='iOS')]})
