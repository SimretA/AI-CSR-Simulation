import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api } from './api';
import { createModule } from './configuration';
import { OBSERVATIONS_KEY, prefill, readObservations, toCsv } from './observations';
import { configuration, compilation } from './test/fixtures';
import type { Conversation } from './types';
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn(),session:vi.fn(),login:vi.fn(),logout:vi.fn(),participantSessions:vi.fn(),createParticipantSession:vi.fn(),participantSessionDetail:vi.fn(),revokeParticipantSession:vi.fn(),participantView:vi.fn(),participantChat:vi.fn()}}));

function conversation():Conversation {
 const emotional={...createModule(0),id:'emotional-language',name:'Emotional language',enabled:true,selectedOption:'high'};
 const competence={...createModule(1),id:'problem-solving-competence',name:'Competence language',enabled:true,selectedOption:'low'};
 const config={...configuration(),modules:[competence,emotional]};
 return {id:'conv-12345678-abc',title:'Test',createdAt:'2026-11-05T00:00:00Z',configuration:config,requestedModel:'requested-model',
  compilation:{...compilation(),sections:[{id:'base',label:'Base Prompt',text:''},{id:'scenario',label:'Scenario: Fictional test',text:''},{id:'module:emotional-language',label:'Emotional language',text:''},{id:'module:problem-solving-competence',label:'Competence language',text:''}]},
  messages:[{id:'m1',role:'user',content:'Hi',status:'complete'},{id:'m2',role:'assistant',content:'Hello',status:'complete',actualModel:'actual-model-9'}]};
}
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.session).mockResolvedValue({authRequired:false,role:'researcher'});
 vi.mocked(api.defaults).mockResolvedValue({configuration:configuration(),scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:true,apiKeyPresent:true,requestedModel:'requested-model',providerVerified:false});
 vi.mocked(api.compile).mockResolvedValue(compilation());
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
});

describe('observation records',()=>{
 it('prefills the automatic fields from the frozen conversation',()=>{
  const record=prefill(conversation(),3);
  expect(record.testId).toBe('T003-conv-123');
  expect(record.model).toBe('actual-model-9');
  expect(record.scenario).toBe('Fictional test');
  expect(record.emotionalLanguage).toBe('High');
  expect(record.competenceLanguage).toBe('Low');
  expect(record.moduleOrder).toBe('Base Prompt > Scenario: Fictional test > Emotional language > Competence language');
  expect(record.fingerprint).toBe('fp-test');
  const disabled=conversation();disabled.configuration.modules[0].enabled=false;disabled.messages=[];
  expect(prefill(disabled,1).competenceLanguage).toBe('Disabled');
  expect(prefill(disabled,1).model).toBe('requested-model');
 });
 it('serializes CSV with quoting and a header',()=>{
  const record={...prefill(conversation(),1),observedBehavior:'Said "sorry", then\nlisted options',notes:'a,b'};
  const csv=toCsv([record]);
  const [header,row]=csv.split('\r\n');
  expect(header.startsWith('testId,recordedAt,model,scenario,emotionalLanguage,competenceLanguage,conditions,policyLayer,moduleOrder,expectedBehavior,observedBehavior,manipulationSuccess')).toBe(true);
  expect(row).toContain('"Said ""sorry"", then\nlisted options"');
  expect(row).toContain('"a,b"');
 });
 it('records an observation for the active conversation and exports it',async()=>{
  localStorage.setItem('csat-prompt-stack:v1',JSON.stringify({schemaVersion:1,draft:conversation().configuration,configurations:[],conversations:[conversation()],activeId:'conv-12345678-abc'}));
  const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{});
  const createUrl=vi.spyOn(URL,'createObjectURL').mockReturnValue('blob:test');vi.spyOn(URL,'revokeObjectURL').mockImplementation(()=>{});
  render(<App/>);
  await screen.findByText('Draft matches session');
  fireEvent.click(screen.getByRole('button',{name:'Record observation'}));
  const dialog=await screen.findByRole('dialog',{name:'Observation record'});
  expect(within(dialog).getByText('T001-conv-123')).toBeVisible();
  expect(within(dialog).getByText('actual-model-9')).toBeVisible();
  expect(within(dialog).getByText('Base Prompt > Scenario: Fictional test > Emotional language > Competence language')).toBeVisible();
  fireEvent.click(within(dialog).getByRole('button',{name:'Save observation'}));
  expect(await within(dialog).findByText('Describe the observed behavior before saving.')).toBeVisible();
  fireEvent.change(within(dialog).getByLabelText('Expected behavior (intended manipulation)'),{target:{value:'Acknowledges stress'}});
  fireEvent.change(within(dialog).getByLabelText('Observed behavior'),{target:{value:'Opened with an apology and acknowledged the stress.'}});
  fireEvent.change(within(dialog).getByLabelText('Manipulation success'),{target:{value:'Yes'}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Save observation'}));
  await within(dialog).findByText(/Observation T001-conv-123 saved/);
  const saved=readObservations();
  expect(saved).toHaveLength(1);
  expect(saved[0]).toMatchObject({testId:'T001-conv-123',emotionalLanguage:'High',competenceLanguage:'Low',manipulationSuccess:'Yes',observedBehavior:'Opened with an apology and acknowledged the stress.',conversationId:'conv-12345678-abc'});
  expect(within(dialog).getByText('T002-conv-123')).toBeVisible();
  fireEvent.click(within(dialog).getByRole('button',{name:'Export CSV'}));
  await waitFor(()=>expect(click).toHaveBeenCalled());
  const blob=createUrl.mock.calls.at(-1)![0] as Blob;
  expect(blob.type).toBe('text/csv');
  expect(blob.size).toBeGreaterThan(100);
  expect(toCsv(readObservations())).toContain('T001-conv-123');
  // Observations never enter the conversation export bundle (strict backend schema).
  expect(JSON.parse(localStorage.getItem('csat-prompt-stack:v1')!)).not.toHaveProperty('observations');
  expect(localStorage.getItem(OBSERVATIONS_KEY)).toContain('T001-conv-123');
  fireEvent.click(within(dialog).getByRole('button',{name:'Delete T001-conv-123'}));
  expect(readObservations()).toHaveLength(0);
 });
 it('explains that a conversation is needed when none is active',async()=>{
  render(<App/>);
  await screen.findByText('Configured (untested)');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getByRole('button',{name:'Observation record…'}));
  expect(await screen.findByText(/Start or select a conversation first/)).toBeVisible();
 });
});
