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
 vi.mocked(api.compile).mockImplementation(async c=>({...compilation(),prompt:c.basePrompt,sections:[{id:'base',label:'Base prompt',text:c.basePrompt}]}));
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
});
describe('complete application configuration flow',()=>{
 it('keeps prompt inspection and secondary controls behind explicit actions',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  expect(screen.queryByRole('heading',{name:'Compiled prompt'})).not.toBeInTheDocument();
  expect(screen.queryByLabelText('Fictional scenario preset')).not.toBeInTheDocument();
  expect(screen.getByLabelText('Facts available to the CSR')).not.toBeVisible();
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
  fireEvent.click(screen.getByText('Base prompt',{selector:'.foundation-card summary span'}));
  fireEvent.change(screen.getByLabelText('Base prompt instructions'),{target:{value:'Updated draft only.'}});
  await waitFor(()=>expect(api.compile).toHaveBeenLastCalledWith(expect.objectContaining({basePrompt:'Updated draft only.'}),expect.any(AbortSignal)));
  fireEvent.click(screen.getByRole('button',{name:'View Prompt'}));
  fireEvent.click(screen.getByRole('tab',{name:'Active session'}));
  expect(screen.getByTestId('compiled-prompt')).toHaveTextContent('Serve the customer truthfully.');
  expect(screen.getByTestId('compiled-prompt')).not.toHaveTextContent('Updated draft only.');
  expect(screen.getByText('Draft changes pending')).toBeInTheDocument();
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('adds custom modules using the same generic editor',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  fireEvent.click(screen.getByRole('button',{name:'Add module'}));
  expect(screen.getAllByRole('article',{name:'Custom module'})).toHaveLength(2);
  expect(screen.getAllByRole('article')).toHaveLength(2);
 });

 it('validates named configurations before saving so invalid drafts cannot hide valid sessions on reload',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  vi.mocked(api.validate).mockRejectedValueOnce(new Error('Base prompt must not be blank.'));
  fireEvent.click(screen.getByText('Base prompt',{selector:'.foundation-card summary span'}));
  fireEvent.change(screen.getByLabelText('Base prompt instructions'),{target:{value:''}});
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
 fireEvent.click(screen.getByText('Base prompt',{selector:'.foundation-card summary span'}));
 fireEvent.change(screen.getByLabelText('Base prompt instructions'),{target:{value:'Keep my edits'}});
 vi.mocked(api.validate).mockRejectedValueOnce(new Error('Could not preserve this draft. Export or fix it first.'));
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 await screen.findByText('Could not preserve this draft. Export or fix it first.');
 expect(screen.getByLabelText('Base prompt instructions')).toHaveValue('Keep my edits');
});


it('does not replace edits made while updated-default validation is pending',async()=>{
 render(<App/>);await screen.findByText('Model not configured');
 const pending=deferred<Awaited<ReturnType<typeof api.validate>>>();
 vi.mocked(api.validate).mockReturnValueOnce(pending.promise);
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 fireEvent.click(screen.getByText('Base prompt',{selector:'.foundation-card summary span'}));
 fireEvent.change(screen.getByLabelText('Base prompt instructions'),{target:{value:'New edits during validation'}});
 pending.resolve({schemaVersion:1,configurations:[configuration()],conversations:[]});
 await screen.findByText('The draft or saved configurations changed. Try loading updated defaults again to preserve the latest edits.');
 expect(screen.getByLabelText('Base prompt instructions')).toHaveValue('New edits during validation');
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
 fireEvent.click(screen.getByText('Base prompt',{selector:'.foundation-card summary span'}));
 fireEvent.change(screen.getByLabelText('Base prompt instructions'),{target:{value:'Preserve despite full storage'}});
 const before=localStorage.getItem('csat-prompt-stack:v1');
 vi.spyOn(Storage.prototype,'setItem').mockImplementationOnce(()=>{throw new Error('Quota exceeded');});
 fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
 fireEvent.click(screen.getByRole('button',{name:'Load updated defaults'}));
 await screen.findByText(/Browser storage is unavailable or full/);
 expect(screen.getByLabelText('Base prompt instructions')).toHaveValue('Preserve despite full storage');
 expect(localStorage.getItem('csat-prompt-stack:v1')).toBe(before);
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
