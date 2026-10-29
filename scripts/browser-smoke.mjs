import { createRequire } from 'node:module';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
const require = createRequire(import.meta.url);
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const output = path.join(root, '.run');
await mkdir(output, { recursive: true });
const url = process.env.CSAT_BROWSER_URL || 'http://127.0.0.1:5180';
const browser = await chromium.launch({ channel: 'msedge', headless: true });
let checks = 0;
try {
 const context = await browser.newContext({ viewport: { width: 1440, height: 960 }, acceptDownloads: true });
 const page = await context.newPage();
 const pageErrors = [];
 page.on('pageerror', error => pageErrors.push(error.message));
 let liveChatAttempts = 0;
 await page.route('**/api/chat', route => { liveChatAttempts++; return route.abort(); });
 const menu = () => page.locator('.workspace-menu > summary').click();
 const openPrompt = () => page.getByRole('button', { name: 'View Prompt', exact: true }).click();
 const closePrompt = () => page.getByRole('button', { name: 'Close Prompt inspector' }).click();
 await page.goto(url);
 await expect(page.getByRole('heading', { name: 'CSAT Prompt Stack Playground' })).toBeVisible();
 await expect(page.getByRole('article', { name: 'Self-reference', exact: true })).toBeVisible();
 expect(await page.locator('.module-card').count()).toBe(5);
 await expect(page.getByRole('heading', { name: 'Compiled prompt', exact: true })).not.toBeVisible();
 await expect(page.getByLabel('Fictional scenario preset')).toHaveCount(0);
 await expect(page.locator('.scenario-title')).toHaveText('Flight cancellation');
 await expect(page.getByLabel('Facts available to the CSR')).not.toBeVisible();
 await expect(page.getByLabel('Configuration name')).not.toBeVisible();
 for (const card of await page.locator('.module-card').all()) {
  await expect(card.getByLabel('Behavioral definition', {exact:true})).not.toBeVisible();
  await expect(card.locator(':scope > select')).toBeVisible();
 }
 const stackBox = await page.locator('.stack-panel').boundingBox();
 const chatBox = await page.locator('.chat-panel').boundingBox();
 expect(chatBox.width).toBeGreaterThan(stackBox.width * 2);
 await page.screenshot({ path: path.join(output, 'workspace-desktop.png'), fullPage: true });
 checks++;

 await page.getByRole('button', { name: 'New conversation', exact: true }).click();
 await expect(page.getByText('Draft matches session', { exact: true })).toBeVisible();
 const initial = await page.getByLabel('Conversation history').inputValue();
 await page.locator('.base-editor > summary').click();
 const originalBase = await page.getByLabel('Base prompt instructions').inputValue();
 await page.getByLabel('Base prompt instructions').fill(originalBase + '\nBROWSER DRAFT ISOLATION MARKER');
 await expect(page.getByText('Draft changes pending', { exact: true })).toBeVisible();
 await openPrompt();
 await expect(page.getByTestId('compiled-prompt')).toContainText('BROWSER DRAFT ISOLATION MARKER');
 await page.evaluate(()=>Object.defineProperty(navigator.clipboard,'writeText',{configurable:true,value:async()=>{throw new Error('Automated permission rejection');}}));
 await page.getByRole('button',{name:'Copy',exact:true}).click();
 await expect(page.getByRole('dialog').getByText('Clipboard access is unavailable. Select the prompt text to copy it.')).toBeVisible();
 await page.getByRole('tab', { name: 'Active session', exact: true }).click();
 await expect(page.getByTestId('compiled-prompt')).not.toContainText('BROWSER DRAFT ISOLATION MARKER');
 await page.getByRole('tab', { name: 'Draft preview', exact: true }).click();
 await page.keyboard.press('Escape');
 await expect(page.getByRole('dialog')).not.toBeVisible();
 await expect(page.getByRole('button', {name:'View Prompt'})).toBeFocused();
 checks++;

 await page.getByRole('button', { name: 'Add module', exact: true }).click();
 const custom = page.locator('.module-card').last();
 await custom.locator(':scope > details > summary').click();
 await custom.getByLabel('Module name', { exact: true }).fill('Browser custom dimension');
 await custom.getByText('Advanced', {exact:true}).click();
 await custom.getByLabel('High label', { exact: true }).fill('Concise');
 await custom.getByRole('group',{name:'Concise',exact:true}).getByRole('textbox',{name:'Prompt',exact:true}).fill('Use a short numbered list when providing multiple steps.');
 await custom.getByRole('checkbox', { name: 'Enable Browser custom dimension', exact: true }).check();
 await expect(custom.getByLabel('Behavioral definition')).toHaveCount(0);
 await expect(custom.getByLabel('Evidence limitations')).toHaveCount(0);
 await expect(page.getByRole('button',{name:/Move .* (up|down)/i})).toHaveCount(0);
 await expect(custom.locator('.module-actions > button')).toHaveText('Remove module');
 await openPrompt();
 await expect(page.getByTestId('compiled-prompt')).toContainText('Use a short numbered list');
 await expect(page.getByTestId('compiled-prompt')).toContainText('Selected condition: Concise');
 await closePrompt();
 checks++;

 await menu();
 await page.getByLabel('Configuration name', { exact: true }).fill('Original saved configuration');
 await page.getByRole('button', { name: 'Save configuration', exact: true }).click();
 await expect(page.getByLabel('Saved configurations')).toBeVisible();
 const savedId = await page.getByLabel('Saved configurations').locator('option').nth(1).getAttribute('value');
 await page.getByLabel('Saved configurations').selectOption(savedId);
 await page.getByLabel('Configuration name', { exact: true }).fill('Edited working draft');
 const downloadEvent = page.waitForEvent('download');
 await page.getByRole('button', { name: 'Export all data', exact: true }).click();
 const download = await downloadEvent;
 const exportPath = path.join(output, 'browser-test-export.json');
 await download.saveAs(exportPath);
 const bundle = JSON.parse(await readFile(exportPath, 'utf8'));
 expect(bundle.configurations.some(c => c.name === 'Original saved configuration')).toBe(true);
 expect(bundle.configurations.some(c => c.name === 'Edited working draft')).toBe(true);
 expect(bundle.conversations).toHaveLength(1);
 expect(bundle.conversations[0].compilation.prompt).not.toContain('BROWSER DRAFT ISOLATION MARKER');
 expect(bundle.conversations[0].configuration.modules[0].evidence.localVerification).toBe('verified');
 Object.assign(bundle.configurations[0].modules[0].evidence.sources[0], { authors: null, year: null, url: null, doi: null, excerpt: null });
 bundle.configurations[0].modules[0].options[0].runtime = null;
 bundle.configurations[0].modules.find(module => module.kind === 'runtime').options[0].promptText = null;
 await writeFile(exportPath, JSON.stringify(bundle));
 await page.getByLabel('Import JSON export').setInputFiles(exportPath);
 await expect(page.getByText(/Imported .* configurations and 1 conversations/)).toBeVisible();
 expect(await page.getByLabel('Conversation history').locator('option').count()).toBe(3);
 await menu();
 const importedDraftId = await page.getByLabel('Saved configurations').locator('option').filter({ hasText: 'Edited working draft' }).first().getAttribute('value');
 await page.getByLabel('Saved configurations').selectOption(importedDraftId);
 await page.reload();
 await expect(page.getByRole('heading',{name:'Conversation',exact:true})).toBeVisible();
 expect(await page.getByLabel('Conversation history').locator('option').count()).toBe(3);
 expect(await page.getByLabel('Conversation history').inputValue()).toBe(initial);
 expect(liveChatAttempts).toBe(0);
 checks++;

 const beforeDefaults = await page.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')));
 await menu();
 await page.getByRole('button',{name:'Load updated defaults',exact:true}).click();
 await expect(page.getByText(/Updated defaults loaded/)).toBeVisible();
 const afterDefaults = await page.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')));
 expect(afterDefaults.conversations).toEqual(beforeDefaults.conversations);
 expect(afterDefaults.configurations).toHaveLength(beforeDefaults.configurations.length+1);
 expect(afterDefaults.configurations.at(-1).basePrompt).toBe(beforeDefaults.draft.basePrompt);
 expect(afterDefaults.draft.scenario.id).toBe('flight-cancellation');
 expect(afterDefaults.draft.modules.some(m=>m.name==='Browser custom dimension')).toBe(false);
 expect(afterDefaults.configurations.at(-1).modules.some(m=>m.name==='Browser custom dimension')).toBe(true);
 checks++;

 await menu();
 await page.getByRole('button', { name: 'Chat-only view', exact: true }).click();
 await expect(page.getByRole('heading', { name: 'Module stack', exact: true })).not.toBeVisible();
 await openPrompt();
 await expect(page.getByTestId('compiled-prompt')).toBeVisible();
 // Native modal keeps keyboard focus inside and restores its trigger.
 await page.getByRole('button',{name:'Close Prompt inspector'}).focus();
 await page.keyboard.press('Shift+Tab');
 expect(await page.evaluate(()=>document.querySelector('dialog').contains(document.activeElement))).toBe(true);
 await page.keyboard.press('Escape');
 await expect(page.getByRole('button',{name:'View Prompt'})).toBeFocused();
 await menu();
 await page.getByRole('button', { name: 'Show workspace', exact: true }).click();
 await page.setViewportSize({ width: 390, height: 844 });
 const navigation = page.getByRole('navigation', { name: 'Workspace panels' });
 await expect(navigation).toBeVisible();
 await expect(page.getByRole('heading',{name:'Conversation',exact:true})).toBeVisible();
 await page.screenshot({ path: path.join(output, 'workspace-mobile-chat.png'), fullPage: true });
 await navigation.getByRole('button', { name: 'Draft modules', exact: true }).click();
 await expect(page.getByRole('heading', { name: 'Module stack', exact: true })).toBeVisible();
 expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
 await page.screenshot({ path: path.join(output, 'workspace-mobile.png'), fullPage: true });
 await openPrompt();
 await expect(page.getByRole('heading',{name:'Compiled prompt',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>document.querySelector('dialog').getBoundingClientRect().width<=window.innerWidth)).toBe(true);
 await closePrompt();
 expect(pageErrors).toEqual([]);
 checks++;
 await context.close();

  // These network fixtures exist only inside this automated test, never in product code.
  const simulated = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
  const chatPage = await simulated.newPage();
  await chatPage.route('**/api/health', route => route.fulfill({ json: { status: 'ok', configured: true, apiKeyPresent: true, requestedModel: 'automated-test-model', providerVerified: false } }));
  let mode = 'failure';
  let mockedCalls = 0;
  await chatPage.route('**/api/chat', async route => {
    mockedCalls++;
    const body = route.request().postDataJSON();
    if (mode === 'failure') return route.fulfill({ status: 502, json: { detail: 'Automated test provider failure. Retry manually.' } });
    if (mode === 'late') await new Promise(resolve => setTimeout(resolve, 600));
    try {
      await route.fulfill({ json: {
        text: mode === 'late' ? 'AUTOMATED LATE FIXTURE' : 'AUTOMATED TEST FIXTURE <img src=x onerror=alert(1)>',
        actualModel: 'automated-test-model-version',
        fingerprint: body.fingerprint, modelLatencyMs: 12, sessionId: body.sessionId, requestId: body.requestId
      } });
    } catch { /* A cancelled browser request may already be disposed. */ }
  });
  await chatPage.goto(url);
  await expect(chatPage.getByRole('article',{name:'Self-reference',exact:true})).toBeVisible();
  await chatPage.getByRole('checkbox', { name: 'Enable Response speed', exact: true }).check();
  await chatPage.getByRole('button', { name: 'New conversation', exact: true }).click();
  await expect(chatPage.getByText('Draft matches session', { exact: true })).toBeVisible();
  await chatPage.getByLabel('Customer message', { exact: true }).fill('AUTOMATED USER TURN');
  await chatPage.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(chatPage.getByText('Automated test provider failure. Retry manually.', { exact: true })).toBeVisible();
  mode = 'success';
  await chatPage.getByRole('button', { name: 'Retry turn', exact: true }).click();
  await expect(chatPage.getByText(/Waiting for a complete reply/)).toBeVisible();
  await chatPage.waitForTimeout(300);
  await expect(chatPage.getByText('AUTOMATED TEST FIXTURE <img src=x onerror=alert(1)>', { exact: true })).not.toBeVisible();
  await expect(chatPage.getByText('AUTOMATED TEST FIXTURE <img src=x onerror=alert(1)>', { exact: true })).toBeVisible({ timeout: 6000 });
  expect(await chatPage.getByText('AUTOMATED USER TURN', { exact: true }).count()).toBe(1);
  expect(await chatPage.locator('.chat-message img').count()).toBe(0);
  expect(mockedCalls).toBe(2);
  const stored = await chatPage.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')));
  expect(stored).toBeTruthy();
  const reply = stored.conversations[0].messages.find(message => message.role === 'assistant');
  expect(reply.timing.actualVisibleLatencyMs).toBeGreaterThanOrEqual(2000);
  await chatPage.screenshot({path:path.join(output,'workspace-chat-fixture.png'),fullPage:true});
  await chatPage.setViewportSize({width:390,height:667});
  await chatPage.getByText('Session details',{exact:true}).click();
  const sendBounds=await chatPage.getByRole('button',{name:'Send message'}).boundingBox();
  expect(sendBounds.y+sendBounds.height).toBeLessThanOrEqual(667);
  const messageBounds=await chatPage.locator('.chat-messages').boundingBox();
  expect(messageBounds.height).toBeGreaterThan(50);
  await chatPage.getByText('Session details',{exact:true}).click();
  await chatPage.screenshot({path:path.join(output,'workspace-phone-chat.png'),fullPage:true});
  await chatPage.setViewportSize({width:1600,height:1000});

  await expect(chatPage.getByText('Actual model:',{exact:false})).not.toBeVisible();
  await chatPage.getByText('Response details',{exact:true}).click();
  await expect(chatPage.getByText('automated-test-model-version',{exact:true})).toBeVisible();
  checks++;

  mode = 'late';
  await chatPage.getByLabel('Customer message', { exact: true }).fill('AUTOMATED CANCELLED TURN');
  await chatPage.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(chatPage.getByText(/Waiting for a complete reply/)).toBeVisible();
  await chatPage.getByRole('button', { name: 'New conversation', exact: true }).click();
  await chatPage.waitForTimeout(2400);
  await expect(chatPage.getByText('AUTOMATED LATE FIXTURE', { exact: true })).not.toBeVisible();
  await expect(chatPage.getByText('Ready for a customer message', { exact: true })).toBeVisible();
  checks++;
  await simulated.close();
  console.log(JSON.stringify({ passed: checks, liveProviderCalls: 0, browser: 'Microsoft Edge (headless)', url, artifacts: output }, null, 2));
} finally {
  await browser.close();
}
