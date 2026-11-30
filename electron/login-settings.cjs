function applyLoginSettings(app, { platform, packaged, executable, enabled }) {
  if (platform !== 'win32' || !packaged) return false;
  const current = app.getLoginItemSettings({ path: executable, args: [] });
  if (current.openAtLogin !== Boolean(enabled)) {
    app.setLoginItemSettings({ name: 'com.bmo.desktop.v3', openAtLogin: Boolean(enabled), path: executable, args: [] });
  }
  return true;
}
module.exports = { applyLoginSettings };
