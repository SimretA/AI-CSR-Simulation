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
 expect(await page.locator('.module-list .module-card').evaluateAll(cards => cards.map(card => card.getAttribute('aria-label')))).toEqual(['Self-reference', 'Competence language', 'Emotional language', 'Small talk', 'Response speed', 'CSR expertise / experience']); // the six built-in modules, in prompt order
 await expect(page.getByRole('heading', { name: 'Compiled prompt', exact: true })).not.toBeVisible();
 await expect(page.getByLabel('Fictional scenario preset')).toHaveCount(0);
 // Scenario: the customer scenario, the CSR case record and the searchable records, an area each. Nothing else is editable there and nothing is collapsed.
 const scenarioArea = page.locator('.scenario-overview'); // labels are matched within the three scenario areas; module text elsewhere repeats some of the words
 await expect(scenarioArea.getByLabel('Scenario name')).toHaveValue('Flight cancellation');
 await expect(scenarioArea.getByLabel('Customer task')).toHaveValue(/^You are Jordan Blake, the customer\./);
 const caseRecord = scenarioArea.getByLabel('Case record (Markdown)');
 await expect(caseRecord).toBeVisible();
 for (const fact of ['Jordan Blake', 'UA-8821', 'UA 4492', 'UA 4521', 'Purchased upgrade: Business Class']) expect(await caseRecord.inputValue()).toContain(fact);
 for (const conclusion of ['UA 4510', 'eligible', 'carry over', 'preserved']) expect(await caseRecord.inputValue()).not.toContain(conclusion); // what a lookup returns and what the policy concludes are not on file
 const searchable = scenarioArea.getByLabel('Searchable records (Markdown)');
 for (const fact of ['UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM', 'Business Class on UA 4510: seats available', 'UA-9934']) expect(await searchable.inputValue()).toContain(fact);
 await expect(scenarioArea.getByLabel('Preferences and private constraints')).toHaveValue(/Arrival constraint: flexible\. Arriving in New York tomorrow still works\./);
 expect(await page.locator('.scenario-overview h3').allTextContents()).toEqual(['1Customer Scenario', '2CSR Case Record', '3Searchable Records']);
 expect(await page.locator('.scenario-overview').locator('input:visible, textarea:visible').count()).toBe(5);
 expect(await scenarioArea.locator('input, textarea').count()).toBe(5);
 await expect(scenarioArea.locator('details')).toHaveCount(0);
 for (const removed of ['Resolution criteria', 'Scenario-specific rules', 'Information the customer may need to supply', 'Available actions and alternatives']) await expect(scenarioArea.getByLabel(removed)).toHaveCount(0);
 // No advanced entry point anywhere in the configuration panel, and a default draft carries no setting without a control.
 expect(await page.locator('.stack-panel summary').evaluateAll(nodes => [...new Set(nodes.map(node => node.textContent))])).toEqual(['Preview', 'Instructions', 'Delay']);
 for (const removed of [/Advanced/, /Base prompt/, /Add built-in/, /Restore defaults/, /Definitions and sources/, /Module name/, /Remove/]) await expect(page.locator('.stack-panel').getByText(removed)).toHaveCount(0);
 // Six areas. Add module is the last element of the behavioral modules, after every card; CSR expertise is the sixth card. Failures follows as its own area, set to None.
 await expect(page.locator('.stack-layer')).toHaveCount(6);
 expect(await page.locator('.stack-layer').nth(4).evaluate(layer => layer.lastElementChild.textContent)).toBe('+ Add module');
 await expect(page.getByLabel('Condition for Failure', { exact: true })).toHaveValue('');
 await expect(page.getByLabel('Condition for After the failure', { exact: true })).toBeDisabled(); // available only with Broken promise
 await expect(page.locator('.module-list').getByRole('checkbox', { name: 'Enable CSR expertise / experience', exact: true })).not.toBeChecked();
 expect(await page.locator('.stack-panel input[type=checkbox]:checked').count()).toBe(0); // a default draft has every module off
 await expect(page.getByRole('status', { name: 'Settings not shown on this screen' })).toHaveCount(0);
 await expect(page.getByLabel('Configuration name')).not.toBeVisible();
 for (const card of await page.locator('.module-list .module-card').all()) {
  await expect(card.getByLabel('Behavioral definition', {exact:true})).toHaveCount(0);
  await expect(card.locator('details')).toHaveCount(1);
  await expect(card.locator(':scope > select')).toBeVisible();
 }
 const stackBox = await page.locator('.stack-panel').boundingBox();
 const chatBox = await page.locator('.chat-panel').boundingBox();
 expect(chatBox.width).toBeGreaterThan(stackBox.width * 2);
 await page.screenshot({ path: path.join(output, 'workspace-desktop.png'), fullPage: true });
 checks++;

 // CSR policy: one shared Markdown document between the scenario records and the behavioral modules.
 expect(await page.locator('.stack-scroll h3').allTextContents()).toEqual(['1Customer Scenario', '2CSR Case Record', '3Searchable Records', '4CSR Policy', '5Behavioral Modules', '6Failures']);
 expect(await page.locator('.module-list .module-card').count()).toBe(6);
 const policy = page.getByLabel('CSR policy (Markdown)');
 await expect(policy).toBeVisible();
 await expect(page.locator('.policy-editor').getByText('One Markdown document, identical in every condition.')).toBeVisible();
 expect(await page.locator('.layer-heading > span:last-child').allTextContents()).toEqual(['What does the customer want?', 'What is already on file?', 'What can the agent look up?', 'What rules must the agent follow?', 'How does the agent communicate?', 'What goes wrong, and what follows?']);
 await expect(page.locator('.policy-editor input[type=checkbox], .policy-editor select')).toHaveCount(0);
 const defaultPolicy = await policy.inputValue();
 for (const heading of ['## General Rules', '## Booking / Modifications', '## Upgrades', '## Refunds / Compensation', '## Escalation']) expect(defaultPolicy).toContain(heading);
 await expect(page.getByRole('button', { name: 'Reset to default policy' })).toBeDisabled();
 await policy.fill(defaultPolicy + '\n\n## Browser check\n\n- BROWSER POLICY MARKER');
 await openPrompt();
 await expect(page.getByTestId('compiled-prompt')).toContainText('BROWSER POLICY MARKER');
 expect(await page.locator('[data-testid=compiled-prompt] h3').evaluateAll(hs => hs.map(h => h.textContent.replace(/^\d+/, '')))).toEqual(['Role and Instruction Priority', 'CSR Case Record: Flight cancellation', 'Searchable Records', 'CSR Policy']); // the prompt names its sections as the screen does, in the same order
 await closePrompt();
 await page.reload();
 await expect(policy).toHaveValue(defaultPolicy + '\n\n## Browser check\n\n- BROWSER POLICY MARKER'); // saved with the draft
 await page.locator('.policy-preview > summary').click();
 await expect(page.locator('.markdown-preview').getByRole('heading', { name: 'Browser check' })).toBeVisible();
 await page.locator('.policy-editor').screenshot({ path: path.join(output, 'policy-editor.png') });
 await page.locator('.policy-preview > summary').click();
 await page.getByRole('button', { name: 'Reset to default policy' }).click();
 await expect(policy).toHaveValue(defaultPolicy);
 await page.getByRole('button', { name: 'Undo reset' }).click();
 await expect(policy).toHaveValue(/BROWSER POLICY MARKER/);
 await page.getByRole('button', { name: 'Reset to default policy' }).click();
 await expect(policy).toHaveValue(defaultPolicy);
 // Scenario edits: the case record and the searchable records reach the CSR prompt; the customer task, the customer's private constraints and the resolution criteria never do.
 const defaultRecord = await caseRecord.inputValue();
 await caseRecord.fill(defaultRecord + '\n\n## Browser check\n\n- BROWSER CASE RECORD MARKER');
 await searchable.fill((await searchable.inputValue()) + '\n\n## Browser check\n\n- BROWSER SEARCHABLE RECORD MARKER');
 await scenarioArea.getByLabel('Customer task').fill('BROWSER CUSTOMER TASK MARKER');
 // The private constraints are shown to the customer only; resolution criteria have no field. Both stay in the configuration and out of the prompt.
 const shipped = (await (await page.request.get(url + '/api/defaults')).json()).configuration.scenario;
 expect(shipped.privateCustomerBackground.length).toBeGreaterThan(50); expect(shipped.researcherChecklist.length).toBeGreaterThan(50);
 await openPrompt();
 const scenarioSection = page.locator('[data-testid=compiled-prompt]');
 await expect(scenarioSection).toContainText('BROWSER CASE RECORD MARKER');
 await expect(scenarioSection).toContainText('BROWSER SEARCHABLE RECORD MARKER');
 for (const hidden of ['BROWSER CUSTOMER TASK MARKER', shipped.privateCustomerBackground, shipped.researcherChecklist, 'client pitch', 'Arrival constraint', 'tomorrow still works', 'Researcher-only reference']) await expect(scenarioSection).not.toContainText(hidden);
 await closePrompt();
 await expect(page.locator('.chat-panel')).toContainText('BROWSER CUSTOMER TASK MARKER'); // the customer still sees their task
 await page.reload();
 await expect(caseRecord).toHaveValue(/BROWSER CASE RECORD MARKER/); // saved with the draft
 const draftScenario = await page.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')).draft.scenario);
 expect(draftScenario.privateCustomerBackground).toBe(shipped.privateCustomerBackground); expect(draftScenario.researcherChecklist).toBe(shipped.researcherChecklist); // carried through edits untouched
 await expect(page.getByRole('article', { name: 'CSR expertise / experience', exact: true })).toHaveCount(1);
 expect(await page.evaluate(() => JSON.parse(localStorage.getItem('csat-prompt-stack:v1')).draft.modules.find(module => module.id === 'csr-expertise').enabled)).toBe(false); // off until a researcher switches it on
 checks++;

 await page.getByRole('button', { name: 'New conversation', exact: true }).click();
 await expect(page.getByText('Draft matches session', { exact: true })).toBeVisible();
 const initial = await page.getByLabel('Conversation history').inputValue();
 await caseRecord.fill((await caseRecord.inputValue()) + '\n- BROWSER DRAFT ISOLATION MARKER');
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

 // A behavioral module: switch, condition, position and the instruction text of each condition. No structural editing.
 const smallTalk = page.getByRole('article', { name: 'Small talk', exact: true });
 await smallTalk.locator(':scope > details > summary').click();
 await smallTalk.getByRole('group',{name:'High',exact:true}).getByRole('textbox',{name:'Prompt',exact:true}).fill('Use a short numbered list when providing multiple steps.');
 await smallTalk.getByRole('checkbox', { name: 'Enable Small talk', exact: true }).check();
 await expect(smallTalk.getByRole('button')).toHaveCount(2); // the two reorder arrows only
 await smallTalk.getByRole('button',{name:'Move Small talk up',exact:true}).click();
 await expect(page.getByRole('status', { name: 'Settings not shown on this screen' })).toHaveCount(0); // everything changed here has a control
 await openPrompt();
 await expect(page.getByTestId('compiled-prompt')).toContainText('Use a short numbered list');
 await expect(page.getByTestId('compiled-prompt')).toContainText('Selected condition: High');
 await closePrompt();
 checks++;

 // CSR expertise: an ordinary built-in card. High or Low is chosen independently of Competence language, and its arrows change the compiled prompt order.
 const expertise = page.getByRole('article', { name: 'CSR expertise / experience', exact: true });
 const promptText = async () => { await openPrompt(); const text = await page.getByTestId('compiled-prompt').innerText(); await closePrompt(); return text; };
 await expect(expertise.getByRole('button')).toHaveCount(2); // the two reorder arrows, as on every built-in card
 await expect(expertise.locator('summary')).toHaveText(['Instructions']);
 await expect(expertise.getByRole('button', { name: 'Move CSR expertise / experience down', exact: true })).toBeDisabled(); // sixth and last by default
 const withoutExpertise = await promptText();
 expect(withoutExpertise).not.toContain('CSR expertise / experience');
 await expertise.getByRole('checkbox', { name: 'Enable CSR expertise / experience', exact: true }).check();
 await expertise.getByRole('combobox').selectOption('low');
 await page.getByRole('checkbox', { name: 'Enable Competence language', exact: true }).check();
 let compiledText = await promptText();
 for (const present of ['Module: CSR expertise / experience', 'Low expertise (new, inexperienced CSR)', 'Module: Competence language', 'Selected condition: High']) expect(compiledText).toContain(present);
 expect(compiledText).not.toContain('High expertise (experienced CSR)');
 expect(compiledText.indexOf('Module: Competence language')).toBeLessThan(compiledText.indexOf('Module: CSR expertise / experience')); // default order: expertise last
 for (let step = 0; step < 4; step++) await expertise.getByRole('button', { name: 'Move CSR expertise / experience up', exact: true }).click();
 expect(await page.locator('.module-list .module-card').evaluateAll(cards => cards.map(card => card.getAttribute('aria-label')))).toEqual(['Self-reference', 'CSR expertise / experience', 'Competence language', 'Small talk', 'Emotional language', 'Response speed']);
 compiledText = await promptText();
 expect(compiledText.indexOf('Module: CSR expertise / experience')).toBeLessThan(compiledText.indexOf('Module: Competence language')); // the prompt follows the cards
 expect(compiledText.indexOf('Module: CSR expertise / experience')).toBeGreaterThan(compiledText.indexOf('=== Behavioral Instructions ==='));
 await expertise.getByRole('combobox').selectOption('high');
 compiledText = await promptText();
 expect(compiledText).toContain('High expertise (experienced CSR)'); expect(compiledText).not.toContain('Low expertise (new, inexperienced CSR)');
 await expertise.getByRole('combobox').selectOption('low');
 await page.getByRole('checkbox', { name: 'Enable Competence language', exact: true }).uncheck();
 // Add module: a custom module starts switched off with its fields open; the researcher names it and writes its conditions.
 await page.getByRole('button', { name: 'Add module', exact: true }).click();
 const custom = page.locator('.module-list .module-card').last();
 await expect(custom.getByLabel('Module name', { exact: true })).toBeVisible();
 await expect(custom.getByRole('checkbox')).not.toBeChecked();
 await custom.getByLabel('Module name', { exact: true }).fill('Browser custom module');
 await custom.getByLabel(/^Behavioral definition/).fill('BROWSER CUSTOM DEFINITION MARKER');
 await custom.getByRole('group', { name: 'High', exact: true }).getByLabel('Condition name', { exact: true }).fill('Formal');
 await custom.getByRole('group', { name: 'Formal', exact: true }).getByRole('textbox', { name: 'Prompt', exact: true }).fill('BROWSER CUSTOM FORMAL MARKER');
 await custom.getByRole('button', { name: 'Add condition', exact: true }).click();
 await custom.getByRole('group', { name: 'New condition', exact: true }).getByRole('textbox', { name: 'Prompt', exact: true }).fill('BROWSER CUSTOM THIRD MARKER');
 expect(await promptText()).not.toContain('BROWSER CUSTOM'); // written but still switched off: nothing reaches the prompt
 await page.getByRole('checkbox', { name: 'Enable Browser custom module', exact: true }).check();
 compiledText = await promptText();
 for (const present of ['Module: Browser custom module', 'BROWSER CUSTOM DEFINITION MARKER', 'Selected condition: Formal', 'BROWSER CUSTOM FORMAL MARKER', 'Low expertise (new, inexperienced CSR)']) expect(compiledText).toContain(present);
 expect(compiledText).not.toContain('BROWSER CUSTOM THIRD MARKER');
 expect(await page.locator('.module-list .module-card').count()).toBe(7);
 expect(await page.locator('.stack-layer').nth(4).evaluate(layer => layer.lastElementChild.textContent)).toBe('+ Add module'); // still below the new card
 for (const builtin of await page.locator('.module-list .module-card').all()) if (await builtin.getAttribute('aria-label') !== 'Browser custom module') await expect(builtin.getByText(/Module name|Remove|Add condition/)).toHaveCount(0);
 await expect(page.getByRole('status', { name: 'Settings not shown on this screen' })).toHaveCount(0); // both have controls, so neither is an unseen setting
 await page.locator('.stack-panel').screenshot({ path: path.join(output, 'expertise-and-custom-module.png') });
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
 for (const name of ['Original saved configuration', 'Edited working draft']) { // the custom module and the expertise condition are saved, loaded and exported with the configuration
  const modules = bundle.configurations.find(c => c.name === name).modules;
  expect(modules.find(module => module.name === 'Browser custom module')).toMatchObject({ enabled: true, kind: 'prompt' });
  expect(modules.find(module => module.name === 'Browser custom module').options.map(option => option.label)).toEqual(['Formal', 'Low', 'New condition']);
  expect(modules.find(module => module.id === 'csr-expertise')).toMatchObject({ enabled: true, selectedOption: 'low', order: 1 }); // its new position is saved and exported
 }
 expect(bundle.conversations[0].configuration.modules.every(module => !module.enabled)).toBe(true); // the conversation frozen earlier is unaffected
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
 // The imported configuration is the draft after a reload: its custom module is still there and still editable.
 const reloadedCustom = page.getByRole('article', { name: 'Browser custom module', exact: true });
 await expect(reloadedCustom.getByRole('checkbox')).toBeChecked();
 await reloadedCustom.locator(':scope > details > summary').click();
 await expect(reloadedCustom.getByRole('group', { name: 'Formal', exact: true }).getByRole('textbox', { name: 'Prompt', exact: true })).toHaveValue('BROWSER CUSTOM FORMAL MARKER');
 await expect(page.getByRole('article', { name: 'CSR expertise / experience', exact: true }).getByRole('combobox')).toHaveValue('low');
 expect(await page.locator('.module-list .module-card').evaluateAll(cards => cards.map(card => card.getAttribute('aria-label')))).toEqual(['Self-reference', 'CSR expertise / experience', 'Competence language', 'Small talk', 'Emotional language', 'Response speed', 'Browser custom module']); // the imported order, expertise second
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
 const smallTalkHigh = configuration => configuration.modules.find(module => module.id === 'small-talk').options[0].promptText;
 expect(smallTalkHigh(afterDefaults.draft)).not.toContain('numbered list');
 expect(smallTalkHigh(afterDefaults.configurations.at(-1))).toContain('numbered list');
 expect(afterDefaults.draft.modules.map(module => module.id)).toEqual(['self-reference', 'problem-solving-competence', 'emotional-language', 'small-talk', 'response-speed', 'csr-expertise']);
 expect(afterDefaults.draft.modules.every(module => !module.enabled)).toBe(true); // the defaults carry no custom module and no active condition
 expect(afterDefaults.configurations.at(-1).modules.some(module => module.name === 'Browser custom module')).toBe(true); // the replaced draft keeps its custom module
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

  // Failures: None by default. Each scripted failure is selected in the normal UI, previewed by the real backend compiler, frozen into
  // a new conversation and sent with the chat request. What follows the failure can be chosen only with Broken promise, in both of
  // its variants. The chat request itself is intercepted.
  const failureContext = await browser.newContext({ viewport: { width: 1440, height: 1100 } });
  const failurePage = await failureContext.newPage();
  await failurePage.route('**/api/health', route => route.fulfill({ json: { status: 'ok', configured: true, apiKeyPresent: true, requestedModel: 'automated-test-model', providerVerified: false } }));
  const sent = [];
  await failurePage.route('**/api/chat', async route => {
    const body = route.request().postDataJSON();
    sent.push(body);
    await route.fulfill({ json: { text: 'AUTOMATED FAILURE FIXTURE', actualModel: 'automated-test-model-version', fingerprint: body.fingerprint, modelLatencyMs: 5, sessionId: body.sessionId, requestId: body.requestId } });
  });
  await failurePage.goto(url);
  const failureArea = failurePage.locator('.stack-layer').last();
  await expect(failureArea.getByRole('heading', { name: 'Failures' })).toBeVisible();
  const failureChoice = failurePage.getByLabel('Condition for Failure', { exact: true });
  const recoveryChoice = failurePage.getByLabel('Condition for After the failure', { exact: true });
  expect(await failureChoice.locator('option').evaluateAll(options => options.map(option => [option.value, option.textContent]))).toEqual([['', 'None'], ['wrong_information', 'Wrong information'], ['repeated_or_looped', 'Repeated or looped'], ['broken_promise', 'Broken promise']]);
  await expect(failureChoice).toHaveValue('');
  await expect(failureArea.getByRole('checkbox')).toHaveCount(0);
  await expect(failureArea).toContainText('After the failure is the recovery comparison for Wrong information or Repeated or looped or Broken promise');
  const recoveryUnavailable = async () => { await expect(recoveryChoice).toBeDisabled(); expect(await recoveryChoice.locator('option').allTextContents()).toEqual(['Only with Wrong information or Repeated or looped or Broken promise']); };
  await recoveryUnavailable();
  const compiledNow = async tab => {
    await failurePage.getByRole('button', { name: 'View Prompt', exact: true }).click();
    if (tab) await failurePage.getByRole('tab', { name: tab, exact: true }).click();
    const headings = await failurePage.locator('[data-testid=compiled-prompt] h3').evaluateAll(hs => hs.map(h => h.textContent.replace(/^\d+/, '')));
    const text = await failurePage.getByTestId('compiled-prompt').innerText();
    await failurePage.getByRole('button', { name: 'Close Prompt inspector' }).click();
    return { headings, text };
  };
  const sharedSections = ['Role and Instruction Priority', 'CSR Case Record: Flight cancellation', 'Searchable Records', 'CSR Policy'];
  const failureLabels = { wrong_information: 'Wrong information', repeated_or_looped: 'Repeated or looped', broken_promise: 'Broken promise', no_way_forward: 'No way forward', offer_next_step: 'Offer a next step' };
  const failureConditions = [[null, null], ['wrong_information', 'no_way_forward'], ['repeated_or_looped', 'offer_next_step'], ['broken_promise', 'no_way_forward'], ['broken_promise', 'offer_next_step']];
  for (const [failure, recovery] of failureConditions) {
    await failureChoice.selectOption(failure ?? '');
    if (recovery) { await expect(recoveryChoice).toBeEnabled(); await recoveryChoice.selectOption(recovery); } else await recoveryUnavailable();
    const expected = failure ? [...sharedSections, 'Failures', 'Failure: ' + failureLabels[failure], ...(recovery ? ['After the failure: ' + failureLabels[recovery]] : [])] : sharedSections;
    await expect.poll(async () => (await compiledNow()).headings).toEqual(expected);
    await failurePage.getByRole('button', { name: 'New conversation', exact: true }).click();
    await expect(failurePage.getByText('Draft matches session', { exact: true })).toBeVisible();
    await failurePage.getByLabel('Customer message', { exact: true }).fill('My flight was canceled.');
    await failurePage.getByRole('button', { name: 'Send message', exact: true }).click();
    await expect(failurePage.locator('.chat-message.assistant')).toHaveCount(1);
    const body = sent.at(-1);
    expect([body.configuration.failure.enabled, body.configuration.failureRecovery.enabled]).toEqual([Boolean(failure), Boolean(recovery)]);
    if (failure) expect(body.configuration.failure.selectedOption).toBe(failure);
    if (recovery) expect(body.configuration.failureRecovery.selectedOption).toBe(recovery);
    // The selection never alters the case record, the searchable records, the policy or the role preamble that are sent.
    const fixed = request => JSON.stringify([request.configuration.scenario, request.configuration.policyText, request.configuration.basePrompt, request.configuration.modules]);
    expect(fixed(body)).toBe(fixed(sent[0]));
    const frozen = await compiledNow('Active session');
    expect(frozen.headings).toEqual(expected);
    if (failure) expect(frozen.text).toContain('Selected condition: ' + failureLabels[failure]);
    else for (const absent of ['research study', 'Selected condition', 'Failure']) expect(frozen.text).not.toContain(absent);
    // The researcher sees the condition by name; the transcript carries no condition name.
    await expect(failurePage.locator('.condition-chips')).toContainText(failure ? 'Failure: ' + failureLabels[failure] : 'All behavioral modules disabled');
    if (recovery) await expect(failurePage.locator('.condition-chips')).toContainText('After the failure: ' + failureLabels[recovery]);
    else await expect(failurePage.locator('.condition-chips')).not.toContainText('After the failure');
    await expect(failurePage.locator('.chat-messages')).not.toContainText(/Wrong information|Repeated or looped|Broken promise|No way forward|Offer a next step|Failure:/);
  }
  expect(sent).toHaveLength(failureConditions.length);
  expect(new Set(sent.map(body => body.fingerprint)).size).toBe(failureConditions.length); // five conditions, five frozen configurations
  await failureArea.scrollIntoViewIfNeeded();
  await failurePage.screenshot({ path: path.join(output, 'failures-broken-promise-next-step.png'), fullPage: true });
  await failureChoice.selectOption('');
  await recoveryUnavailable();
  await expect.poll(async () => (await compiledNow()).headings).toEqual(sharedSections);
  checks++;
  await failureContext.close();
  console.log(JSON.stringify({ passed: checks, liveProviderCalls: 0, browser: 'Microsoft Edge (headless)', url, artifacts: output }, null, 2));
} finally {
  await browser.close();
}
