import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api, ApiError } from './api';
import { downloadJson } from './storage';
vi.mock('./storage',async importOriginal=>({...await importOriginal<typeof import('./storage')>(),downloadJson:vi.fn()}));
import { configuration, compilation, deferred } from './test/fixtures';
import { createModule } from './configuration';
import type { Configuration } from './types';
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn(),session:vi.fn(),login:vi.fn(),logout:vi.fn(),participantSessions:vi.fn(),createParticipantSession:vi.fn(),participantSessionDetail:vi.fn(),revokeParticipantSession:vi.fn(),participantView:vi.fn(),participantChat:vi.fn()}}));
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.session).mockResolvedValue({authRequired:false,role:'researcher'});
 vi.mocked(api.defaults).mockResolvedValue({configuration:{...configuration(),modules:[createModule(0)]},scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:false,apiKeyPresent:false,requestedModel:null,providerVerified:false});
 vi.mocked(api.compile).mockImplementation(async c=>({...compilation(),prompt:c.basePrompt+' | '+c.scenario.facts,sections:[{id:'base',label:'Base prompt',text:c.basePrompt},{id:'scenario',label:'Scenario',text:c.scenario.facts}]}));
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
});
const record=()=>screen.getByLabelText('Case record (Markdown)',{exact:false});
describe('complete application configuration flow',()=>{
 it('keeps prompt inspection and secondary controls behind explicit actions',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  expect(screen.queryByRole('heading',{name:'Compiled prompt'})).not.toBeInTheDocument();
  expect(screen.queryByLabelText('Fictional scenario preset')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Case record (Markdown)',{exact:false})).toBeVisible();
  for(const removed of ['Resolution criteria','Private customer background','Base prompt instructions','Scenario-specific rules'])expect(screen.queryByLabelText(removed,{exact:false})).not.toBeInTheDocument();
  expect(screen.queryByText(/Advanced/)).not.toBeInTheDocument();
  expect(screen.getByLabelText('Configuration name')).not.toBeVisible();
  fireEvent.click(screen.getByRole('button',{name:'View Prompt'}));
  expect(screen.getByRole('dialog',{name:'Prompt inspector'})).toBeVisible();
  fireEvent.click(screen.getByRole('button',{name:'Close Prompt inspector'}));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(api.chat).not.toHaveBeenCalled();
 });

 it('supports editing, backend preview, and frozen sessions without credentials',async()=>{
  render(<App/>);
  expect(await screen.findByText('Model not configured')).toBeInTheDocument();
  await waitFor(()=>expect(api.compile).toHaveBeenCalled());
  fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
  expect(await screen.findByText('Draft matches session')).toBeInTheDocument();
  expect(screen.getByRole('button',{name:'Send message'})).toBeDisabled();
  fireEvent.change(record(),{target:{value:'Updated draft only.'}});
  await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({scenario:expect.objectContaining({facts:'Updated draft only.'})}),expect.any(AbortSignal)));
  fireEvent.click(screen.getByRole('button',{name:'View Prompt'}));
  fireEvent.click(screen.getByRole('tab',{name:'Active session'}));
  expect(screen.getByTestId('compiled-prompt')).toHaveTextContent('Serve the customer truthfully.');
  expect(screen.getByTestId('compiled-prompt')).not.toHaveTextContent('Updated draft only.');
  expect(screen.getByText('Draft changes pending')).toBeInTheDocument();
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('offers Add module, and no entry point for the base prompt or any other advanced setting',async()=>{
  const clean={...configuration(),scenario:{...configuration().scenario,policies:'',requiredInformation:'',permittedAssistance:''},modules:[createModule(0)]};
  vi.mocked(api.defaults).mockResolvedValue({configuration:clean,scenarios:[clean.scenario]});
  render(<App/>);await screen.findByText('Model not configured');
  expect(screen.getAllByRole('article')).toHaveLength(1);
  expect([...new Set([...document.querySelectorAll('.stack-panel summary')].map(node=>node.textContent))]).toEqual(['Preview','Instructions']);
  expect([...document.querySelectorAll('.stack-panel button')].map(node=>node.getAttribute('aria-label')??node.textContent)).toEqual(['Reset to default policy','Move Custom module up','Move Custom module down','+ Add module']);
  expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument(); // a draft made from the defaults carries nothing unseen
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  for(const name of [/Add built-in/,/Add condition/,/Restore/,/Remove/])expect(screen.queryByRole('button',{name})).not.toBeInTheDocument();
 });

 it('validates named configurations before saving so invalid drafts cannot hide valid sessions on reload',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  vi.mocked(api.validate).mockRejectedValueOnce(new Error('Base prompt must not be blank.'));
  fireEvent.click(screen.getByRole('button',{name:'Save configuration'}));
  await screen.findByText('Base prompt must not be blank.');
  expect(screen.queryByLabelText('Saved configurations')).not.toBeInTheDocument();
 });
 it('keeps the original saved configuration when a loaded draft is edited and exported',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getByRole('button',{name:'Save configuration'}));
  const saved=await screen.findByLabelText('Saved configurations');
  const savedId=(saved as HTMLSelectElement).options[1].value;
  fireEvent.change(saved,{target:{value:savedId}});
  fireEvent.change(screen.getByLabelText('Configuration name'),{target:{value:'Revised draft'}});
  fireEvent.click(screen.getByRole('button',{name:'Export configurations'}));
  const bundle=vi.mocked(downloadJson).mock.calls.at(-1)![0];
  expect(bundle.configurations.map(c=>c.name)).toEqual(['Revised draft','Test configuration']);
  expect(new Set(bundle.configurations.map(c=>c.id)).size).toBe(2);
 });
 it('compiles, saves, reloads and exports a custom module and a reordered expertise module, and keeps them across a page reload',async()=>{
  const standard:Configuration={...configuration(),scenario:{...configuration().scenario,policies:'',requiredInformation:'',permittedAssistance:''},modules:[{...createModule(0),id:'emotional-language',name:'Emotional language'},{...createModule(1),id:'csr-expertise',name:'CSR expertise / experience'}]};
  vi.mocked(api.defaults).mockResolvedValue({configuration:standard,scenarios:[standard.scenario]});
  const cards=()=>screen.getAllByRole('article').map(article=>article.getAttribute('aria-label'));
  const conditions=(value:Configuration)=>value.modules.map(module=>[module.name,module.enabled,module.selectedOption,module.order]);
  const view=render(<App/>);await screen.findByText('Model not configured');
  expect(cards()).toEqual(['Emotional language','CSR expertise / experience']);
  fireEvent.click(screen.getByRole('button',{name:'Add module'}));
  fireEvent.change(screen.getByLabelText('Module name'),{target:{value:'Politeness'}});
  fireEvent.click(screen.getByRole('checkbox',{name:'Enable Politeness'}));
  fireEvent.click(screen.getByRole('checkbox',{name:'Enable CSR expertise / experience'}));
  fireEvent.change(screen.getByRole('combobox',{name:'Condition for CSR expertise / experience'}),{target:{value:'low'}});
  fireEvent.click(screen.getByRole('button',{name:'Move CSR expertise / experience up'})); // expertise moves ahead of Emotional language in the prompt order
  expect(cards()).toEqual(['CSR expertise / experience','Emotional language','Politeness']);
  const expected=[['CSR expertise / experience',true,'low',0],['Emotional language',false,'high',1],['Politeness',true,'high',2]];
  // The draft that compiles and is stored is the one on the screen; nothing here is listed as an unseen setting.
  await waitFor(()=>expect(conditions(vi.mocked(api.compile).mock.calls.at(-1)![0])).toEqual(expected));
  expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument();
  const stored=()=>JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!);
  expect(conditions(stored().draft)).toEqual(expected);
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getByRole('button',{name:'Save configuration'}));
  const saved=await screen.findByLabelText('Saved configurations');
  // Change the draft, then load the saved configuration: the custom module and the expertise condition come back.
  fireEvent.click(screen.getByRole('button',{name:'Remove module'}));fireEvent.click(screen.getByRole('button',{name:'Remove'}));
  fireEvent.click(screen.getByRole('checkbox',{name:'Enable CSR expertise / experience'}));
  fireEvent.click(screen.getByRole('button',{name:'Move CSR expertise / experience down'}));
  expect(cards()).toEqual(['Emotional language','CSR expertise / experience']);
  expect(stored().configurations).toHaveLength(1);expect(conditions(stored().configurations[0])).toEqual(expected); // the saved copy is not touched by later edits
  fireEvent.change(saved,{target:{value:(saved as HTMLSelectElement).options[1].value}});
  expect(cards()).toEqual(['CSR expertise / experience','Emotional language','Politeness']); // the saved order comes back, expertise first
  expect(screen.getByRole('checkbox',{name:'Enable Politeness'})).toBeChecked();
  expect(screen.getByRole('combobox',{name:'Condition for CSR expertise / experience'})).toHaveValue('low');
  fireEvent.click(screen.getByRole('button',{name:'Export configurations'}));
  const bundle=vi.mocked(downloadJson).mock.calls.at(-1)![0];
  expect(bundle.configurations.map(conditions)).toEqual([expected,expected]);
  // A reload restores the same draft, and the custom module is still editable.
  view.unmount();render(<App/>);await screen.findByText('Model not configured');
  expect(cards()).toEqual(['CSR expertise / experience','Emotional language','Politeness']);
  fireEvent.click(within(screen.getByRole('article',{name:'Politeness'})).getByText('Edit module'));
  fireEvent.change(screen.getByLabelText('Module name'),{target:{value:'Formality'}});
  expect(screen.getByRole('article',{name:'Formality'})).toBeInTheDocument();
  expect(api.chat).not.toHaveBeenCalled();
 });

});


describe('configuration diagnosis dialog',()=>{
 const complete={status:'ok' as const,configured:true,apiKeyPresent:true,requestedModel:'chosen-test-model',providerVerified:false as const};
 const status=(dialog:HTMLElement,label:string)=>within(dialog).getByText(label,{exact:true}).nextElementSibling;
 it('shows the missing model, rechecks, and starts a new immutable session',async()=>{
  vi.mocked(api.health).mockResolvedValue({...complete,configured:false,requestedModel:null});
  render(<App/>);await screen.findByText('Model not configured');
  // Menu and composer also lead here; the header is available before boot succeeds.
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getAllByRole('button',{name:'Check configuration'}).find(b=>b.closest('.workspace-menu'))!);
  const dialog=await screen.findByRole('dialog',{name:'Configuration'});
  await waitFor(()=>expect(status(dialog,'API key')).toHaveTextContent('Present'));
  expect(status(dialog,'Model')).toHaveTextContent('Missing');
  expect(status(dialog,'Backend')).toHaveTextContent('Reachable');
  expect(status(dialog,'Live authentication')).toHaveTextContent('Not tested');
  expect(within(dialog).getByText('Set OPENAI_MODEL in backend/.env, restart the backend, then recheck.')).toBeVisible();
  expect(within(dialog).queryByRole('button',{name:'Start a new conversation.'})).not.toBeInTheDocument();
  vi.mocked(api.health).mockResolvedValue(complete);
  fireEvent.click(within(dialog).getByRole('button',{name:'Recheck'}));
  await waitFor(()=>expect(status(dialog,'Model')).toHaveTextContent('chosen-test-model'));
  fireEvent.click(within(dialog).getByRole('button',{name:'Start a new conversation.'}));
  await screen.findByText('Draft matches session');
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!).conversations[0].requestedModel).toBe('chosen-test-model');
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('reports a missing key without concealing the configured model',async()=>{
  vi.mocked(api.health).mockResolvedValue({...complete,configured:false,apiKeyPresent:false});
  render(<App/>);await screen.findByText('Model not configured');
  fireEvent.click(screen.getByRole('button',{name:'Check configuration status'}));
  const dialog=await screen.findByRole('dialog',{name:'Configuration'});
  await waitFor(()=>expect(status(dialog,'API key')).toHaveTextContent('Missing'));
  expect(status(dialog,'Model')).toHaveTextContent('chosen-test-model');
  expect(within(dialog).getByText('Set OPENAI_API_KEY in backend/.env, restart the backend, then recheck.')).toBeVisible();
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('is available when the backend is unreachable and displays request failures',async()=>{
  vi.mocked(api.health).mockRejectedValue(new TypeError('Failed to fetch'));
  render(<App/>);await screen.findByRole('button',{name:'Retry connection'});
  fireEvent.click(screen.getByRole('button',{name:'Check configuration status'}));
  const dialog=await screen.findByRole('dialog',{name:'Configuration'});
  await waitFor(()=>expect(status(dialog,'Backend')).toHaveTextContent('Unreachable'));
  expect(status(dialog,'API key')).toHaveTextContent('Unknown');
  expect(status(dialog,'Model')).toHaveTextContent('Unknown');
  expect(within(dialog).getByRole('alert')).toHaveTextContent('The local API is unreachable');
  expect(status(dialog,'Live authentication')).toHaveTextContent('Not tested');
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('clears stale configuration after a failed recheck and allows recovery',async()=>{
  vi.mocked(api.health).mockResolvedValue(complete);
  render(<App/>);await screen.findByText('Configured (untested)');
  fireEvent.click(screen.getByRole('button',{name:'Check configuration status'}));
  const dialog=await screen.findByRole('dialog',{name:'Configuration'});
  await waitFor(()=>expect(status(dialog,'API key')).toHaveTextContent('Present'));
  vi.mocked(api.health).mockRejectedValueOnce(new ApiError('The local server could not complete the request.',500,true));
  fireEvent.click(within(dialog).getByRole('button',{name:'Recheck'}));
  await within(dialog).findByRole('alert');
  expect(status(dialog,'Backend')).toHaveTextContent('Reachable');
  expect(status(dialog,'Model')).toHaveTextContent('Unknown');
  expect(within(dialog).getByRole('alert')).toHaveTextContent('The local server could not complete the request.');
  fireEvent.click(within(dialog).getByRole('button',{name:'Recheck'}));
  await waitFor(()=>expect(status(dialog,'Model')).toHaveTextContent('chosen-test-model'));
  expect(api.chat).not.toHaveBeenCalled();
 });
});


it('keeps session creation busy separate from an unavailable workspace',async()=>{
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:true,apiKeyPresent:true,requestedModel:'chosen-test-model',providerVerified:false});
 render(<App/>);await screen.findByText('Configured (untested)');
 await waitFor(()=>expect(api.compile).toHaveBeenCalled());
 const pending=deferred<ReturnType<typeof compilation>>();
 vi.mocked(api.compile).mockReturnValueOnce(pending.promise);
 fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
 await screen.findByRole('button',{name:/Creating snapshot/});
 fireEvent.click(screen.getByRole('button',{name:'Check configuration status'}));
 const dialog=await screen.findByRole('dialog',{name:'Configuration'});
 await waitFor(()=>expect(within(dialog).getByText('Reachable')).toBeVisible());
 expect(within(dialog).queryByRole('button',{name:'Open workspace'})).not.toBeInTheDocument();
 expect(within(dialog).getByRole('button',{name:'Start a new conversation.'})).toBeDisabled();
 fireEvent.click(within(dialog).getByRole('button',{name:'Close Configuration'}));
 pending.resolve(compilation());
 await screen.findByText('Draft matches session');
 expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
 expect(api.chat).not.toHaveBeenCalled();
});


it('loads updated defaults only on request, preserving the old draft and frozen conversations',async()=>{
 const oldDraft={...configuration(),basePrompt:'User edited prompt',name:'My previous draft'};
 const oldConversation={id:'old-session',title:'Historic',createdAt:'2026-10-15T00:00:00Z',configuration:configuration(),compilation:compilation(),requestedModel:null,messages:[]};
 localStorage.setItem('csat-prompt-stack:v1',JSON.stringify({schemaVersion:1,draft:oldDraft,configurations:[],conversations:[oldConversation],activeId:'old-session'}));
 render(<App/>);await screen.findByText('Draft changes pending');
 await waitFor(()=>expect(api.compile).toHaveBeenCalledWith(expect.objectContaining({basePrompt:'User edited prompt'}),expect.any(AbortSignal)));
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 await screen.findByText(/Updated defaults loaded/);
 const saved=JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!);
 expect(saved.draft.basePrompt).toBe('Serve the customer truthfully.');
 expect(saved.configurations[0].basePrompt).toBe('User edited prompt');
 expect(saved.conversations).toEqual([oldConversation]);
 expect(saved.activeId).toBe('old-session');
 expect(api.chat).not.toHaveBeenCalled();
});

it('keeps the draft when it cannot be saved before loading updated defaults',async()=>{
 render(<App/>);await screen.findByText('Model not configured');
 fireEvent.change(record(),{target:{value:'Keep my edits'}});
 vi.mocked(api.validate).mockRejectedValueOnce(new Error('Could not preserve this draft. Export or fix it first.'));
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 await screen.findByText('Could not preserve this draft. Export or fix it first.');
 expect(record()).toHaveValue('Keep my edits');
});


it('does not replace edits made while updated-default validation is pending',async()=>{
 render(<App/>);await screen.findByText('Model not configured');
 const pending=deferred<Awaited<ReturnType<typeof api.validate>>>();
 vi.mocked(api.validate).mockReturnValueOnce(pending.promise);
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 fireEvent.change(record(),{target:{value:'New edits during validation'}});
 pending.resolve({schemaVersion:1,configurations:[configuration()],conversations:[]});
 await screen.findByText('The draft or saved configurations changed. Try again to preserve the latest edits.');
 expect(record()).toHaveValue('New edits during validation');
});


it('shows draft compilation errors without opening the prompt inspector',async()=>{
 vi.mocked(api.compile).mockRejectedValue(new Error('Select an existing module condition.'));
 render(<App/>);
 expect(await screen.findByRole('alert')).toHaveTextContent('Select an existing module condition.');
 expect(screen.getByRole('alert')).toHaveTextContent('Review your module conditions or scenario details.');
 expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('retains the current draft if storage fails during defaults replacement',async()=>{
 render(<App/>);await screen.findByText('Model not configured');
 fireEvent.change(record(),{target:{value:'Preserve despite full storage'}});
 const before=localStorage.getItem('csat-prompt-stack:v1');
 vi.spyOn(Storage.prototype,'setItem').mockImplementationOnce(()=>{throw new Error('Quota exceeded');});
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 await screen.findByText(/Browser storage is unavailable or full/);
 expect(record()).toHaveValue('Preserve despite full storage');
 expect(localStorage.getItem('csat-prompt-stack:v1')).toBe(before);
});

it('names settings an older draft carries without a control, and returns to standard settings only on request, keeping the older draft',async()=>{
 const KEY='csat-prompt-stack:v1';
 const standardModule={...createModule(0),id:'emotional-language',name:'Emotional language'};
 const standard:Configuration={...configuration(),scenario:{...configuration().scenario,promptVersion:2,policies:'',requiredInformation:'',permittedAssistance:''},modules:[standardModule,{...createModule(1),id:'csr-expertise',name:'CSR expertise / experience'}]};
 vi.mocked(api.defaults).mockResolvedValue({configuration:standard,scenarios:[standard.scenario]});
 const older:Configuration={...standard,id:'older',name:'Older study',basePrompt:'My own role statement.',scenario:{...standard.scenario,privateCustomerBackground:'Private stakes',permittedAssistance:'Offer the 8:00 AM flight.'},
  modules:[{...standardModule,enabled:true},{...standard.modules[1],enabled:true,selectedOption:'low'}]};
 const conversation={id:'old-session',title:'Historic',createdAt:'2026-10-15T00:00:00Z',configuration:older,compilation:compilation(),requestedModel:null,messages:[]};
 localStorage.setItem(KEY,JSON.stringify({schemaVersion:1,draft:older,configurations:[],conversations:[conversation],activeId:'old-session'}));
 const stored=()=>JSON.parse(localStorage.getItem(KEY)!);
 render(<App/>);
 const notice=await screen.findByRole('status',{name:'Settings not shown on this screen'});
 expect(within(notice).getAllByRole('listitem').map(item=>item.textContent)).toEqual(['The base prompt differs from the standard one.','The earlier scenario field "Available actions and alternatives" holds text.']);
 expect(screen.getAllByRole('article').map(article=>article.getAttribute('aria-label'))).toEqual(['Emotional language','CSR expertise / experience']);
 expect(screen.getByRole('checkbox',{name:'Enable CSR expertise / experience'})).toBeChecked(); // the expertise condition the older draft carries is shown, not hidden
 // Opening the draft changes nothing: the full configuration, hidden settings included, is still what compiles.
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({basePrompt:'My own role statement.'}),expect.any(AbortSignal)));
 expect(stored().draft).toEqual(older);
 // The frozen conversation says the same about its own snapshot.
 expect(screen.getByLabelText('Snapshot settings not shown on the configuration screen')).toHaveTextContent('The base prompt differs from the standard one.');
 fireEvent.click(within(notice).getByRole('button',{name:'Use standard settings'}));
 await screen.findByText(/Standard settings applied/);
 expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument();
 const saved=stored();
 expect(saved.draft).toMatchObject({name:'Older study',basePrompt:standard.basePrompt,policyText:standard.policyText});
 expect(saved.draft.scenario).toMatchObject({facts:standard.scenario.facts+'\n\n## Available actions and alternatives\n\nOffer the 8:00 AM flight.',permittedAssistance:'',privateCustomerBackground:'Private stakes',researcherChecklist:standard.scenario.researcherChecklist});
 expect(saved.draft.modules.map((module:{id:string;enabled:boolean;selectedOption:string})=>[module.id,module.enabled,module.selectedOption])).toEqual([['emotional-language',true,'high'],['csr-expertise',true,'low']]); // conditions that have a control are kept
 // The older draft is kept whole as a saved configuration; the frozen conversation is untouched.
 expect(saved.configurations).toHaveLength(1);
 expect({...saved.configurations[0],id:'older'}).toEqual(older);
 expect(saved.conversations).toEqual([conversation]);
 expect(screen.getByLabelText('Snapshot settings not shown on the configuration screen')).toBeInTheDocument();
 expect(api.chat).not.toHaveBeenCalled();
});

describe('prompt order follows the displayed module order',()=>{
 const sectionsFor=(c:Configuration)=>[{id:'base',label:'Base Prompt',text:c.basePrompt},{id:'scenario',label:'Scenario',text:c.scenario.facts},...[...c.modules].filter(m=>m.enabled).sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id)).map(m=>({id:'module:'+m.id,label:m.name,text:m.options.find(o=>o.key===m.selectedOption)!.promptText!}))];
 it('recompiles the draft with the new order, shows it in View Prompt, and freezes it into a new conversation',async()=>{
  const competence={...createModule(0),id:'competence',name:'Competence language',enabled:true};
  const emotional={...createModule(1),id:'emotional',name:'Emotional language',enabled:true};
  vi.mocked(api.defaults).mockResolvedValue({configuration:{...configuration(),modules:[competence,emotional]},scenarios:[configuration().scenario]});
  vi.mocked(api.compile).mockImplementation(async c=>{const sections=sectionsFor(c);return {...compilation(),prompt:sections.map(s=>'=== '+s.label+' ===\n'+s.text).join('\n\n'),sections,fingerprint:'fp-'+sections.map(s=>s.id).join('>')};});
  render(<App/>);await screen.findByText('Model not configured');
  await waitFor(()=>expect(api.compile).toHaveBeenCalled());
  fireEvent.click(screen.getByRole('button',{name:'Move Emotional language up'}));
  await waitFor(()=>{const last=vi.mocked(api.compile).mock.calls.at(-1)![0];expect(last.modules.map(m=>[m.id,m.order])).toEqual([['emotional',0],['competence',1]]);});
  fireEvent.click(screen.getByRole('button',{name:'View Prompt'}));
  const headings=()=>within(screen.getByTestId('compiled-prompt')).getAllByRole('heading',{level:3}).map(h=>h.textContent!.replace(/^\d+/,''));
  await waitFor(()=>expect(headings()).toEqual(['Base Prompt','Scenario','Emotional language','Competence language']));
  fireEvent.click(screen.getByRole('button',{name:'Close Prompt inspector'}));
  fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
  await screen.findByText('Draft matches session');
  const saved=JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!);
  expect(saved.conversations[0].compilation.sections.map((s:{id:string})=>s.id)).toEqual(['base','scenario','module:emotional','module:competence']);
  expect(saved.draft.modules.map((m:{id:string;order:number})=>[m.id,m.order])).toEqual([['emotional',0],['competence',1]]);
  expect(api.chat).not.toHaveBeenCalled();
 });
});

it('converts a draft saved in the earlier policy format, keeps the original, and never rewrites saved configurations or conversations',async()=>{
 const KEY='csat-prompt-stack:v1';const SET_ASIDE='csat-prompt-stack:set-aside-drafts:v1';
 const {policyText:_unused,...earlier}=configuration();
 const legacyDraft:Configuration={...earlier,name:'Older draft',basePrompt:'My own base prompt.',scenario:{...earlier.scenario,policies:'Custom rule: never promise refunds.',csrPolicy:{version:1,enabled:true,entries:[{id:'hotel',title:'Hotel accommodation',text:'Custom hotel rule.'}]}}};
 const legacySaved:Configuration={...legacyDraft,id:'saved-legacy',name:'Saved older configuration',scenario:{...legacyDraft.scenario,policies:'Saved rule.'}};
 const conversation={id:'old-session',title:'Historic',createdAt:'2026-10-15T00:00:00Z',configuration:legacyDraft,compilation:compilation(),requestedModel:null,messages:[]};
 localStorage.setItem(KEY,JSON.stringify({schemaVersion:1,draft:legacyDraft,configurations:[legacySaved],conversations:[conversation],activeId:'old-session'}));
 const stored=()=>JSON.parse(localStorage.getItem(KEY)!);
 render(<App/>);
 expect(await screen.findByText(/This draft used the earlier policy format/)).toHaveTextContent('none were replaced by defaults');
 const editor=screen.getByLabelText('CSR policy (Markdown)');
 expect(editor).toHaveValue('## Scenario rules\n\nCustom rule: never promise refunds.\n\n## Hotel accommodation\n\nCustom hotel rule.');
 await waitFor(()=>expect(stored().draft.policyText).toContain('Custom hotel rule.'));
 expect(stored().draft.scenario).not.toHaveProperty('csrPolicy');expect(stored().draft.scenario.policies).toBe('');
 expect(stored().draft.basePrompt).toBe('My own base prompt.');
 // Saved work is untouched, and the draft as it was stays downloadable.
 expect(stored().configurations).toEqual([legacySaved]);expect(stored().conversations).toEqual([conversation]);
 const kept=JSON.parse(localStorage.getItem(SET_ASIDE)!);
 expect(kept).toHaveLength(1);expect(kept[0].draft).toEqual(legacyDraft);
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({policyText:expect.stringContaining('Custom hotel rule.')}),expect.any(AbortSignal)));
 expect(vi.mocked(api.compile).mock.calls.at(-1)![0].scenario).not.toHaveProperty('csrPolicy');
 // Loading a saved configuration in the earlier format converts the draft copy only.
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.change(screen.getByLabelText('Saved configurations'),{target:{value:'saved-legacy'}});
 expect(await screen.findByText(/the saved copy is unchanged/)).toBeInTheDocument();
 expect(editor).toHaveValue('## Scenario rules\n\nSaved rule.\n\n## Hotel accommodation\n\nCustom hotel rule.');
 await waitFor(()=>expect(stored().draft.name).toBe('Saved older configuration'));
 expect(stored().configurations).toEqual([legacySaved]);
 expect(JSON.parse(localStorage.getItem(SET_ASIDE)!)).toHaveLength(1);
 // Resetting the policy changes that one field and nothing else.
 fireEvent.click(screen.getByRole('button',{name:'Reset to default policy'}));
 await waitFor(()=>expect(stored().draft.policyText).toBe(configuration().policyText));
 expect(stored().draft).toMatchObject({name:'Saved older configuration',basePrompt:'My own base prompt.'});
 expect(stored().draft.scenario.facts).toBe(legacyDraft.scenario.facts);
 expect(stored().conversations).toEqual([conversation]);
 expect(api.chat).not.toHaveBeenCalled();
});

it('edits the shared policy in the draft, saves and reloads it, and leaves a frozen conversation with the policy it started with',async()=>{
 const KEY='csat-prompt-stack:v1';
 const {unmount}=render(<App/>);await screen.findByText('Model not configured');
 fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
 await screen.findByText('Draft matches session');
 fireEvent.change(screen.getByLabelText('CSR policy (Markdown)'),{target:{value:'## Escalation\n\nNo supervisor is available.'}});
 expect(await screen.findByText('Draft changes pending')).toBeInTheDocument();
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({policyText:'## Escalation\n\nNo supervisor is available.'}),expect.any(AbortSignal)));
 await waitFor(()=>expect(JSON.parse(localStorage.getItem(KEY)!).draft.policyText).toBe('## Escalation\n\nNo supervisor is available.'));
 expect(JSON.parse(localStorage.getItem(KEY)!).conversations[0].configuration.policyText).toBe(configuration().policyText);
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Save configuration'}));
 await screen.findByText('Configuration saved locally. Load it from Saved configurations.');
 expect(JSON.parse(localStorage.getItem(KEY)!).configurations[0].policyText).toBe('## Escalation\n\nNo supervisor is available.');
 unmount();
 render(<App/>);
 await waitFor(()=>expect(screen.getByLabelText('CSR policy (Markdown)')).toHaveValue('## Escalation\n\nNo supervisor is available.'));
 expect(screen.queryByText(/earlier policy format/)).not.toBeInTheDocument();
 expect(localStorage.getItem('csat-prompt-stack:set-aside-drafts:v1')).toBeNull();
 expect(api.chat).not.toHaveBeenCalled();
});
it('carries a selected failure and what follows it into the preview, the frozen conversation and the chat request, and sends none by default',async()=>{
 const option=(key:string,label:string)=>({key,label,promptText:'Instruction for '+label});
 const standard:Configuration={...configuration(),modules:[createModule(0)],
  failure:{...createModule(0),id:'failure',name:'Failure',selectedOption:'wrong_information',options:[option('wrong_information','Wrong information'),option('repeated_or_looped','Repeated or looped'),option('broken_promise','Broken promise')]},
  failureRecovery:{...createModule(1),id:'failure-recovery',name:'After the failure',selectedOption:'no_way_forward',appliesTo:['broken_promise'],options:[option('no_way_forward','No way forward'),option('offer_next_step','Offer a next step')]}};
 vi.mocked(api.defaults).mockResolvedValue({configuration:standard,scenarios:[standard.scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:true,apiKeyPresent:true,requestedModel:'fixture-model',providerVerified:false});
 vi.mocked(api.chat).mockImplementation(async body=>({text:'CSR reply',actualModel:'fixture-model',fingerprint:body.fingerprint,modelLatencyMs:1,sessionId:body.sessionId,requestId:body.requestId}));
 const none=expect.objectContaining({failure:expect.objectContaining({enabled:false}),failureRecovery:expect.objectContaining({enabled:false})});
 const selected=expect.objectContaining({failure:expect.objectContaining({enabled:true,selectedOption:'broken_promise'}),failureRecovery:expect.objectContaining({enabled:true,selectedOption:'offer_next_step'})});
 const say=async(text:string,reply:number)=>{
  fireEvent.change(screen.getByLabelText('Customer message'),{target:{value:text}});
  fireEvent.click(screen.getByRole('button',{name:'Send message'}));
  await waitFor(()=>expect(screen.getAllByText('CSR reply')).toHaveLength(reply));
 };
 render(<App/>);await screen.findByText('Configured (untested)');
 // None is the default: the preview and a conversation started now carry both settings switched off.
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(none,expect.any(AbortSignal)));
 fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
 await screen.findByText('Draft matches session');
 await say('My flight was canceled.',1);
 expect(vi.mocked(api.chat).mock.calls[0][0]).toEqual(expect.objectContaining({message:'My flight was canceled.',configuration:none}));
 fireEvent.click(screen.getByText('Session details'));
 expect(document.querySelector('.condition-chips')).toHaveTextContent('All behavioral modules disabled');
 // Selecting a failure changes the draft only; the running conversation keeps the condition it was started with.
 expect(screen.getByLabelText('Condition for After the failure')).toBeDisabled(); // not available until Broken promise is selected
 fireEvent.change(screen.getByLabelText('Condition for Failure'),{target:{value:'wrong_information'}});
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({failure:expect.objectContaining({enabled:true,selectedOption:'wrong_information'}),failureRecovery:expect.objectContaining({enabled:false})}),expect.any(AbortSignal)));
 expect(screen.getByLabelText('Condition for After the failure')).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Condition for Failure'),{target:{value:'broken_promise'}});
 fireEvent.change(screen.getByLabelText('Condition for After the failure'),{target:{value:'offer_next_step'}});
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(selected,expect.any(AbortSignal)));
 expect(screen.getByText('Draft changes pending')).toBeInTheDocument();
 await say('Can you confirm my upgrade?',2);
 expect(vi.mocked(api.chat).mock.calls[1][0]).toEqual(expect.objectContaining({configuration:none}));
 // A new conversation freezes the selection, and every turn of it sends the failure with the conversation so far.
 fireEvent.click(screen.getByRole('button',{name:'New conversation'}));
 await screen.findByText('Draft matches session');
 await say('Can you confirm my upgrade?',1);
 await say('Were you able to confirm it?',2);
 expect(api.chat).toHaveBeenCalledTimes(4);
 expect(vi.mocked(api.chat).mock.calls[2][0]).toEqual(expect.objectContaining({message:'Can you confirm my upgrade?',history:[],configuration:selected}));
 expect(vi.mocked(api.chat).mock.calls[3][0]).toEqual(expect.objectContaining({message:'Were you able to confirm it?',configuration:selected,
  history:[{role:'user',content:'Can you confirm my upgrade?'},{role:'assistant',content:'CSR reply'}]}));
 // The researcher sees the condition by name in the session details; the transcript itself carries no condition name.
 fireEvent.click(screen.getByText('Session details'));
 expect(document.querySelector('.condition-chips')).toHaveTextContent('Failure: Broken promise');
 expect(document.querySelector('.condition-chips')).toHaveTextContent('After the failure: Offer a next step');
 expect(document.querySelector('.condition-instructions')).toHaveTextContent('Instruction for Broken promise');
 expect(screen.getByRole('log')).not.toHaveTextContent(/Broken promise|Offer a next step|Failure/);
 // Back to None: the next preview sends no failure, and the frozen conversation still has its own.
 fireEvent.change(screen.getByLabelText('Condition for Failure'),{target:{value:''}});
 await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(none,expect.any(AbortSignal)));
 expect(screen.getByLabelText('Condition for After the failure')).toBeDisabled();
 expect(document.querySelector('.condition-chips')).toHaveTextContent('Failure: Broken promise');
});
