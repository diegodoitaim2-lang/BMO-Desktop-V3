const path = require('path');
const { execFileSync } = require('child_process');

exports.default = async function afterPack(context) {
  if (context.electronPlatformName !== 'win32') return;

  // electron-builder applies the configured icon and metadata itself.  The
  // legacy post-pack rcedit pass is not required for the installer and can
  // fail on hosted Windows runners when its bundled helper is incompatible.
  return;

  const rcedit = path.join(context.packager.projectDir, 'node_modules', 'electron-winstaller', 'vendor', 'rcedit.exe');
  const icon = path.join(context.packager.projectDir, 'build-support', 'icon.ico');
  const exe = path.join(context.appOutDir, `${context.packager.appInfo.productFilename}.exe`);

  // Some npm layouts omit electron-winstaller's optional rcedit helper.
  // electron-builder already applies the configured icon, so packaging must
  // remain valid when this optional metadata pass is unavailable.
  if (!require('fs').existsSync(rcedit)) {
    console.warn(`Skipping optional rcedit metadata pass: ${rcedit}`);
    return;
  }

  execFileSync(rcedit, [
    exe,
    '--set-icon',
    icon,
    '--set-version-string',
    'FileDescription',
    'BMO',
    '--set-version-string',
    'ProductName',
    'BMO',
    '--set-version-string',
    'CompanyName',
    'BMO',
    '--set-version-string',
    'LegalCopyright',
    'BMO',
  ]);
};
