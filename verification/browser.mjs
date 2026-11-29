import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import { existsSync } from 'node:fs';
import { mkdtemp, mkdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { setTimeout as pause } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const root = fileURLToPath(new URL('../', import.meta.url));
const capture = process.argv.includes('--capture');
const output = path.resolve(process.env.RELAY_MEDIA_DIR || path.join(root, 'evidence/media'));
const temp = await mkdtemp(path.join(tmpdir(), 'relay-desk-browser-'));
const service = spawn('python3', ['-m', 'backend.server', '--port', '0', '--db', path.join(temp, 'test.sqlite3')], { cwd: root, stdio: ['ignore', 'pipe', 'inherit'] });
const startup = createInterface({input: service.stdout});
let origin;
let browser;
const id = 'TK-1042';
const errors = [];

async function ready() {
  for await (const line of startup) {
    const match = line.match(/^Relay Desk listening on (http:\/\/127\.0\.0\.1:\d+)$/);
    if (match) {
      origin = match[1];
      assert.equal((await fetch(origin + '/api/tickets')).status, 200);
      return;
    }
  }
  throw Error('The test server exited before reporting its listening address');
}

async function getTicket(ticketId) {
  const response = await fetch(origin + '/api/tickets/' + ticketId);
  assert.equal(response.status, 200);
  return (await response.json()).ticket;
}

async function change(page, field, value) {
  const saved = page.waitForResponse(r => r.request().method() === 'PATCH' && r.url().endsWith('/' + id));
  await page.getByTestId(field).selectOption({label: value});
  assert.equal((await saved).status(), 200);
  await page.waitForFunction(({field, value}) => document.querySelector('[data-testid="' + field + '"]')?.selectedOptions[0]?.textContent.trim() === value, {field, value});
}

async function newPage(viewport, record = false) {
  const context = await browser.newContext({viewport, reducedMotion: 'reduce', recordVideo: record ? {dir: temp, size: viewport} : undefined});
  const page = await context.newPage();
  page.on('pageerror', err => errors.push(err.message));
  page.setDefaultTimeout(7000);
  await page.goto(origin);
  await page.getByTestId('ticket-' + id).waitFor();
  return page;
}

async function hold(ms) { if (capture) await pause(ms); }

try {
  await ready();
  const macChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  browser = await chromium.launch({executablePath: process.env.CHROME_BIN || (existsSync(macChrome) ? macChrome : undefined)});
  if (capture) await mkdir(output, {recursive: true});

  const desktop = await newPage({width: 1440, height: 900}, capture);
  await desktop.getByTestId('ticket-' + id).click();
  assert.equal((await getTicket(id)).owner, null);
  await hold(6000);
  if (capture) await desktop.screenshot({path: path.join(output, '01-desktop.png')});
  await change(desktop, 'ticket-owner', 'Alex Morgan');
  await hold(5200);
  await change(desktop, 'ticket-status', 'In progress');
  await hold(5600);
  await change(desktop, 'ticket-status', 'Resolved');
  await hold(7200);
  const resolved = await getTicket(id);
  assert.equal(resolved.owner, 'Alex Morgan');
  assert.equal(resolved.status, 'Resolved');
  assert.ok(resolved.activity.length >= 4);
  assert.match(await desktop.getByTestId('ticket-' + id).innerText(), /Resolved/);
  if (capture) await desktop.screenshot({path: path.join(output, '03-resolved.png')});
  await desktop.reload();
  await desktop.getByTestId('ticket-' + id).click();
  assert.equal(await desktop.getByTestId('ticket-status').inputValue(), 'Resolved');
  assert.equal(await desktop.getByTestId('ticket-owner').inputValue(), 'Alex Morgan');
  await hold(4600);
  const desktopVideo = desktop.video();
  await desktop.context().close();
  console.log('PASS desktop assignment, transitions, activity, refresh and API read-back');

  const mobile = await newPage({width: 390, height: 844}, capture);
  await mobile.getByTestId('status-filter').selectOption({label: 'Resolved'});
  await hold(6500);
  if (capture) await mobile.screenshot({path: path.join(output, '02a-mobile-list.png')});
  await mobile.getByTestId('ticket-' + id).click();
  assert.equal(await mobile.getByTestId('ticket-status').inputValue(), 'Resolved');
  await hold(6500);
  if (capture) await mobile.screenshot({path: path.join(output, '02b-mobile-detail.png')});
  await mobile.getByTestId('mobile-back').click();
  assert.equal(await mobile.getByTestId('status-filter').inputValue(), 'Resolved');
  await hold(4600);
  const mobileVideo = mobile.video();
  await mobile.context().close();
  console.log('PASS mobile navigation, filter retention and persisted ticket');

  if (capture) {
    const mobilePair = spawnSync('ffmpeg', ['-v','error','-y',
      '-i',path.join(output,'02a-mobile-list.png'),'-i',path.join(output,'02b-mobile-detail.png'),
      '-filter_complex','[0:v]pad=iw+24:ih:0:0:color=0xe7e8ea[l];[l][1:v]hstack',
      '-frames:v','1',path.join(output,'02-mobile.png')], {encoding:'utf8'});
    assert.equal(mobilePair.status, 0, mobilePair.stderr);
    const invoiceVideo = path.join(output, 'relay-desk.mp4');
    const conversion = spawnSync('ffmpeg', ['-v','error','-y','-i',await desktopVideo.path(),'-i',await mobileVideo.path(),'-filter_complex',
      '[0:v]setsar=1,fps=25[a];[1:v]scale=-2:900,pad=1440:900:(ow-iw)/2:(oh-ih)/2:color=0xf3f2f1,setsar=1,fps=25[b];[a][b]concat=n=2:v=1:a=0[v]',
      '-map','[v]','-pix_fmt','yuv420p','-c:v','libx264','-crf','19','-movflags','+faststart', invoiceVideo], {encoding: 'utf8'});
    assert.equal(conversion.status, 0, conversion.stderr);
  }

  for (const width of [320, 768, 1024, 1440]) {
    const page = await newPage({width, height: 820});
    for (const surface of ['list','detail']) {
      if (surface === 'detail') await page.getByTestId('ticket-' + id).click();
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, surface + ' overflow at ' + width);
    }
    await page.context().close();
  }
  console.log('PASS list and detail widths 320, 768, 1024, 1440');

  const page = await newPage({width: 1280, height: 850});
  await page.getByTestId('new-ticket').click();
  const uniqueTitle = 'Browser verification request';
  await page.getByTestId('create-title').fill(uniqueTitle);
  await page.getByTestId('create-customer').fill('Test Customer');
  await page.getByTestId('create-message').fill('Please review this synthetic request.');
  const createdResponse = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/api/tickets'));
  await page.getByTestId('create-submit').click();
  const response = await createdResponse;
  assert.equal(response.status(), 201);
  const created = (await response.json()).ticket;
  assert.equal(created.title, uniqueTitle);
  await page.getByTestId('ticket-search').fill(uniqueTitle);
  await page.getByTestId('ticket-' + created.id).click();
  assert.equal(await page.locator('[data-testid^="ticket-TK-"]:visible').count(), 1);
  let deleteRequests = 0;
  page.on('request', request => { if (request.method() === 'DELETE') deleteRequests++; });
  await page.getByTestId('delete-ticket').click();
  await page.getByTestId('delete-cancel').click();
  assert.equal(deleteRequests, 0);
  assert.equal((await getTicket(created.id)).version, created.version);
  await page.getByTestId('delete-ticket').click();
  const deleted = page.waitForResponse(r => r.request().method() === 'DELETE');
  await page.getByTestId('delete-confirm').click();
  assert.equal((await deleted).status(), 204);
  await page.getByTestId('ticket-' + created.id).waitFor({state: 'hidden'});
  assert.equal((await fetch(origin + '/api/tickets/' + created.id)).status, 404);
  await page.context().close();
  const phone = await newPage({width: 390, height: 844});
  await phone.getByTestId('ticket-' + id).click();
  await change(phone, 'ticket-owner', 'Jamie Rivera');
  assert.equal((await getTicket(id)).owner, 'Jamie Rivera');
  await phone.getByTestId('mobile-back').click();
  await phone.getByTestId('ticket-' + id).click();
  assert.equal(await phone.getByTestId('ticket-owner').inputValue(), 'Jamie Rivera');

  // Another browser edits the same record after the phone opened its detail.
  const other = await newPage({width: 1280, height: 850});
  await other.getByTestId('ticket-' + id).click();
  await change(other, 'ticket-status', 'Open');
  const staleSave = phone.waitForResponse(r => r.request().method() === 'PATCH');
  await phone.getByTestId('ticket-status').selectOption({label: 'In progress'});
  assert.equal((await staleSave).status(), 409);
  await phone.waitForFunction(() => document.querySelector('[data-testid="ticket-status"]')?.value === 'Open');
  assert.equal((await getTicket(id)).status, 'Open');
  await change(other, 'ticket-status', 'Resolved');
  await phone.route('**/api/tickets/' + id, route =>
    route.request().method() === 'GET' ? route.abort('failed') : route.continue()
  );
  const interrupted = phone.waitForEvent('requestfailed', { predicate: r => r.method() === 'GET' && r.url().endsWith('/' + id) });
  await phone.getByTestId('ticket-status').selectOption({label: 'In progress'});
  await interrupted;
  const retry = phone.getByRole('button', {name: 'Reload ticket'});
  await retry.waitFor();
  assert.doesNotMatch(await phone.locator('body').innerText(), /was deleted by|no longer exists/i);
  assert.equal((await getTicket(id)).status, 'Resolved');
  await phone.unroute('**/api/tickets/' + id);
  await retry.click();
  await phone.waitForFunction(() => document.querySelector('[data-testid="ticket-status"]')?.value === 'Resolved');
  await phone.context().close();
  await other.context().close();
  console.log('PASS mobile edit, stale save and authoritative reload across independent clients');
  assert.deepEqual(errors, []);
  console.log('PASS creation, search, cancelled and confirmed deletion; no page errors');
} finally {
  await browser?.close();
  if (service.exitCode === null && service.signalCode === null) {
    const stopped = once(service, 'exit');
    service.kill();
    await stopped;
  }
  await rm(temp, {recursive: true, force: true});
}
