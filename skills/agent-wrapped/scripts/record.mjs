// Render the animated deck to MP4 using headless Chrome and ffmpeg. Needs Node 22+.
import {spawn, execFileSync} from 'node:child_process';
import {mkdtempSync, existsSync, readFileSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir, availableParallelism} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const html = resolve(process.argv[2]), base = html.replace(/\.html$/, ''), fps = 30;
const chrome = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome', '/usr/bin/chromium'].find(existsSync);
if (!chrome) throw new Error('Chrome not found; set CHROME=/path/to/chrome');
const profile = mkdtempSync(join(tmpdir(), 'wrapped-'));
const browser = spawn(chrome, ['--headless', '--disable-gpu', '--remote-debugging-port=0',
  `--user-data-dir=${profile}`, pathToFileURL(html).href + '#record'], {stdio: 'ignore'});
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  const portFile = join(profile, 'DevToolsActivePort');
  let page;
  for (let i = 0; i < 100 && !page; i++) {
    await sleep(100);
    if (!existsSync(portFile)) continue;
    const port = readFileSync(portFile, 'utf8').split('\n')[0];
    page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page');
  }
  if (!page) throw new Error('Chrome did not start');
  const port = new URL(page.webSocketDebuggerUrl).port;
  async function connect(target) {
    const ws = new WebSocket(target.webSocketDebuggerUrl), waiting = new Map();
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
    ws.onmessage = e => { const m = JSON.parse(e.data); waiting.get(m.id)?.(m); };
    let id = 0;
    const send = (method, params) => new Promise((ok, bad) => {
      waiting.set(++id, m => { waiting.delete(m.id);
        const fail = m.error?.message || m.result?.exceptionDetails?.exception?.description;
        fail ? bad(new Error(fail)) : ok(m.result); });
      ws.send(JSON.stringify({id, method, params}));
    });
    const evaluate = async expression =>
      (await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true})).result.value;
    for (let i = 0; i < 50 && await evaluate('typeof draw') !== 'function'; i++) await sleep(100);
    return {send, evaluate};
  }
  const first = await connect(page);
  const frames = Math.floor(await first.evaluate('DURATION') * fps);
  // render slices in parallel tabs, then join them
  const workers = Math.max(1, Math.min(4, availableParallelism() - 1)), size = Math.ceil(frames / workers);
  const tabs = [first];
  for (let i = 1; i < workers; i++) tabs.push(await connect(await (await fetch(
    `http://127.0.0.1:${port}/json/new?${pathToFileURL(html).href}%23record`, {method: 'PUT'})).json()));
  const parts = await Promise.all(tabs.map(async (tab, w) => {
    const part = join(profile, `part${w}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', `${fps}`, '-i', '-',
      '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', part], {stdio: ['pipe', 'inherit', 'inherit']});
    for (let i = w * size; i < Math.min(frames, (w + 1) * size); i++) {
      const url = await tab.evaluate(`draw(${i / fps}); c.toDataURL('image/jpeg', .92)`);
      if (!ff.stdin.write(Buffer.from(url.split(',')[1], 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    if (await new Promise(r => ff.on('close', r))) throw new Error('ffmpeg failed');
    return part;
  }));
  const list = join(profile, 'parts.txt');
  writeFileSync(list, parts.map(f => `file '${f}'`).join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list,
    '-c', 'copy', '-movflags', '+faststart', base + '.mp4']);
  console.log(`Wrote ${base}.mp4`);
} finally {
  browser.kill();
  await sleep(500);
  rmSync(profile, {recursive: true, force: true});
}
