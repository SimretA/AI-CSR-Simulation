// Run against an already-running gated backend and optional Vite frontend.
// No chat request is sent; credentials are supplied only through process env.
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium, expect } = require('../frontend/node_modules/@playwright/test');
const backend = process.env.CSAT_GATED_BACKEND_URL || 'http://127.0.0.1:8138';
const website = process.env.CSAT_GATED_WEB_URL || backend;
const username = process.env.CSAT_DEMO_USERNAME;
const password = process.env.CSAT_DEMO_PASSWORD;
if (!username || !password) throw new Error('Set demo credentials in the process environment.');
for (const route of ['/', '/api/health', '/api/defaults', '/docs', '/openapi.json']) {
  const response = await fetch(backend + route);
  expect(response.status).toBe(401);
}
expect(await (await fetch(backend + '/healthz')).json()).toEqual({status:'ok'});
const headers = { Authorization: 'Basic ' + Buffer.from(username + ':' + password).toString('base64') };
const defaults = await (await fetch(website + '/api/defaults', {headers})).json();
const response = await fetch(website + '/api/compile', {method:'POST', headers:{...headers, 'Content-Type':'application/json', Origin:new URL(website).origin}, body:JSON.stringify(defaults.configuration)});
expect(response.status).toBe(200);
expect((await response.json()).prompt).toContain('Hello, how can I help you today?');
const browser = await chromium.launch({channel:'msedge',headless:true});
try {
  const context = await browser.newContext({httpCredentials:{username,password},viewport:{width:1440,height:960}});
  const page = await context.newPage();
  let chatRequests = 0;
  await page.route('**/api/chat', route => {chatRequests++; return route.abort();});
  await page.goto(website);
  await expect(page.getByRole('heading',{name:'Module stack',exact:true})).toBeVisible();
  await page.getByRole('button',{name:'New conversation',exact:true}).click();
  await expect(page.getByText('Draft matches session',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'View Prompt',exact:true}).click();
  await expect(page.getByTestId('compiled-prompt')).toContainText('Hello, how can I help you today?');
  expect(chatRequests).toBe(0);
  await context.close();
  console.log(JSON.stringify({gatedRoutes:5,healthz:'minimal public status',compile:'passed',browserSession:'passed',liveProviderCalls:0,website}));
} finally { await browser.close(); }
