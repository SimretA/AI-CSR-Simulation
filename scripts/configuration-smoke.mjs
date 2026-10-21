import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const require=createRequire(import.meta.url);
const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const url=process.env.CSAT_BROWSER_URL||'http://127.0.0.1:5180';
const browser=await chromium.launch({channel:'msedge',headless:true});
let calls=0, checks=0;
try {
 const context=await browser.newContext({viewport:{width:1440,height:960}});
 const page=await context.newPage();
 const errors=[];page.on('pageerror',error=>errors.push(error.message));
 await page.route('**/api/chat',route=>{calls++;return route.abort();});
 let mode='missing-model';
 const full={status:'ok',apiKeyPresent:true,configured:true,requestedModel:'automated-test-model',providerVerified:false};
 await page.route('**/api/health',route=>{
  if(mode==='unreachable')return route.abort();
  if(mode==='proxy-error')return route.fulfill({status:500,contentType:'text/plain',body:''});
  if(mode==='http-error')return route.fulfill({status:500,json:{detail:'Automated health request failure.'}});
  const health=mode==='missing-model'?{...full,configured:false,requestedModel:null}:mode==='missing-key'?{...full,configured:false,apiKeyPresent:false}:full;
  return route.fulfill({json:health});
 });
 await page.goto(url);
 await expect(page.getByRole('heading',{name:'Conversation',exact:true})).toBeVisible();
 await page.screenshot({path:path.join(root,'.run/config-review/monochrome-desktop.png'),fullPage:true});
 await page.getByRole('button',{name:'Check configuration status'}).click();
 const dialog=page.getByRole('dialog',{name:'Configuration',exact:true});
 const status=name=>dialog.locator('.configuration-status > div').filter({has:page.locator('dt',{hasText:new RegExp('^'+name+'$')})}).locator('dd');
 await expect(status('API key')).toHaveText('Present');
 await expect(status('Model')).toHaveText('Missing');
 await expect(status('Backend')).toHaveText('Reachable');
 await expect(status('Live authentication')).toHaveText('Not tested');
 await expect(dialog.getByText('Set OPENAI_MODEL in backend/.env, restart the backend, then recheck.')).toBeVisible();
 expect((await dialog.boundingBox()).height).toBeLessThan(500);
 await page.screenshot({path:path.join(root,'.run/config-review/missing-model-dialog.png'),fullPage:true});
 checks++;

 mode='missing-key';
 await dialog.getByRole('button',{name:'Recheck'}).click();
 await expect(status('API key')).toHaveText('Missing');
 await expect(status('Model')).toHaveText('automated-test-model');
 await expect(dialog.getByText('Set OPENAI_API_KEY in backend/.env, restart the backend, then recheck.')).toBeVisible();
 await expect(dialog.getByRole('button',{name:'Start a new conversation.'})).not.toBeVisible();
 checks++;

 mode='unreachable';
 await dialog.getByRole('button',{name:'Recheck'}).click();
 await expect(status('Backend')).toHaveText('Unreachable');
 await expect(status('API key')).toHaveText('Unknown');
 await expect(dialog.getByRole('alert')).toContainText('The local API is unreachable');
 mode='proxy-error';
 await dialog.getByRole('button',{name:'Recheck'}).click();
 await expect(status('Backend')).toHaveText('Unreachable');
 await expect(status('API key')).toHaveText('Unknown');
 mode='http-error';
 await dialog.getByRole('button',{name:'Recheck'}).click();
 await expect(status('Backend')).toHaveText('Reachable');
 await expect(dialog.getByRole('alert')).toContainText('Automated health request failure.');
 await expect(status('Model')).toHaveText('Unknown');
 checks++;

 mode='complete';
 await dialog.getByRole('button',{name:'Recheck'}).click();
 await expect(status('Live authentication')).toHaveText('Not tested');
 await expect(status('Model')).toHaveText('automated-test-model');
 await dialog.getByRole('button',{name:'Start a new conversation.'}).click();
 await expect(page.getByText('Draft matches session',{exact:true})).toBeVisible();
 await expect(dialog).not.toBeVisible();
 const stored=await page.evaluate(()=>JSON.parse(localStorage.getItem('csat-prompt-stack:v1')));
 expect(stored.conversations[0].requestedModel).toBe('automated-test-model');
 expect(stored.conversations[0].messages).toHaveLength(0);
 checks++;

 await page.setViewportSize({width:390,height:667});
 await page.getByRole('button',{name:'Check configuration status'}).click();
 await expect(status('Model')).toHaveText('automated-test-model');
 const bounds=await dialog.boundingBox();
 expect(bounds.height).toBeLessThan(500);
 expect(bounds.x).toBeGreaterThanOrEqual(0);expect(bounds.y).toBeGreaterThanOrEqual(0);
 expect(bounds.x+bounds.width).toBeLessThanOrEqual(390);expect(bounds.y+bounds.height).toBeLessThanOrEqual(667);
 await page.screenshot({path:path.join(root,'.run/config-review/configuration-mobile.png'),fullPage:true});
 await page.keyboard.press('Escape');
 await expect(page.getByRole('button',{name:'Check configuration status'})).toBeFocused();
 await page.getByRole('button',{name:'Check configuration status'}).focus();
 const focus=await page.getByRole('button',{name:'Check configuration status'}).evaluate(el=>({width:getComputedStyle(el).outlineWidth,color:getComputedStyle(el).outlineColor}));
 expect(parseFloat(focus.width)).toBeGreaterThanOrEqual(2);
 const colored=await page.evaluate(()=>[...document.querySelectorAll('body *')].filter(el=>el.getClientRects().length).flatMap(el=>{
  const css=getComputedStyle(el);
  return ['color','backgroundColor','borderTopColor','outlineColor'].flatMap(key=>{
   const value=css[key],m=value.match(/^rgba?\((\d+),\s*(\d+),\s*(\d+)/);
   return m&&!(m[1]===m[2]&&m[2]===m[3])?[{tag:el.tagName,key,value}]:[];
  });
 }));
 expect(colored).toEqual([]);
 expect(errors).toEqual([]);expect(calls).toBe(0);checks++;
 await context.close();
 console.log(JSON.stringify({passed:checks,liveProviderCalls:0,url},null,2));
} finally {await browser.close();}
