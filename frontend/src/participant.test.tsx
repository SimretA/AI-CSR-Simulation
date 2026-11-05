import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api } from './api';
import { createModule } from './configuration';
import { configuration, compilation } from './test/fixtures';
import type { Configuration } from './types';
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn()}}));

/** The researcher's saved draft: emotional language Low and competence language High, in a swapped order. */
function researcherDraft():Configuration {
 const emotional={...createModule(0),id:'emotional-language',name:'Emotional language',enabled:true,selectedOption:'low'};
 emotional.options=[{key:'high',label:'High',promptText:'EMOTIONAL HIGH INSTRUCTION'},{key:'low',label:'Low',promptText:'EMOTIONAL LOW INSTRUCTION'}];
 const competence={...createModule(1),id:'problem-solving-competence',name:'Competence language',enabled:true,selectedOption:'high'};
 competence.options=[{key:'high',label:'High',promptText:'COMPETENCE HIGH INSTRUCTION'},{key:'low',label:'Low',promptText:'COMPETENCE LOW INSTRUCTION'}];
 return {...configuration(),basePrompt:'SECRET BASE PROMPT',scenario:{...configuration().scenario,customerBrief:'You are Jordan Blake; your flight was canceled.',privateCustomerBackground:'You must reach a client pitch tomorrow.',facts:'SECRET CSR FACTS',policies:'SECRET POLICY',researcherChecklist:'SECRET CHECKLIST'},modules:[emotional,competence]};
}
const configured={status:'ok' as const,configured:true,apiKeyPresent:true,requestedModel:'chosen-test-model',providerVerified:false as const};
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.defaults).mockResolvedValue({configuration:configuration(),scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue(configured);
 vi.mocked(api.compile).mockImplementation(async c=>({...compilation(),prompt:[c.basePrompt,...c.modules.filter(m=>m.enabled).map(m=>m.options.find(o=>o.key===m.selectedOption)!.promptText!)].join('\n'),fingerprint:'fp-'+c.modules.map(m=>m.id+':'+m.selectedOption).join(',')}));
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
 localStorage.setItem('csat-prompt-stack:v1',JSON.stringify({schemaVersion:1,draft:researcherDraft(),configurations:[],conversations:[],activeId:null}));
});

describe('participant view',()=>{
 it('shows only case information and the chat, never the configuration, conditions, prompts or model details',async()=>{
  render(<App mode="participant"/>);
  await screen.findByRole('button',{name:'Start conversation'});
  expect(screen.getByRole('heading',{level:1})).toHaveTextContent('Customer Service Chat');
  expect(screen.getByText('You are Jordan Blake; your flight was canceled.')).toBeVisible();
  expect(screen.getByText('You must reach a client pitch tomorrow.')).toBeVisible();
  for(const hidden of ['Module stack','View Prompt','Menu','Check configuration','Session details','Draft matches session','Configured (untested)','Emotional language','Competence language','High','Low','Base prompt','SECRET BASE PROMPT','SECRET CSR FACTS','SECRET POLICY','SECRET CHECKLIST','EMOTIONAL LOW INSTRUCTION','Behavior not validated','chosen-test-model']) {
   expect(screen.queryByText(hidden,{exact:false})).not.toBeInTheDocument();
  }
  expect(screen.queryByRole('separator')).not.toBeInTheDocument();
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  // The participant view never requests a draft prompt preview; the prompt inspector does not exist here.
  expect(api.compile).not.toHaveBeenCalled();
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('starts a conversation from the configured condition and sends that frozen configuration to the backend',async()=>{
  vi.mocked(api.chat).mockImplementation(async body=>({text:'Simulated CSR reply',actualModel:'actual-test-model',fingerprint:body.fingerprint,modelLatencyMs:10,sessionId:body.sessionId,requestId:body.requestId}));
  render(<App mode="participant"/>);
  fireEvent.click(await screen.findByRole('button',{name:'Start conversation'}));
  await screen.findByRole('button',{name:'Start a new conversation'});
  expect(api.compile).toHaveBeenCalledTimes(1);
  const compiled=vi.mocked(api.compile).mock.calls[0][0];
  expect(compiled.modules.map(m=>[m.id,m.enabled,m.selectedOption,m.order])).toEqual([['emotional-language',true,'low',0],['problem-solving-competence',true,'high',1]]);
  fireEvent.change(screen.getByLabelText('Customer message'),{target:{value:'My flight was canceled. What now?'}});
  fireEvent.click(screen.getByRole('button',{name:'Send message'}));
  await screen.findByText('Simulated CSR reply');
  const body=vi.mocked(api.chat).mock.calls[0][0];
  expect(body.configuration).toEqual(compiled);
  expect(body.fingerprint).toBe('fp-emotional-language:low,problem-solving-competence:high');
  expect(body.requestedModel).toBe('chosen-test-model');
  expect(body.message).toBe('My flight was canceled. What now?');
  // Response metadata stays out of the participant interface.
  expect(screen.queryByText('Response details')).not.toBeInTheDocument();
  expect(screen.queryByText('actual-test-model',{exact:false})).not.toBeInTheDocument();
  const log=screen.getByRole('log');
  expect(within(log).getByText('AI customer service representative')).toBeVisible();
  // The researcher can review the same conversation later: it is persisted with the frozen condition.
  const saved=JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!);
  expect(saved.conversations[0].configuration.modules.map((m:{selectedOption:string})=>m.selectedOption)).toEqual(['low','high']);
  expect(saved.conversations[0].messages.map((m:{role:string})=>m.role)).toEqual(['user','assistant']);
 });
 it('reports an unavailable assistant without configuration instructions',async()=>{
  vi.mocked(api.health).mockResolvedValue({...configured,configured:false,requestedModel:null});
  render(<App mode="participant"/>);
  await screen.findByText('The assistant is not available right now. Please tell the researcher.');
  expect(screen.queryByText(/backend\/\.env/)).not.toBeInTheDocument();
  expect(screen.queryByText('Model not configured')).not.toBeInTheDocument();
  expect(screen.queryByRole('button',{name:'Check configuration'})).not.toBeInTheDocument();
 });
 it('keeps the researcher view intact, including the participant link in the menu',async()=>{
  render(<App/>);
  await screen.findByText('Configured (untested)');
  expect(screen.getByRole('heading',{name:'Module stack'})).toBeVisible();
  expect(screen.getByRole('button',{name:'View Prompt'})).toBeVisible();
  expect(screen.getByRole('article',{name:'Emotional language'})).toBeVisible();
  expect(screen.getByRole('separator',{name:'Resize prompt editor'})).toBeInTheDocument();
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  expect(screen.getByRole('link',{name:'Open participant view'})).toHaveAttribute('href','/participant');
  await waitFor(()=>expect(api.compile).toHaveBeenCalled());
 });
});
