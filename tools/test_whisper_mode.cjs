// Run npm run build first. Uses the Playwright setup from test_ui.cjs.
const { test } = require('node:test')
const { chromium } = require('playwright')

test('last Whisper mode follows the latest transcription when GPU stays enabled', async t => {
  const { preview } = await import('vite')
  const server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
  t.after(() => server.close())
  const browser = await chromium.launch({ executablePath: process.env.BMO_TEST_CHROMIUM })
  t.after(() => browser.close())
  const page = await browser.newPage()
  await page.addInitScript(() => { window.bmoDesktop = { getBmoToken: async () => 'fixture' } })
  let lastMode = 'gpu'
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    const whisper = { gpu_enabled: true, lastMode, lastDevice: lastMode === 'cpu' ? 'CPU' : 'Vulkan1' }
    let json = {}
    if (path === '/api/settings') json = { app: { onboardingComplete: true }, whisper }
    if (path === '/api/system') json = { whisperConfig: whisper }
    return route.fulfill({ json })
  })
  await page.goto(server.resolvedUrls.local[0])
  await page.getByRole('button', { name: 'Configuracoes', exact: true }).click()
  const mode = page.locator('p').filter({ has: page.getByText('Ultimo modo', { exact: true }) })
  await mode.getByText('gpu', { exact: true }).waitFor()
  const device = page.locator('p').filter({ has: page.getByText('Último dispositivo', { exact: true }) })
  await device.getByText('Vulkan1', { exact: true }).waitFor()
  lastMode = 'cpu'
  await mode.getByText('cpu', { exact: true }).waitFor({ timeout: 8000 })
  await device.getByText('CPU', { exact: true }).waitFor()
  if (!await page.getByLabel('Usar GPU para reconhecimento de voz').isChecked()) throw Error('GPU preference changed')
})
