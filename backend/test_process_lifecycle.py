"""Validate the exact Python startup path used by Electron; keep tokens private."""
import http.client
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProcessRegression(unittest.TestCase):
    def test_stdout_token_and_authenticated_health(self):
        with tempfile.TemporaryDirectory(prefix='bmo-process-') as home:
            with socket.socket() as reservation:
                reservation.bind(('127.0.0.1', 0))
                port = reservation.getsockname()[1]
            env = dict(os.environ, BMO_HOME=home, BMO_BACKEND_PORT=str(port), OPENROUTER_API_KEY='bmo-test-not-a-real-key')
            env.pop('PYTHONPATH', None)
            executable = os.environ.get('BMO_TEST_BACKEND_EXECUTABLE')
            if executable:
                self.assertTrue(Path(executable).is_file(), 'Packaged backend executable is missing')
            command = [executable] if executable else [sys.executable, str(ROOT / 'backend/bmo_backend.py')]
            with tempfile.TemporaryFile(mode='w+b') as output, tempfile.TemporaryFile(mode='w+b') as errors:
                process = subprocess.Popen(command, cwd=ROOT,
                                           env=env, stdout=output, stderr=errors)
                try:
                    token = None
                    deadline = time.monotonic() + (90 if executable else 20)
                    while time.monotonic() < deadline:
                        self.assertIsNone(process.poll(), 'Backend exited before readiness')
                        output.seek(0)
                        match = re.search(rb'BMO_TOKEN=([a-f0-9]{64})', output.read())
                        if match:
                            token = match.group(1).decode()
                            try:
                                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
                                conn.request('GET', '/api/health')
                                response = conn.getresponse()
                                response.read()
                                conn.close()
                                if response.status == 200:
                                    break
                            except OSError:
                                pass
                        time.sleep(.05)
                    else:
                        self.fail('Backend did not become ready')
                    self.assertIsNotNone(token)
                    for headers, expected in [({}, 401), ({'X-BMO-Token': token}, 200)]:
                        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
                        conn.request('GET', '/api/history', headers=headers)
                        response = conn.getresponse()
                        self.assertEqual(response.status, expected)
                        response.read()
                        conn.close()
                finally:
                    if os.name == 'nt' and process.poll() is None:
                        # The venv launcher can have a child that owns the log file.
                        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                                       capture_output=True, check=True, timeout=10)
                    else:
                        process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)


if __name__ == '__main__':
    unittest.main()
