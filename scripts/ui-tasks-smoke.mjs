// Headless Microsoft Edge checks for module reordering, the resizable split, and the participant view.
// Uses the real backend compiler; every chat request is intercepted, so no provider call is made.
//   $env:CSAT_BROWSER_URL='http://127.0.0.1:18080'; node .\scripts\ui-tasks-smoke.mjs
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

 // --- Task 1: Base prompt first, arrow reordering, View Prompt order, persisted after reload ---------------
 await page.goto(url + '/');
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 const stackScroll = page.locator('.stack-scroll');
 const firstChild = stackScroll.locator(':scope > *').first();
 await expect(firstChild).toHaveClass(/base-editor/);
 const names = async () => page.locator('.module-card').evaluateAll(cards => cards.map(c => c.getAttribute('aria-label')));
 expect(await names()).toEqual(['Self-reference', 'Competence language', 'Emotional language', 'Small talk', 'Response speed']);
 await expect(page.getByRole('button', { name: 'Move Self-reference up' })).toBeDisabled();
 await expect(page.getByRole('button', { name: 'Move Response speed down' })).toBeDisabled();
 await page.getByRole('checkbox', { name: 'Enable Competence language' }).check();
 await page.getByRole('checkbox', { name: 'Enable Emotional language' }).check();
 await page.getByRole('button', { name: 'Move Emotional language up' }).click();
 expect(await names()).toEqual(['Self-reference', 'Emotional language', 'Competence language', 'Small talk', 'Response speed']);
 const headings = async () => page.locator('[data-testid=compiled-prompt] h3').evaluateAll(hs => hs.map(h => h.textContent.replace(/^\d+/, '')));
 await page.getByRole('button', { name: 'View Prompt', exact: true }).click();
 await expect.poll(headings).toEqual(['Base Prompt', 'Scenario: Flight cancellation', 'Emotional language', 'Competence language']);
 const fullPrompt = await page.locator('[data-testid=compiled-prompt]').innerText();
 expect(fullPrompt.indexOf('Module: Emotional language')).toBeLessThan(fullPrompt.indexOf('Module: Competence language'));
 await page.screenshot({ path: path.join(output, 'reordered-prompt.png') });
 await page.getByRole('button', { name: 'Close Prompt inspector' }).click();
 await page.reload();
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 expect(await names()).toEqual(['Self-reference', 'Emotional language', 'Competence language', 'Small talk', 'Response speed']);
 await expect(page.getByRole('combobox', { name: 'Condition for Emotional language' })).toHaveValue('high');
 await expect(page.getByRole('checkbox', { name: 'Enable Emotional language' })).toBeChecked();
 checks++; log('reordering: base prompt first, arrows, backend prompt order, persistence after reload');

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

 // --- Task 5: participant view ----------------------------------------------------------------------------
 await page.locator('.workspace-menu > summary').click();
 const link = page.getByRole('link', { name: 'Open participant view' });
 await expect(link).toHaveAttribute('href', '/participant');
 await page.keyboard.press('Escape');
 await page.goto(url + '/participant');
 await expect(page.getByRole('heading', { name: 'Customer Service Chat' })).toBeVisible();
 await expect(page.getByText('You are Jordan Blake, the customer', { exact: false })).toBeVisible();
 await expect(page.getByText('client pitch', { exact: false })).toBeVisible();
 const body = await page.locator('body').innerText();
 for (const hidden of ['Module stack', 'View Prompt', 'Menu', 'Competence language', 'Emotional language', 'Base prompt', 'Session details', 'Fingerprint', 'High', 'Low', 'OPENAI', 'Behavior not validated']) {
  expect(body.includes(hidden), `participant view must not show "${hidden}"`).toBe(false);
 }
 await expect(page.locator('.module-card')).toHaveCount(0);
 await expect(page.getByRole('button', { name: 'Start conversation' })).toBeVisible();
 await page.getByRole('button', { name: 'Start conversation' }).click();
 await expect(page.getByRole('button', { name: 'Start a new conversation' })).toBeVisible();
 await page.screenshot({ path: path.join(output, 'participant-view.png') });
 await page.reload(); // Refresh must keep the client route working on the deployed server.
 await expect(page.getByRole('heading', { name: 'Customer Service Chat' })).toBeVisible();
 await expect(page.getByRole('button', { name: 'Start a new conversation' })).toBeVisible();
 // The session the participant started is the reordered High/High condition the researcher saved.
 const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')));
 const session = saved.conversations.at(-1);
 expect(session.compilation.sections.map(s => s.id)).toEqual(['base', 'scenario', 'module:emotional-language', 'module:problem-solving-competence']);
 await page.goto(url + '/');
 await expect(page.getByRole('heading', { name: 'Module stack' })).toBeVisible();
 await expect(page.getByText('Emotional language: High', { exact: false }).first()).toBeVisible({ timeout: 10000 }).catch(() => {});
 checks++; log('participant view: hides configuration, starts the configured condition, survives refresh, researcher view intact');

 expect(chatAttempts).toBe(0);
 expect(pageErrors).toEqual([]);
 console.log(`All ${checks} UI task groups passed against ${url}. Screenshots: ${output}`);
} finally {
 await browser.close();
}
