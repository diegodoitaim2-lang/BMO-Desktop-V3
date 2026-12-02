const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { setTimeout: delay } = require('node:timers/promises');
const { pathToFileURL } = require('node:url');
const zlib = require('node:zlib');

const executable = path.resolve(process.argv[2] || path.join('electron-release', 'win-unpacked', 'BMO.exe'));
const tempParent = path.resolve(process.env.BMO_TEST_TEMP_DIR || os.tmpdir());
const timeoutMs = 60000;

function availablePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      server.close(error => error ? reject(error) : resolve(port));
    });
  });
}

async function getTarget(port) {
  const response = await fetch(`http://127.0.0.1:${port}/json/list`);
  if (!response.ok) throw new Error(`DevTools endpoint returned HTTP ${response.status}`);
  const targets = await response.json();
  const expectedUrl = pathToFileURL(path.join(path.dirname(executable), 'resources', 'app.asar', 'dist', 'index.html')).href;
  return targets.find(target => target.type === 'page' && target.url === expectedUrl);
}

function connectDevTools(url) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(url);
    const pending = new Map();
    let nextId = 0;
    const failPending = error => {
      for (const { reject: rejectCall, timer } of pending.values()) {
        clearTimeout(timer);
        rejectCall(error);
      }
      pending.clear();
    };

    socket.addEventListener('open', () => {
      socket.addEventListener('message', event => {
        const message = JSON.parse(event.data);
        if (!message.id) return;
        const call = pending.get(message.id);
        if (!call) return;
        clearTimeout(call.timer);
        pending.delete(message.id);
        if (message.error) call.reject(new Error(message.error.message));
        else call.resolve(message.result);
      });
      socket.addEventListener('close', () => failPending(new Error('DevTools connection closed')));
      socket.addEventListener('error', () => failPending(new Error('DevTools connection failed')));
      resolve({
        send(method, params = {}) {
          const id = ++nextId;
          return new Promise((resolveCall, rejectCall) => {
            const timer = setTimeout(() => {
              pending.delete(id);
              rejectCall(new Error(`DevTools call timed out: ${method}`));
            }, 10000);
            pending.set(id, { resolve: resolveCall, reject: rejectCall, timer });
            socket.send(JSON.stringify({ id, method, params }));
          });
        },
        close() {
          socket.close();
        },
      });
    }, { once: true });

    socket.addEventListener('error', () => reject(new Error('Could not connect to DevTools')), { once: true });
  });
}

function inspectPng(data) {
  assert.equal(data.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', 'Renderer did not return a PNG screenshot');
  let width;
  let height;
  let bitDepth;
  let colorType;
  let interlace;
  const imageData = [];

  for (let offset = 8; offset < data.length;) {
    const length = data.readUInt32BE(offset);
    const type = data.toString('ascii', offset + 4, offset + 8);
    const chunk = data.subarray(offset + 8, offset + 8 + length);
    if (type === 'IHDR') {
      width = chunk.readUInt32BE(0);
      height = chunk.readUInt32BE(4);
      bitDepth = chunk[8];
      colorType = chunk[9];
      interlace = chunk[12];
    } else if (type === 'IDAT') {
      imageData.push(chunk);
    } else if (type === 'IEND') {
      break;
    }
    offset += length + 12;
  }

  assert.equal(bitDepth, 8, 'Unsupported screenshot bit depth');
  assert.ok(colorType === 2 || colorType === 6, 'Unsupported screenshot color format');
  assert.equal(interlace, 0, 'Interlaced screenshots are unsupported');
  const channels = colorType === 6 ? 4 : 3;
  const bytesPerRow = width * channels;
  const raw = zlib.inflateSync(Buffer.concat(imageData));
  const pixels = Buffer.alloc(height * bytesPerRow);
  let sourceOffset = 0;

  const paeth = (left, above, upperLeft) => {
    const estimate = left + above - upperLeft;
    const leftDistance = Math.abs(estimate - left);
    const aboveDistance = Math.abs(estimate - above);
    const upperLeftDistance = Math.abs(estimate - upperLeft);
    if (leftDistance <= aboveDistance && leftDistance <= upperLeftDistance) return left;
    return aboveDistance <= upperLeftDistance ? above : upperLeft;
  };

  for (let y = 0; y < height; y++) {
    const filter = raw[sourceOffset++];
    const rowOffset = y * bytesPerRow;
    for (let x = 0; x < bytesPerRow; x++) {
      const value = raw[sourceOffset++];
      const left = x >= channels ? pixels[rowOffset + x - channels] : 0;
      const above = y > 0 ? pixels[rowOffset + x - bytesPerRow] : 0;
      const upperLeft = y > 0 && x >= channels ? pixels[rowOffset + x - bytesPerRow - channels] : 0;
      let predictor = 0;
      if (filter === 1) predictor = left;
      else if (filter === 2) predictor = above;
      else if (filter === 3) predictor = Math.floor((left + above) / 2);
      else if (filter === 4) predictor = paeth(left, above, upperLeft);
      else assert.equal(filter, 0, `Unsupported PNG filter ${filter}`);
      pixels[rowOffset + x] = (value + predictor) & 0xff;
    }
  }

  let brightPixels = 0;
  for (let pixel = 0; pixel < width * height; pixel++) {
    const offset = pixel * channels;
    const luminance = (pixels[offset] * 299 + pixels[offset + 1] * 587 + pixels[offset + 2] * 114) / 1000;
    if (luminance >= 64) brightPixels++;
  }
  return { width, height, brightPixels, brightRatio: brightPixels / (width * height) };
}

async function main() {
  assert.ok(fs.existsSync(executable), `Packaged executable not found: ${executable}`);
  fs.mkdirSync(tempParent, { recursive: true });
  const tempRoot = fs.mkdtempSync(path.join(tempParent, 'bmo-renderer-smoke-'));
  const screenshotPath = process.env.BMO_TEST_SCREENSHOT;
  const keepFailureArtifacts = process.env.BMO_TEST_KEEP_FAILURE === '1';
  let child;
  let devTools;
  let renderer;
  let passed = false;

  try {
    const debugPort = await availablePort();
    const backendPort = await availablePort();
    let websocketPort = await availablePort();
    while (websocketPort === backendPort) websocketPort = await availablePort();
    child = spawn(executable, [
      `--user-data-dir=${path.join(tempRoot, 'electron-profile')}`,
      `--remote-debugging-port=${debugPort}`,
      '--no-first-run',
    ], {
      env: {
        ...process.env,
        BMO_RENDERER_SMOKE_TEST: '1',
        BMO_HOME: path.join(tempRoot, 'bmo-home'),
        BMO_BACKEND_PORT: String(backendPort),
        BMO_WEBSOCKET_PORT: String(websocketPort),
      },
      stdio: 'ignore',
      windowsHide: true,
    });

    const deadline = Date.now() + timeoutMs;
    let target;
    while (Date.now() < deadline && !target) {
      if (child.exitCode !== null) throw new Error(`Packaged app exited early with code ${child.exitCode}`);
      try {
        target = await getTarget(debugPort);
      } catch {
        await delay(250);
      }
    }
    assert.ok(target, 'Packaged app did not expose a renderer page');
    devTools = await connectDevTools(target.webSocketDebuggerUrl);
    await devTools.send('Page.enable');
    await devTools.send('Runtime.enable');

    while (Date.now() < deadline) {
      const evaluation = await devTools.send('Runtime.evaluate', {
        expression: `(() => {
          const root = document.getElementById('root');
          const text = root?.innerText || '';
          const visibleText = [...(root?.querySelectorAll('*') || [])].some(element => {
            const rect = element.getBoundingClientRect();
            const style = getComputedStyle(element);
            return element.children.length === 0 && element.textContent.trim() &&
              rect.width > 0 && rect.height > 0 && style.visibility !== 'hidden' &&
              style.display !== 'none' && Number(style.opacity) > 0;
          });
          return { url: location.href, readyState: document.readyState,
            rootChildren: root?.children.length || 0, text, visibleText,
            viewport: { width: innerWidth, height: innerHeight } };
        })()`,
        returnByValue: true,
      });
      renderer = evaluation.result.value;
      if (renderer && renderer.readyState === 'complete' &&
          renderer.rootChildren > 0 && renderer.visibleText &&
          renderer.text.includes('Chat') && renderer.text.includes('Memoria') &&
          renderer.viewport.width > 0 && renderer.viewport.height > 0) break;
      await delay(300);
    }

    assert.ok(renderer, 'Renderer did not return document state');
    assert.equal(renderer.readyState, 'complete', 'Packaged document did not finish loading');
    const screenshot = await devTools.send('Page.captureScreenshot', { format: 'png' });
    const image = Buffer.from(screenshot.data, 'base64');
    const visual = inspectPng(image);
    if (screenshotPath) {
      fs.mkdirSync(path.dirname(path.resolve(screenshotPath)), { recursive: true });
      fs.writeFileSync(screenshotPath, image);
    }

    assert.ok(renderer.rootChildren > 0, 'React root is empty');
    assert.ok(renderer.visibleText, 'No visible text was rendered');
    assert.ok(renderer.text.includes('Chat') && renderer.text.includes('Memoria'), 'Expected BMO navigation is missing');
    assert.ok(renderer.url.includes('app.asar'), `Unexpected renderer URL: ${renderer.url}`);

    assert.ok(visual.brightRatio >= 0.001, `Renderer screenshot is nearly black (${(visual.brightRatio * 100).toFixed(3)}% visible pixels)`);

    passed = true;
    console.log(`Renderer smoke test passed: ${visual.width}x${visual.height}, ${(visual.brightRatio * 100).toFixed(2)}% visible pixels, ${renderer.text.length} UI text characters.`);
    if (screenshotPath) console.log(`Screenshot: ${path.resolve(screenshotPath)}`);
  } finally {
    if (devTools) {
      try {
        await devTools.send('Browser.close');
      } catch {
        devTools.close();
      }
    }
    if (child && child.exitCode === null) {
      await Promise.race([
        new Promise(resolve => child.once('exit', resolve)),
        delay(5000),
      ]);
      if (child.exitCode === null) child.kill();
    }
    if (!passed && keepFailureArtifacts) {
      console.error(`Renderer smoke artifacts retained: ${tempRoot}`);
    } else {
      for (let attempt = 1; attempt <= 10; attempt++) {
        try {
          fs.rmSync(tempRoot, { recursive: true, force: true });
          break;
        } catch (error) {
          if (!['EPERM', 'EACCES', 'EBUSY'].includes(error.code) || attempt === 10) throw error;
          await delay(500);
        }
      }
    }
  }
}

main().catch(error => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
