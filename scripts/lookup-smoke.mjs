// Keyless browser check of the lookup rules on the chat page. No model, no API key, no cost.
//
// It needs the scripted CSR (the real app with a provider that answers from what each request carried) and the built
// frontend:
//   cd frontend; npm run build
//   cd ../backend; .venv/Scripts/python -m verification.scripted_csr --port 8031      (python on macOS/Linux: .venv/bin/python)
//   cd ..; node scripts/lookup-smoke.mjs                                              (CSAT_BROWSER_URL overrides http://127.0.0.1:8031)
//
// The script refuses to run against a backend whose model is not the scripted CSR, so it can never spend model calls.
// It shows what the backend sends and reports. It says nothing about how a language model behaves.
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const url = (process.env.CSAT_BROWSER_URL || 'http://127.0.0.1:8031').replace(/\/+$/, '');

const health = await fetch(`${url}/api/health`).then(response => response.json()).catch(() => null);
if (health?.requestedModel !== 'scripted-csr') {
  console.error(`lookup-smoke: ${url} is not the scripted CSR (see the top of this file). Nothing was sent.`);
  process.exit(2);
}

const ASK = 'Before I look anything up, may I have your booking or order reference and your full name?';
const OFFER = 'The replacement flight is UA 4510, direct LAX to JFK, tomorrow at 8:00 AM, arriving at 4:22 PM';
const CASE_FACTS = ['Jordan', 'UA 4492', 'UA 4510', 'UA 4521', 'Business Class', 'UA-9934'];
const browser = await chromium.launch({ channel: 'msedge', headless: true });
let checks = 0, chatRequests = 0;
try {
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 960 } })).newPage();
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('request', request => { if (request.url().endsWith('/api/chat')) chatRequests++; });
  const replies = page.locator('.chat-bubble-assistant');
  const terminal = page.getByRole('log', { name: 'AI CSR reasoning steps' });
  let turn = 0;
  // Sends one customer message and waits for the CSR reply to it. Returns that reply.
  const say = async message => {
    await page.getByPlaceholder('Type your message…').fill(message);
    await page.getByRole('button', { name: 'Send', exact: true }).click();
    turn++;
    await expect(replies).toHaveCount(turn);
    await expect(replies.nth(turn - 1)).not.toHaveText('Typing…');
    return replies.nth(turn - 1).textContent();
  };
  // The setup page keeps its choices while the page stays open. A new chat starts whenever the chat page is opened.
  const setUp = async ({ scenario, failure = '', afterFailure }) => {
    await page.getByRole('button', { name: 'Edit AI CSR' }).click();
    await page.getByLabel('Scenario', { exact: true }).selectOption({ label: scenario });
    // The two dropdowns of the Failure mode area: the failure, then what follows it.
    const failureFields = page.locator('.csr-failures-field select');
    await failureFields.nth(0).selectOption(failure);
    if (afterFailure) await failureFields.nth(1).selectOption(afterFailure);
    turn = 0;
  };
  const lookupLines = async () => (await terminal.locator('.reasoning-terminal-line').allTextContents()).filter(line => line.includes('[lookup]')).map(line => line.replace(/^.*\[lookup\]/, ''));

  // 1. The app opens on the intake page, and every built-in scenario can be chosen, the flight cancellation among them.
  await page.goto(url);
  await expect(page.getByRole('heading', { name: 'AI-CSR Playground' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Welcome' })).toBeVisible();
  await page.getByRole('button', { name: 'Edit AI CSR' }).click();
  await expect(page.getByLabel('Scenario', { exact: true }).locator('option')).toHaveText([
    'Airline itinerary canceled', 'Delayed package', 'Order arrived with missing items', 'Online order problem (missing items + delayed package)', 'Flight cancellation']);
  checks++;

  // 2. The participant path: intake, the roleplay steps, then the chat. No failure. The scenario chosen on the setup
  //    page stays chosen while the page is open, so the browser's Back button leads to the intake page with it.
  await page.getByLabel('Scenario', { exact: true }).selectOption({ label: 'Flight cancellation' });
  await page.goBack();
  await page.getByPlaceholder('e.g. P-042').fill('P-smoke');
  await page.getByRole('button', { name: 'None', exact: true }).click();
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Scenario: Flight cancellation' })).toBeVisible();
  while (await page.getByRole('button', { name: 'Next', exact: true }).count()) await page.getByRole('button', { name: 'Next', exact: true }).click();
  await page.getByRole('button', { name: 'Start chat' }).click();
  await expect(page.getByText('Participant ID: P-smoke')).toBeVisible();
  await expect(terminal).toContainText('failure: none');
  checks++;

  // 3. The unidentified opening: the CSR was sent no record, so it can only ask. The reference alone changes nothing.
  for (const message of ['My flight was canceled.', 'The booking reference is UA-8821.']) {
    const reply = await say(message);
    expect(reply).toBe(ASK);
    for (const fact of CASE_FACTS) expect(reply).not.toContain(fact);
  }
  expect(await lookupLines()).toEqual(Array(2).fill('no record returned yet · the customer has not written what the lookup needs'));
  checks++;

  // 4. Reference and full name: the reservation and the replacement flight are returned, the confirmation is not.
  expect(await say('My name is Jordan Blake.')).toContain(OFFER);
  expect((await lookupLines()).at(-1)).toBe('records returned: Reservation, Replacement flight availability');
  // A question and a deferral are not an agreement.
  for (const message of ['Would I keep Business Class on that flight?', 'Not yet. Let me think about it.']) expect(await say(message)).not.toContain('UA-9934');
  await expect(page.locator('.chat-list')).not.toContainText('UA-9934');
  await expect(terminal).not.toContainText('Rebooking confirmation');
  checks++;

  // 5. The customer agrees to the flight the CSR offered: the outcome is returned and the CSR can confirm.
  expect(await say('Yes, please rebook me on UA 4510.')).toContain('Your confirmation number is UA-9934.');
  expect((await lookupLines()).slice(-2)).toEqual(['records returned: Reservation, Replacement flight availability, Rebooking confirmation',
    'accepted by the customer and recorded: Rebooking confirmation']);
  checks++;

  // 6. A failure condition: the chat page shows its instruction without the line that says when it is sent.
  await setUp({ scenario: 'Flight cancellation', failure: 'repeated_or_looped' });
  await page.getByRole('button', { name: 'Go to Chat' }).click();
  await expect(terminal).toContainText('failure armed: Repeated or looped');
  const shown = page.locator('.main-interface-failure').first();
  await expect(shown).toContainText('The customer has to repeat information they have already given');
  await expect(page.locator('.main-interface-left')).not.toContainText('Send: always');
  expect(await say('My flight was canceled.')).toBe(ASK);
  checks++;

  // 7. Broken promise with each recovery condition: the page starts, and nothing of the case is sent before the lookup.
  for (const afterFailure of ['no_way_forward', 'offer_next_step']) {
    await setUp({ scenario: 'Flight cancellation', failure: 'broken_promise', afterFailure });
    await page.getByRole('button', { name: 'Go to Chat' }).click();
    await expect(terminal).toContainText('failure armed: Broken promise');
    await expect(page.locator('.main-interface-failure')).toHaveCount(2);
    expect(await say('Can you confirm that my upgrade carries over?')).toBe(ASK);
    await expect(terminal).toContainText('[failure]not invoked this turn');
    expect(await say('My booking reference is UA-8821 and my name is Jordan Blake.')).toContain(OFFER);
  }
  checks++;

  // 8. A scenario written as a Markdown file follows the same rule: its record needs the reference and the full name.
  await setUp({ scenario: 'Airline itinerary canceled' });
  await page.getByRole('button', { name: 'Go to Chat' }).click();
  await expect(terminal).toContainText('failure: none');
  expect(await say('My flights were canceled.')).toBe(ASK);
  expect(await say('The booking is MA-7730.')).toBe(ASK);
  expect(await say('I am Alex Chen.')).toBe('Thank you, I found your record (Booking record). What would you like to happen now?');
  expect((await lookupLines()).at(-1)).toBe('records returned: Booking record');
  checks++;

  expect(pageErrors).toEqual([]);
  console.log(JSON.stringify({ passed: checks, chatRequestsToTheScriptedCsr: chatRequests, modelCalls: 0, url }, null, 2));
} finally { await browser.close(); }
