import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pagespeed_analyzer as psa

FIXTURE = Path(__file__).parent / 'fixtures/pagespeed_fixture.json'
WRAPPER = Path(__file__).resolve().parents[1] / 'run_pagespeed.py'
SECRET = 'test-secret-NOT-A-REAL-KEY'


def response(status, payload=None, headers=None):
    result = Mock(status_code=status, headers=headers or {})
    result.json.return_value = payload
    return result


class ClientTests(unittest.TestCase):
    @patch('pagespeed_analyzer.time.sleep')
    @patch('pagespeed_analyzer.requests.get')
    def test_retry_and_parameters(self, get, sleep):
        get.side_effect = [response(503), response(429, headers={'Retry-After': '3'}), response(200, {'ok': True})]
        self.assertEqual(psa.run_pagespeed('https://example.com', 'mobile', SECRET, psa.DEFAULT_CATEGORIES), {'ok': True})
        self.assertEqual([x.args[0] for x in sleep.call_args_list], [1, 3])
        options = get.call_args.kwargs
        self.assertEqual(options['params']['category'], psa.DEFAULT_CATEGORIES)
        self.assertFalse(options['allow_redirects'])
        self.assertEqual(options['timeout'], 120)

    @patch('pagespeed_analyzer.time.sleep')
    @patch('pagespeed_analyzer.requests.get')
    def test_permanent_error_does_not_echo_secret(self, get, sleep):
        get.return_value = response(403, {'error': {'message': SECRET}})
        get.return_value.text = SECRET
        with self.assertRaises(psa.AnalyzerError) as caught:
            psa.run_pagespeed('https://example.com', 'mobile', SECRET, ['performance'])
        self.assertNotIn(SECRET, str(caught.exception))
        self.assertIn('restrictions', str(caught.exception))
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()

    @patch('pagespeed_analyzer.time.sleep')
    @patch('pagespeed_analyzer.requests.get')
    def test_network_exception_is_never_printed(self, get, sleep):
        get.side_effect = psa.requests.RequestException('https://google.invalid/?key=' + SECRET)
        output = io.StringIO()
        with contextlib.redirect_stderr(output), self.assertRaises(psa.AnalyzerError) as caught:
            psa.run_pagespeed('https://example.com', 'mobile', SECRET, ['performance'], max_retries=2)
        self.assertEqual(get.call_count, 3)
        self.assertNotIn(SECRET, output.getvalue() + str(caught.exception))

    @patch('pagespeed_analyzer.requests.get')
    def test_long_retry_after_stops(self, get):
        get.return_value = response(429, headers={'Retry-After': '3600'})
        with self.assertRaisesRegex(psa.AnalyzerError, 'longer wait'):
            psa.run_pagespeed('https://example.com', 'mobile', SECRET, ['performance'])
        self.assertEqual(get.call_count, 1)

    @patch('pagespeed_analyzer.requests.get')
    def test_invalid_json_and_error_envelopes(self, get):
        for payload in ([], {'error': {'message': SECRET}}):
            get.return_value = response(200, payload)
            with self.assertRaises(psa.AnalyzerError):
                psa.run_pagespeed('https://example.com', 'mobile', SECRET, ['performance'])
        get.return_value.json.side_effect = ValueError(SECRET)
        with self.assertRaisesRegex(psa.AnalyzerError, 'invalid JSON'):
            psa.run_pagespeed('https://example.com', 'mobile', SECRET, ['performance'])

    def test_network_duration_is_not_start_time(self):
        raw = {'lighthouseResult': {'audits': {'network-requests': {'details': {'items': [
            {'url': 'https://example.com/late', 'networkRequestTime': 4000, 'networkEndTime': 4010},
            {'url': 'https://example.com/slow', 'networkRequestTime': 10, 'networkEndTime': 900},
            {'url': 'https://example.com/unknown', 'networkRequestTime': 9999}
        ]}}}}}
        rows = psa.extract_pinpoint_evidence(raw)['slowestRequests']
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['url'], 'https://example.com/slow')
        self.assertEqual(rows[0]['networkDurationMs'], 890)

    @patch('pagespeed_analyzer.run_pagespeed')
    def test_key_redacted_from_stdout_and_saved_raw(self, run):
        raw = json.loads(FIXTURE.read_text())
        raw['lighthouseResult']['runWarnings'] = [SECRET]
        run.return_value = raw
        with tempfile.TemporaryDirectory() as temp:
            output, errors = io.StringIO(), io.StringIO()
            argv = ['client', 'https://example.com', '--strategy', 'mobile', '--save-raw', '--output-dir', temp, '--output-format', 'json']
            with patch.dict(os.environ, {'PAGESPEED_API_KEY': SECRET}), patch.object(sys, 'argv', argv), contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                self.assertEqual(psa.main(), 0)
            saved = next(Path(temp).glob('*.json')).read_text(encoding='utf-8')
            self.assertNotIn(SECRET, saved + output.getvalue() + errors.getvalue())
            self.assertIn('[REDACTED]', saved)

    def test_redaction_nested_and_encoded(self):
        result = psa.redact({'nested': [SECRET, 'https://example.com/?key=another-secret&ok=1']}, (SECRET,))
        self.assertNotIn(SECRET, str(result))
        self.assertNotIn('another-secret', str(result))
        self.assertIn('ok=1', str(result))
        self.assertEqual(psa.redact('a%2Fb', ('a/b',)), '[REDACTED]')

    @patch('pagespeed_analyzer.run_pagespeed')
    def test_partial_strategy_failure_retains_success(self, run):
        run.side_effect = [psa.AnalyzerError('Request failed'), json.loads(FIXTURE.read_text())]
        output = io.StringIO()
        with patch.dict(os.environ, {'PAGESPEED_API_KEY': SECRET}), patch.object(sys, 'argv', ['client', 'https://example.com', '--output-format', 'json']), contextlib.redirect_stdout(output):
            code = psa.main()
        self.assertEqual(code, 1)
        results = json.loads(output.getvalue())
        self.assertEqual([r['status'] for r in results], ['error', 'ok'])
        self.assertIn('pinpoint', results[1])

    def run_cli(self, *args):
        env = {k:v for k,v in os.environ.items() if k not in ('PAGE_SPEED_INSIGHTS_API_KEY', 'PAGESPEED_API_KEY')}
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        return subprocess.run([sys.executable, '-B', str(WRAPPER), *args], text=True, capture_output=True, encoding='utf-8', env=env)

    def test_help_missing_key_and_invalid_arguments(self):
        self.assertEqual(self.run_cli('--help').returncode, 0)
        missing = self.run_cli('https://example.com')
        self.assertEqual(missing.returncode, 2)
        self.assertIn('Missing API key', missing.stderr)
        for args in [('http://localhost',), ('https://user:password@example.com',), ('http://127.0.0.1',), ('https://example.com', '--max-retries', '-1'), ('https://example.com', '--timeout', 'nan'), ('https://example.com', '--timeout', '0'), ('--input-file', str(FIXTURE)), ('--api-key', SECRET)]:
            result = self.run_cli(*args)
            self.assertEqual(result.returncode, 2, args)
            self.assertNotIn(SECRET, result.stderr)

    def test_offline_json_and_raw_output_with_spaces(self):
        with tempfile.TemporaryDirectory(prefix='psi-output-') as temp:
            output_dir = Path(temp) / 'reports with spaces'
            run = self.run_cli('--input-file', str(FIXTURE), '--strategy', 'mobile', '--save-raw', '--output-dir', str(output_dir), '--output-format', 'json')
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('pinpoint', json.loads(run.stdout)[0])
            files = list(output_dir.glob('*.json'))
            self.assertEqual(len(files), 1)
            self.assertIn('lighthouseResult', json.loads(files[0].read_text(encoding='utf-8')))
            full = self.run_cli('--input-file', str(FIXTURE), '--strategy', 'mobile', '--mode', 'full', '--output-dir', str(output_dir), '--output-format', 'json')
            self.assertEqual(full.returncode, 0, full.stderr)
            self.assertTrue(Path(json.loads(full.stdout)[0]['rawFile']).is_file())
            self.assertEqual(len(list(output_dir.glob('*.json'))), 2)

    def test_runtime_error_and_missing_data_are_not_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'input.json'
            path.write_text(json.dumps({'lighthouseResult': {'runtimeError': {'code': 'NO_FCP', 'message': 'No paint'}, 'categories': None, 'audits': None}}))
            result = self.run_cli('--input-file', str(path), '--strategy', 'mobile')
            self.assertEqual(result.returncode, 1)
            self.assertIn('NO_FCP', result.stdout)
            self.assertNotIn('all categories are healthy', result.stdout)

    def test_write_is_exclusive_and_filename_omits_query(self):
        with tempfile.TemporaryDirectory() as temp:
            path = psa.derive_output_paths('https://example.com/path?key=' + SECRET, 'mobile', Path(temp))
            self.assertNotIn(SECRET, path.name)
            psa.save_json({'first': True}, path)
            with self.assertRaises(FileExistsError):
                psa.save_json({'second': True}, path)
            self.assertEqual(json.loads(path.read_text()), {'first': True})

    def test_output_permission_path_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'file'
            path.write_text('existing')
            run = self.run_cli('--input-file', str(FIXTURE), '--strategy', 'mobile', '--save-raw', '--output-dir', str(path), '--output-format', 'json')
            self.assertEqual(run.returncode, 1)
            self.assertEqual(json.loads(run.stdout)[0]['status'], 'error')
            self.assertEqual(path.read_text(), 'existing')

    def test_legacy_render_blocking_and_field_scope(self):
        raw = {'lighthouseResult': {'audits': {'render-blocking-resources': {'details': {'items': [{'url': 'https://example.com/a.css', 'wastedMs': 500}]}}}}, 'originLoadingExperience': {'id': 'https://example.com', 'metrics': {'INP': {'percentile': 123}}}}
        self.assertEqual(psa.extract_pinpoint_evidence(raw)['renderBlocking'][0]['durationMs'], 500)
        field = psa.build_summary_payload(raw, 'mobile')['fieldData']
        self.assertIsNone(field['url'])
        self.assertEqual(field['origin']['id'], 'https://example.com')


if __name__ == '__main__':
    unittest.main()
