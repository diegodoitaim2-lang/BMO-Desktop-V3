"""Real local HTTP regression checks; never touch the user's BMO home."""
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

_home = tempfile.TemporaryDirectory(prefix="bmo-http-test-")
os.environ['BMO_HOME'] = _home.name
import bmo_backend as b


class HttpRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b.ensure_runtime_config()
        cls.server = b.ThreadingHTTPServer(('127.0.0.1', 0), b.BmoHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        for handler in b.logger.handlers[:]:
            if getattr(handler, "baseFilename", None) == str(Path(_home.name) / "logs" / "bmo.log"):
                b.logger.removeHandler(handler)
                handler.close()
        _home.cleanup()

    def request(self, method, path, payload=None, token=True, origin=None, raw=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['X-BMO-Token'] = b._BMO_API_TOKEN
        if origin is not None:
            headers['Origin'] = origin
        body = raw if raw is not None else (json.dumps(payload) if payload is not None else None)
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def test_authentication(self):
        self.assertEqual(self.request('GET', '/api/health', token=False)[0], 200)
        self.assertEqual(self.request('GET', '/api/history', token=False)[0], 401)
        self.assertEqual(self.request('POST', '/api/reminders', {}, token=False)[0], 401)
        self.assertEqual(self.request('GET', '/api/history')[0], 200)

    def test_cors(self):
        for origin in ['http://localhost.evil.test', 'http://[', 'http://localhost@evil.test']:
            status, headers, _ = self.request('GET', '/api/health', origin=origin)
            self.assertEqual(status, 200)
            self.assertNotIn('Access-Control-Allow-Origin', headers)
        for origin in ['http://localhost:5173', 'http://127.0.0.1:5173', 'null']:
            self.assertEqual(self.request('GET', '/api/health', origin=origin)[1].get('Access-Control-Allow-Origin'), origin)

    def test_malformed_json(self):
        for body in ['{', '[]', 'null', '42']:
            self.assertEqual(self.request('POST', '/api/reminders', raw=body)[0], 400)

    def test_first_chat_keeps_same_session_in_engine_and_ui(self):
        used = []
        def answer(message, language, session_id):
            used.append(session_id)
            return 'Resposta isolada do teste'
        with patch.object(b, 'ask_nanobot', side_effect=answer):
            status, _, body = self.request('POST', '/api/chat', {'message': 'Uma pergunta neutra de astronomia.'})
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual(used, [result['sessionId']])
        self.assertTrue(result['sessionId'])

    def test_empty_runtime_response_does_not_crash_saving_history(self):
        with patch.object(b.nanobot_integration, 'chat', return_value=None):
            status, _, body = self.request('POST', '/api/chat', {'message': 'Outra pergunta neutra de astronomia.'})
        self.assertEqual(status, 200)
        self.assertIn('circuitos', json.loads(body)['reply'])

    def test_reminder_lifecycle_persists(self):
        def post(payload):
            status, _, body = self.request('POST', '/api/reminders', payload)
            self.assertEqual(status, 200)
            return json.loads(body)['items']
        items = post({'action': 'create', 'text': 'regression', 'dueAt': 1})
        item_id = items[-1]['id']
        self.assertTrue(post({'action': 'notify', 'id': item_id})[-1]['notified'])
        snoozed = post({'action': 'snooze', 'id': item_id, 'minutes': 2})[-1]
        self.assertFalse(snoozed['notified'])
        self.assertGreater(snoozed['dueAt'], 1)
        self.assertTrue(post({'action': 'complete', 'id': item_id})[-1]['completed'])
        self.assertTrue(json.loads(b.REMINDERS_FILE.read_text())['items'][-1]['completed'])
        self.assertFalse(any(x['id'] == item_id for x in post({'action': 'delete', 'id': item_id})))

    def test_reminder_notification_is_claimed_once(self):
        status, _, body = self.request('POST', '/api/reminders', {'action': 'create', 'text': 'claim', 'dueAt': 1})
        self.assertEqual(status, 200)
        item_id = json.loads(body)['items'][-1]['id']

        status, _, first_body = self.request('POST', '/api/reminders', {'action': 'notify', 'id': item_id})
        status_again, _, second_body = self.request('POST', '/api/reminders', {'action': 'notify', 'id': item_id})

        self.assertEqual(status, 200)
        self.assertEqual(status_again, 200)
        self.assertTrue(json.loads(first_body)['notifiedNow'])
        self.assertFalse(json.loads(second_body)['notifiedNow'])

    def test_microphone_level_endpoint_reports_live_capture_level(self):
        b._set_microphone_level(0.42)
        try:
            status, _, body = self.request('GET', '/api/microphone/level')
        finally:
            b._set_microphone_level(0)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['level'], 0.42)

    def test_oauth_login_prompt_is_answered_in_app(self):
        received_answers = []

        def fake_login(_provider, *, print_fn, prompt_fn):
            print_fn('Use this code to continue.')
            received_answers.append(prompt_fn('Device code'))
            print_fn('Authentication complete.')

        with patch('nanobot.cli.provider.login_provider_interactive', side_effect=fake_login):
            status, _, body = self.request('POST', '/api/provider/login', {'provider': 'github_copilot'})
            self.assertEqual(status, 200)
            session_id = json.loads(body)['sessionId']

            deadline = time.monotonic() + 3
            state = {}
            while time.monotonic() < deadline:
                status, _, body = self.request(
                    'GET',
                    f'/api/provider/login/status?sessionId={session_id}',
                )
                self.assertEqual(status, 200)
                state = json.loads(body)
                if state['status'] == 'awaiting_input':
                    break
                time.sleep(0.02)
            self.assertEqual(state['status'], 'awaiting_input')
            self.assertEqual(state['prompt'], 'Device code')

            status, _, answer_body = self.request(
                'POST',
                '/api/provider/login/answer',
                {
                    'sessionId': session_id,
                    'promptId': state['promptId'],
                    'answer': 'ABCD-EFGH',
                },
            )
            self.assertEqual(status, 200)
            self.assertTrue(json.loads(answer_body)['ok'])
            stale_status, _, _ = self.request(
                'POST',
                '/api/provider/login/answer',
                {
                    'sessionId': session_id,
                    'promptId': state['promptId'],
                    'answer': 'LATE-CODE',
                },
            )
            self.assertEqual(stale_status, 409)

            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                status, _, body = self.request(
                    'GET',
                    f'/api/provider/login/status?sessionId={session_id}',
                )
                self.assertEqual(status, 200)
                state = json.loads(body)
                if state['status'] in {'succeeded', 'failed'}:
                    break
                time.sleep(0.02)

        self.assertEqual(state['status'], 'succeeded')
        self.assertEqual(received_answers, ['ABCD-EFGH'])
        self.assertNotIn('answer', state)

    def test_codex_login_is_browser_enabled_and_validated_before_activation(self):
        calls = []

        def fake_login(provider, *, print_fn, prompt_fn, open_browser=None):
            calls.append((provider, open_browser))
            print_fn('OAuth token obtained.')

        with (
            patch('nanobot.cli.provider.login_provider_interactive', side_effect=fake_login),
            patch.object(b, 'provider_test_result', return_value={'ok': True, 'message': 'Conexao confirmada.'}) as test_provider,
            patch.object(b, 'update_settings', return_value={}) as save_settings,
        ):
            status, _, body = self.request(
                'POST',
                '/api/provider/login',
                {'provider': 'openai-codex', 'model': 'openai_codex/gpt-5.6-sol'},
            )
            self.assertEqual(status, 200)
            session_id = json.loads(body)['sessionId']

            deadline = time.monotonic() + 3
            state = {}
            while time.monotonic() < deadline:
                status, _, body = self.request('GET', f'/api/provider/login/status?sessionId={session_id}')
                self.assertEqual(status, 200)
                state = json.loads(body)
                if state['status'] in {'succeeded', 'failed'}:
                    break
                time.sleep(0.02)

        self.assertEqual(state['status'], 'succeeded')
        self.assertEqual(calls, [('openai_codex', True)])
        test_provider.assert_called_once_with({
            'provider': 'openai_codex',
            'model': 'openai-codex/gpt-5.6-sol',
        })
        save_settings.assert_called_once_with({
            'nanobot': {
                'provider': 'openai_codex',
                'model': 'openai-codex/gpt-5.6-sol',
            },
        })

    def test_codex_login_does_not_activate_when_live_test_fails(self):
        def fake_login(_provider, *, print_fn, prompt_fn, open_browser=None):
            print_fn('OAuth token obtained.')

        with (
            patch('nanobot.cli.provider.login_provider_interactive', side_effect=fake_login),
            patch.object(b, 'provider_test_result', return_value={'ok': False, 'message': 'Modelo recusado.'}),
            patch.object(b, 'update_settings') as save_settings,
        ):
            status, _, body = self.request(
                'POST',
                '/api/provider/login',
                {'provider': 'openai_codex'},
            )
            self.assertEqual(status, 200)
            session_id = json.loads(body)['sessionId']

            deadline = time.monotonic() + 3
            state = {}
            while time.monotonic() < deadline:
                status, _, body = self.request('GET', f'/api/provider/login/status?sessionId={session_id}')
                self.assertEqual(status, 200)
                state = json.loads(body)
                if state['status'] in {'succeeded', 'failed'}:
                    break
                time.sleep(0.02)

        self.assertEqual(state['status'], 'failed')
        self.assertIn('não foi validada', state['logs'][-1])
        save_settings.assert_not_called()

    def test_codex_disconnect_uses_nanobot_storage_and_preserves_selection(self):
        with (
            patch('nanobot.cli.provider.disconnect_openai_codex', return_value=True) as disconnect,
            patch.object(b.nanobot_integration, 'invalidate_runtime') as invalidate,
        ):
            status, _, body = self.request(
                'POST',
                '/api/provider/logout',
                {'provider': 'openai-codex'},
            )

        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)['ok'])
        disconnect.assert_called_once_with()
        invalidate.assert_called_once_with()

    def test_provider_login_adapter_uses_supplied_prompt_callbacks(self):
        from nanobot.cli import provider as provider_cli

        calls = []
        output = []

        def fake_handler(*, print_fn, prompt_fn):
            calls.append((print_fn, prompt_fn))

        print_fn = output.append
        prompt_fn = lambda prompt: prompt
        with patch.dict(provider_cli._LOGIN_HANDLERS, {'github_copilot': fake_handler}):
            provider_cli.login_provider_interactive(
                'github-copilot',
                print_fn=print_fn,
                prompt_fn=prompt_fn,
            )

        self.assertEqual(calls, [(print_fn, prompt_fn)])
        self.assertIn('Copilot', output[0])

    def test_codex_login_adapter_forces_browser_open(self):
        from nanobot.cli import provider as provider_cli

        print_fn = lambda _message: None
        prompt_fn = lambda _prompt: ''
        with patch.object(provider_cli, '_login_openai_codex') as login:
            provider_cli.login_provider_interactive(
                'openai-codex',
                print_fn=print_fn,
                prompt_fn=prompt_fn,
                open_browser=True,
            )

        login.assert_called_once_with(
            print_fn=print_fn,
            prompt_fn=prompt_fn,
            open_browser=True,
        )

    def test_codex_provider_test_rejects_mismatched_model_without_fallback(self):
        result = b.provider_test_result({
            'provider': 'openai-codex',
            'model': 'nvidia/nemotron-3-ultra-550b-a55b:free',
        })

        self.assertFalse(result['ok'])
        self.assertIn('não pertence', result['message'])

    def test_saving_codex_persists_matching_provider_and_model(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'root'
            home = Path(folder) / 'home'
            root_config_dir = root / 'config'
            runtime_config_dir = home / 'config'
            root_config_dir.mkdir(parents=True)
            runtime_config_dir.mkdir(parents=True)
            root_config_path = root_config_dir / 'nanobot_config.json'
            runtime_config_path = runtime_config_dir / 'nanobot_config.json'
            nanobot_runtime_path = runtime_config_dir / 'nanobot_runtime_config.json'
            initial = {
                'agents': {
                    'defaults': {
                        'provider': 'openrouter',
                        'model': 'nvidia/nemotron-3-ultra-550b-a55b:free',
                        'fallback_models': ['openai/gpt-oss-20b:free'],
                    },
                },
            }
            root_config_path.write_text(json.dumps(initial), encoding='utf-8')
            runtime_config_path.write_text(json.dumps(initial), encoding='utf-8')

            with (
                patch.object(b, 'ROOT', root),
                patch.object(b, 'BMO_HOME', home),
                patch.object(b, 'APP_DATA_DIR', home),
                patch.object(b, 'CONFIG_DIR', runtime_config_dir),
                patch.object(b, 'APP_CONFIG', root_config_dir / 'app_config.json'),
                patch.object(b, 'RUNTIME_APP_CONFIG', runtime_config_dir / 'app_config.json'),
                patch.object(b, 'NANOBOT_CONFIG', root_config_path),
                patch.object(b, 'RUNTIME_CONFIG', runtime_config_path),
                patch.object(b, 'NANOBOT_RUNTIME_CONFIG', nanobot_runtime_path),
                patch.object(b, 'ensure_bmo_home_layout'),
                patch('migration_backup.prepare_upgrade_backup'),
                patch.object(b.nanobot_integration, 'invalidate_runtime'),
                patch.object(b, 'openai_codex_auth_status', return_value=True),
                patch.dict(os.environ, {'NANOBOT_CONFIG_PATH': str(nanobot_runtime_path)}),
            ):
                settings = b.update_settings({
                    'nanobot': {
                        'provider': 'openai-codex',
                        'model': 'openai_codex/gpt-5.6-sol',
                    },
                })

            saved_runtime = json.loads(nanobot_runtime_path.read_text(encoding='utf-8'))
            saved_defaults = saved_runtime['agents']['defaults']
            self.assertEqual(settings['nanobot']['provider'], 'openai_codex')
            self.assertEqual(settings['nanobot']['model'], 'openai-codex/gpt-5.6-sol')
            self.assertEqual(saved_defaults['provider'], 'openai_codex')
            self.assertEqual(saved_defaults['model'], 'openai-codex/gpt-5.6-sol')
            self.assertEqual(saved_defaults['fallback_models'], ['openai/gpt-oss-20b:free'])


if __name__ == '__main__':
    unittest.main()
