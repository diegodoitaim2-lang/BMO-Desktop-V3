// Build the frontend first and use the Playwright setup from test_ui.cjs.
const assert = require('node:assert/strict')
const test = require('node:test')
const { chromium } = require('playwright')

function tone() {
  const rate = 16000
  const wav = Buffer.alloc(44 + rate * 4)
  wav.write('RIFF')
  wav.writeUInt32LE(wav.length - 8, 4)
  wav.write('WAVEfmt ', 8)
  wav.writeUInt32LE(16, 16)
  wav.writeUInt16LE(1, 20)
  wav.writeUInt16LE(1, 22)
  wav.writeUInt32LE(rate, 24)
  wav.writeUInt32LE(rate * 2, 28)
  wav.writeUInt16LE(2, 32)
  wav.writeUInt16LE(16, 34)
  wav.write('data', 36)
  wav.writeUInt32LE(wav.length - 44, 40)
  for (let i = 0; i < rate * 2; i++) wav.writeInt16LE(Math.round(800 * Math.sin(i * 2 * Math.PI * 220 / rate)), 44 + 2 * i)
  return wav.toString('base64')
}

test('mouth follows WAV playback, natural completion and stop', async t => {
  const { preview } = await import('vite')
  const server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
  t.after(() => server.close())
  const browser = await chromium.launch({ executablePath: process.env.BMO_TEST_CHROMIUM })
  t.after(() => browser.close())
  const page = await browser.newPage()
  await page.addInitScript(() => {
    window.bmoDesktop = { getBmoToken: async () => 'fixture' }
    window.Audio = class extends Audio {
      constructor(...args) { super(...args); window.testPlayer = this }
    }
  })
  let synthesis
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/speak') { synthesis = route; return }
    const data = path === '/api/settings' ? { app: { onboardingComplete: true, voice: { enabled: true } } } : {}
    await route.fulfill({ json: data })
  })
  await page.goto(server.resolvedUrls.local[0])
  for (const cancel of [false, true]) {
    const box = page.getByPlaceholder('Digite sua mensagem para o BMO...')
    await box.fill('testar voz')
    const request = page.waitForRequest(r => r.url().endsWith('/api/speak'))
    await box.press('Enter')
    await request
    await page.getByText('Teste de voz do BMO funcionando.', { exact: true }).first().waitFor()
    assert.equal(await page.locator('.state-speaking').count(), 0, 'mouth active before synthesized audio arrived')
    await synthesis.fulfill({ json: { ok: true, wavBase64: tone() } })
    await page.waitForFunction(() => window.testPlayer?.currentTime > 0.1 && !window.testPlayer.paused)
    const face = page.locator('.state-speaking .bmo-face')
    const first = await face.getAttribute('src')
    await page.waitForFunction(src => {
      const img = document.querySelector('.state-speaking .bmo-face')
      return img && img.src !== new URL(src, location.href).href && !window.testPlayer.paused
    }, first)
    if (cancel) await page.getByRole('button', { name: 'Interromper conversa' }).click()
    await page.locator('.state-idle').waitFor()
    assert.equal(await page.evaluate(() => window.testPlayer.paused), true)
    assert.equal(await page.evaluate(() => window.testPlayer.ended), !cancel)
  }
})
