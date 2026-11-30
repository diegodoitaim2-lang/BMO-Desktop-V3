"""Exercise backend profile initialization and check the V3 installer contract."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProfileIsolation(unittest.TestCase):
    def test_default_and_explicit_home(self):
        with tempfile.TemporaryDirectory() as temp:
            user = Path(temp)
            local = user / 'Local'
            old = [user / '.bmo', local / 'BMO']
            for folder in old:
                folder.mkdir(parents=True)
                (folder / 'history.json').write_text('["legacy sentinel"]')
            env = dict(os.environ, HOME=temp, USERPROFILE=temp, LOCALAPPDATA=str(local))
            env.pop('BMO_HOME', None)
            for target in [user / '.bmo-v3', user / 'explicit']:
                if target.name == 'explicit':
                    env['BMO_HOME'] = str(target)
                target.mkdir()
                (target / 'marker').write_text('preserve')
                subprocess.run([sys.executable, '-c',
                                "import sys; from pathlib import Path; "
                                "sys.path.insert(0,'backend'); import bmo_backend as b; "
                                "assert b.APP_DATA_DIR == Path(sys.argv[1]); "
                                "assert b.CONFIG_DIR.is_dir(); assert not b.HISTORY_FILE.exists()",
                                str(target)], cwd=ROOT, env=env, check=True)
                self.assertEqual((target / 'marker').read_text(), 'preserve')
            for folder in old:
                self.assertEqual(list(folder.iterdir()), [folder / 'history.json'])
                self.assertEqual((folder / 'history.json').read_text(), '["legacy sentinel"]')

    def test_installer_namespace_and_uninstall_hook(self):
        pkg = json.loads((ROOT / 'package.json').read_text())
        build = pkg['build']
        nsis = build['nsis']
        self.assertEqual(build['appId'], 'com.bmo.desktop.v3')
        self.assertNotIn('guid', nsis)  # electron-builder derives it from appId
        self.assertEqual(pkg['name'], 'bmo-desktop-v3')
        self.assertEqual(pkg['productName'], 'BMO Desktop V3')
        self.assertEqual(build['productName'], pkg['productName'])
        self.assertEqual(nsis['shortcutName'], pkg['productName'])
        self.assertFalse(nsis['allowToChangeInstallationDirectory'])
        self.assertFalse(nsis['deleteAppDataOnUninstall'])
        hook = (ROOT / nsis['include']).read_text().split('!macro customUnInstall\n')[1].split('!macroend')[0]
        self.assertEqual([line.strip() for line in hook.splitlines()], [
            '${ifNot} ${isUpdated}',
            r'DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "com.bmo.desktop.v3"',
            '${endIf}',
        ])


if __name__ == '__main__':
    unittest.main()
