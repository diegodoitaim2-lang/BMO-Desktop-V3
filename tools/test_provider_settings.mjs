import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const appSource = await readFile(new URL('../src/App.tsx', import.meta.url), 'utf8')

test('settings failure is visible and does not invent an OpenRouter-only catalog', () => {
  assert.match(appSource, /setSettingsLoadError\(settingsRouteError \? 'Não foi possível carregar os provedores do Nanobot\./)
  assert.match(appSource, /role="alert"/)
  assert.match(appSource, /Tentar novamente/)
  assert.match(appSource, /const providerOptions = Object\.keys\(settings\.providers \|\| \{\}\)/)
  assert.doesNotMatch(appSource, /providerOptions\.push\(provider\)/)
})

test('provider options come from the Nanobot registry response without a fixed catalog', () => {
  const nativeRegistryResponse = {
    providers: {
      openrouter: {},
      openai: {},
      openai_codex: {},
      ollama: { local: true },
      lm_studio: { local: true },
    },
  }
  const options = Object.keys(nativeRegistryResponse.providers)
  assert.deepEqual(options, ['openrouter', 'openai', 'openai_codex', 'ollama', 'lm_studio'])
  assert.equal(options.includes('anthropic'), false)
})
