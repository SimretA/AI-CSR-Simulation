// Headless Microsoft Edge checks for researcher sign-in, module reordering, the resizable split, and participant sessions.
// Uses the real backend compiler; every chat request is intercepted, so no provider call is made.
//   $env:CSAT_BROWSER_URL='http://127.0.0.1:18080'; $env:CSAT_BROWSER_PASSWORD='<password if the server requires sign-in>'
//   node .\scripts\ui-tasks-smoke.mjs
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const require = createRequire(import.meta.url);
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const output = path.join(root, '.run', 'ui-tasks');
await mkdir(output, { recursive: true });
const url = (process.env.CSAT_BROWSER_URL || 'http://127.0.0.1:5180').replace(/\/+$/, '');
const password = process.env.CSAT_BROWSER_PASSWORD || '';
const browser = await chromium.launch({ channel: 'msedge', headless: true });
let checks = 0;
const log = (text) => console.log(`[ok] ${text}`);
try {
 const context = await browser.newContext({ viewport: { width: 1440, height: 960 } });
 const page = await context.newPage();
 const pageErrors = [];
 page.on('pageerror', error => pageErrors.push(error.message));
 let chatAttempts = 0;
 await page.route('**/api/chat', route => { chatAttempts++; return route.abort(); });
 await page.route('**/api/participant/*/chat', route => { chatAttempts++; return route.abort(); });

 // --- Sign-in gate (only when the server has a researcher password) --------------------------------------
 const health = await page.request.get(url + '/api/health');
 if (password) {
  expect(health.status(), 'protected servers must reject anonymous API requests').toBe(401);
  expect((await page.request.get(url + '/healthz')).status()).toBe(200);
  await page.goto(url + '/');
  await expect(page.getByRole('heading', { name: 'Researcher sign-in' })).toBeVisible();
  await page.getByLabel('Research-team password').fill('definitely-not-the-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('Incorrect password.')).toBeVisible();
  await page.getByLabel('Research-team password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Module stack' })).toBeVisible();
  const cookies = await context.cookies(url);
  const session = cookies.find(c => c.name === 'csat_session');
  expect(session, 'session cookie must exist').toBeTruthy();
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe('Lax');
  checks++; log('sign-in: anonymous API 401, public /healthz, wrong password rejected, HttpOnly session cookie');
 } else {
  expect(health.status()).toBe(200);
 }

 // --- Task 1: scenario first, arrow reordering, View Prompt order, persisted after reload -------------------
 await page.goto(url + '/');
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 const stackScroll = page.locator('.stack-scroll');
 const firstChild = stackScroll.locator(':scope > *').first();
 await expect(firstChild).toHaveClass(/scenario-overview/);
 await expect(stackScroll.locator(':scope > *').nth(3)).toHaveClass(/policy-editor/); // after the customer scenario, the case record and the searchable records
 const names = async () => page.locator('.module-list .module-card').evaluateAll(cards => cards.map(c => c.getAttribute('aria-label')));
 expect(await names()).toEqual(['Self-reference', 'Competence language', 'Emotional language', 'Small talk', 'Response speed', 'CSR expertise / experience']);
 await expect(page.getByRole('button', { name: 'Move Self-reference up' })).toBeDisabled();
 await expect(page.getByRole('button', { name: 'Move CSR expertise / experience down' })).toBeDisabled(); // sixth and last of the built-in modules
 await page.getByRole('checkbox', { name: 'Enable Competence language' }).check();
 await page.getByRole('checkbox', { name: 'Enable Emotional language' }).check();
 await page.getByRole('button', { name: 'Move Emotional language up' }).click();
 expect(await names()).toEqual(['Self-reference', 'Emotional language', 'Competence language', 'Small talk', 'Response speed', 'CSR expertise / experience']);
 const headings = async () => page.locator('[data-testid=compiled-prompt] h3').evaluateAll(hs => hs.map(h => h.textContent.replace(/^\d+/, '')));
 await page.getByRole('button', { name: 'View Prompt', exact: true }).click();
 await expect.poll(headings).toEqual(['Role and Instruction Priority', 'CSR Case Record: Flight cancellation', 'Searchable Records', 'CSR Policy', 'Behavioral Instructions', 'Behavioral Module: Emotional language', 'Behavioral Module: Competence language']);
 const fullPrompt = await page.locator('[data-testid=compiled-prompt]').innerText();
 expect(fullPrompt.indexOf('Module: Emotional language')).toBeLessThan(fullPrompt.indexOf('Module: Competence language'));
 await page.screenshot({ path: path.join(output, 'reordered-prompt.png') });
 await page.getByRole('button', { name: 'Close Prompt inspector' }).click();
 await page.reload();
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 expect(await names()).toEqual(['Self-reference', 'Emotional language', 'Competence language', 'Small talk', 'Response speed', 'CSR expertise / experience']);
 await expect(page.getByRole('combobox', { name: 'Condition for Emotional language' })).toHaveValue('high');
 await expect(page.getByRole('checkbox', { name: 'Enable Emotional language' })).toBeChecked();
 checks++; log('reordering: scenario and policy first, arrows, backend prompt order, persistence after reload');

 // --- Task 4: resizable split -----------------------------------------------------------------------------
 const divider = page.getByRole('separator', { name: 'Resize prompt editor' });
 const widthOf = async (selector) => (await page.locator(selector).boundingBox()).width;
 const before = await widthOf('.stack-panel');
 expect(Math.round(before)).toBe(360);
 const box = await divider.boundingBox();
 await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
 await page.mouse.down();
 await page.mouse.move(box.x + 200, box.y + box.height / 2, { steps: 8 });
 await page.mouse.up();
 const after = await widthOf('.stack-panel');
 expect(Math.round(after)).toBe(Math.round(before + 200 - box.width / 2));
 expect(await widthOf('.chat-panel')).toBeGreaterThan(440);
 await page.mouse.move(box.x + 200, box.y + 10); await page.mouse.down(); await page.mouse.move(box.x - 900, box.y + 10, { steps: 5 }); await page.mouse.up();
 expect(Math.round(await widthOf('.stack-panel'))).toBe(260);
 await divider.focus(); await page.keyboard.press('ArrowRight'); await page.keyboard.press('ArrowRight');
 expect(Math.round(await widthOf('.stack-panel'))).toBe(308);
 expect(await page.evaluate(() => window.getSelection().toString())).toBe('');
 await page.reload();
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 expect(Math.round(await widthOf('.stack-panel'))).toBe(308);
 await page.screenshot({ path: path.join(output, 'resized-split.png') });
 await page.setViewportSize({ width: 390, height: 844 });
 await expect(divider).toBeHidden();
 await expect(page.getByRole('button', { name: 'Draft modules' })).toBeVisible();
 await page.setViewportSize({ width: 1440, height: 960 });
 checks++; log('resizable split: drag, minimum widths, keyboard, persistence, hidden on narrow screens');

 // --- Participant sessions (server-side frozen condition, tokenized link) --------------------------------
 await page.locator('.workspace-menu > summary').click();
 await expect(page.getByRole('link', { name: 'Open participant view' })).toHaveCount(0);
 await page.getByRole('button', { name: 'Participant sessions…' }).click();
 const dialog = page.getByRole('dialog', { name: 'Participant sessions' });
 await expect(dialog.getByText(/Emotional language: High · Competence language: High/)).toBeVisible();
 await dialog.getByLabel('Label (participant ID or note)').fill('Smoke P01');
 await dialog.getByLabel('Message limit').fill('5');
 await dialog.getByRole('button', { name: 'Create link' }).click();
 const created = await dialog.getByText(/Link created: /).textContent();
 const link = /Link created: (\S+)/.exec(created)[1];
 expect(link.startsWith(url + '/participant/')).toBe(true);
 await expect(dialog.locator('.sessions-table')).toContainText('Smoke P01');
 await expect(dialog.locator('.sessions-table')).toContainText('Emotional language: High; Competence language: High');
 await page.getByRole('button', { name: 'Close Participant sessions' }).click();
 // The participant opens the link in a fresh, unauthenticated browser context.
 const participantContext = await browser.newContext({ viewport: { width: 1200, height: 900 } });
 const participantPage = await participantContext.newPage();
 participantPage.on('pageerror', error => pageErrors.push(error.message));
 await participantPage.route('**/api/participant/*/chat', route => { chatAttempts++; return route.abort(); });
 await participantPage.goto(link);
 await expect(participantPage.getByRole('heading', { name: 'Customer Service Chat' })).toBeVisible();
 await expect(participantPage.getByText('You are Jordan Blake, the customer', { exact: false })).toBeVisible();
 await expect(participantPage.getByText('client pitch', { exact: false })).toBeVisible();
 await expect(participantPage.getByText('5 messages left')).toBeVisible();
 const body = await participantPage.locator('body').innerText();
 for (const hidden of ['Module stack', 'View Prompt', 'Menu', 'Competence language', 'Emotional language', 'Base prompt', 'Session details', 'Fingerprint', 'High', 'Low', 'OPENAI', 'Behavior not validated', 'Sign in']) {
  expect(body.includes(hidden), `participant view must not show "${hidden}"`).toBe(false);
 }
 expect((await participantContext.cookies(url)).length).toBe(0);
 expect((await participantPage.request.get(url + '/api/health')).status()).toBe(password ? 401 : 200);
 const token = link.split('/participant/')[1];
 const view = await (await participantPage.request.get(url + '/api/participant/' + token)).json();
 expect(Object.keys(view).sort()).toEqual(['customerBrief', 'messages', 'privateCustomerBackground', 'remainingMessages', 'scenarioName', 'status', 'targetDelayMs']);
 expect(JSON.stringify(view)).not.toMatch(/promptText|basePrompt|selectedOption|fingerprint/);
 // A participant cannot inject a configuration.
 expect((await participantPage.request.post(url + '/api/participant/' + token + '/chat', { data: { message: 'hi', configuration: {} } })).status()).toBe(422);
 await participantPage.screenshot({ path: path.join(output, 'participant-view.png') });
 await participantPage.reload();
 await expect(participantPage.getByText('5 messages left')).toBeVisible();
 await participantPage.goto(url + '/participant/not-a-valid-token-value');
 await expect(participantPage.getByText('Link not available')).toBeVisible();
 await participantPage.goto(url + '/participant');
 await expect(participantPage.getByText('Participant link required')).toBeVisible();
 await participantContext.close();
 await page.goto(url + '/');
 await expect(page.getByRole('heading', { name: 'Module stack' })).toBeVisible();
 if (password) {
  await page.locator('.workspace-menu > summary').click();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('heading', { name: 'Researcher sign-in' })).toBeVisible();
  expect((await page.request.get(url + '/api/health')).status()).toBe(401);
 }
 checks++; log('participant sessions: created from the draft, tokenized link without sign-in, nothing hidden leaks, refresh keeps the transcript, researcher view intact');

 expect(chatAttempts).toBe(0);
 expect(pageErrors).toEqual([]);
 console.log(`All ${checks} UI task groups passed against ${url}. Screenshots: ${output}`);
} finally {
 await browser.close();
}
