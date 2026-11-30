"""Verify that a failed native chat stays an error across the HTTP boundary."""
import http.client
import json
import os
from pathlib import Path
import py_compile
import tempfile
import threading
import unittest
from unittest.mock import patch

_home = tempfile.TemporaryDirectory(prefix='bmo-no-fallback-')
os.environ['BMO_HOME'] = _home.name
import bmo_backend as b


class NoFallback(unittest.TestCase):
    def setUp(self):
        self.chat = self.enterContext(patch.object(b.nanobot_integration, 'chat',
                                                   side_effect=RuntimeError('fixture unavailable')))
        for name in ('ask_provider_direct', 'direct_provider_chat', 'request_json', 'execute_llm_tool'):
            guard = self.enterContext(patch.object(b, name, side_effect=AssertionError(name)))
            self.addCleanup(guard.assert_not_called)

    def test_failure_is_reported_once(self):
        with patch.object(b, 'log_event') as log:
            with self.assertRaises(b.NanobotUnavailable):
                b.ask_nanobot('Pergunta neutra', 'pt-BR', 'fixture')
        self.chat.assert_called_once_with('Pergunta neutra', 'fixture', 'pt-BR')
        self.assertEqual([call.args[0] for call in log.call_args_list],
                         ['nanobot_runtime_failed', 'fallback_blocked'])

    def test_success_uses_native_reply(self):
        self.chat.side_effect = None
        self.chat.return_value = 'Resposta do motor'
        with patch.object(b, 'log_event') as log:
            self.assertEqual(b.ask_nanobot('Oi', 'pt-BR', 'fixture'), 'Resposta do motor')
        self.chat.assert_called_once_with('Oi', 'fixture', 'pt-BR')
        self.assertEqual([call.args[0] for call in log.call_args_list], ['nanobot_runtime_used'])

    def test_http_unavailable_has_no_assistant_reply(self):
        server = b.ThreadingHTTPServer(('127.0.0.1', 0), b.BmoHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        connection = http.client.HTTPConnection(*server.server_address, timeout=5)
        self.addCleanup(connection.close)
        provider = b.active_provider()
        with patch.object(b, 'save_chat_turn', wraps=b.save_chat_turn) as save:
            connection.request('POST', '/api/chat',
                               json.dumps({'message': 'Uma pergunta de astronomia.', 'sessionId': 'fixture'}),
                               {'Content-Type': 'application/json', 'X-BMO-Token': b._BMO_API_TOKEN})
            response = connection.getresponse()
            self.assertEqual(response.status, 503)
            body = json.loads(response.read())
            self.assertEqual(set(body), {'error'})
            self.assertIn('tente novamente', body['error'])
            save.assert_not_called()
        self.chat.assert_called_once_with('Uma pergunta de astronomia.', 'fixture', 'pt-BR')
        self.assertEqual(b.active_provider(), provider)

    def test_backend_compiles(self):
        py_compile.compile(b.__file__, cfile=str(Path(_home.name) / 'backend.pyc'), doraise=True)


if __name__ == '__main__':
    unittest.main()
