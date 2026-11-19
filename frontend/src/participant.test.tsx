import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api, ApiError } from './api';
import { downloadJson } from './storage';
import { createModule } from './configuration';
import { configuration, compilation } from './test/fixtures';
import { routeFor } from './viewMode';
import type { Configuration, ParticipantSessionSummary, ParticipantView } from './types';
vi.mock('./storage',async importOriginal=>({...await importOriginal<typeof import('./storage')>(),downloadJson:vi.fn()}));
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn(),session:vi.fn(),login:vi.fn(),logout:vi.fn(),participantSessions:vi.fn(),createParticipantSession:vi.fn(),participantSessionDetail:vi.fn(),revokeParticipantSession:vi.fn(),participantView:vi.fn(),participantChat:vi.fn()}}));

const HIDDEN=['Module stack','View Prompt','Menu','Check configuration','Session details','Response details','Emotional language','Competence language','High','Low','Base prompt','fingerprint','chosen-test-model','Behavior not validated','Sign in'];
const view=():ParticipantView=>({status:'unused',scenarioName:'Flight cancellation',customerBrief:'You are Jordan Blake; your flight was canceled.',privateCustomerBackground:'You must reach a client pitch tomorrow.',targetDelayMs:0,remainingMessages:3,messages:[]});
function researcherDraft():Configuration {
 const emotional={...createModule(0),id:'emotional-language',name:'Emotional language',enabled:true,selectedOption:'low'};
 const competence={...createModule(1),id:'problem-solving-competence',name:'Competence language',enabled:true,selectedOption:'high'};
 return {...configuration(),modules:[emotional,competence]};
}
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.session).mockResolvedValue({authRequired:true,role:'researcher'});
 vi.mocked(api.defaults).mockResolvedValue({configuration:researcherDraft(),scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:true,apiKeyPresent:true,requestedModel:'chosen-test-model',providerVerified:false});
 vi.mocked(api.compile).mockResolvedValue(compilation());
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
 vi.mocked(api.participantSessions).mockResolvedValue([]);
});

describe('participant routes',()=>{
 it('parses the participant token from the dedicated route only',()=>{
  expect(routeFor({pathname:'/participant/abc_DEF-123',search:''})).toEqual({mode:'participant',token:'abc_DEF-123'});
  expect(routeFor({pathname:'/participant/abc/',search:''})).toEqual({mode:'participant',token:'abc'});
  expect(routeFor({pathname:'/participant',search:''})).toEqual({mode:'participant',token:null});
  expect(routeFor({pathname:'/',search:'?view=participant'})).toEqual({mode:'participant',token:null});
  expect(routeFor({pathname:'/',search:''})).toEqual({mode:'researcher',token:null});
  expect(routeFor({pathname:'/participants/x',search:''})).toEqual({mode:'researcher',token:null});
 });
 it('asks for a link when no token is present and never touches researcher endpoints',async()=>{
  render(<App mode="participant" participantToken={null}/>);
  expect(await screen.findByText('Participant link required')).toBeVisible();
  expect(api.session).not.toHaveBeenCalled();expect(api.defaults).not.toHaveBeenCalled();expect(api.participantView).not.toHaveBeenCalled();
 });
});

describe('participant chat (server-side session)',()=>{
 it('shows case information and the transcript only, with no sign-in, configuration or metadata',async()=>{
  vi.mocked(api.participantView).mockResolvedValue(view());
  render(<App mode="participant" participantToken="tok_abc"/>);
  expect(await screen.findByText('Ready when you are')).toBeVisible();
  expect(api.participantView).toHaveBeenCalledWith('tok_abc',expect.any(AbortSignal));
  expect(api.session).not.toHaveBeenCalled();expect(api.defaults).not.toHaveBeenCalled();expect(api.compile).not.toHaveBeenCalled();
  expect(screen.getByText('You are Jordan Blake; your flight was canceled.')).toBeVisible();
  expect(screen.getByText('You must reach a client pitch tomorrow.')).toBeVisible();
  expect(screen.getByText('3 messages left')).toBeVisible();
  for(const hidden of HIDDEN)expect(screen.queryByText(hidden,{exact:false})).not.toBeInTheDocument();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(localStorage.length).toBe(0);
 });
 it('sends messages through the token endpoint, buffers the reply until the target delay, and ends at the limit',async()=>{
  vi.mocked(api.participantView).mockResolvedValue({...view(),targetDelayMs:0,remainingMessages:1});
  vi.mocked(api.participantChat).mockResolvedValue({reply:{id:'r1',role:'assistant',content:'Simulated CSR reply',createdAt:'2026-11-05T00:00:00Z'},remainingMessages:0});
  render(<App mode="participant" participantToken="tok_abc"/>);
  await screen.findByText('Ready when you are');
  fireEvent.change(screen.getByLabelText('Your message'),{target:{value:'My flight was canceled.'}});
  fireEvent.click(screen.getByRole('button',{name:'Send message'}));
  expect(await screen.findByText('Simulated CSR reply')).toBeVisible();
  expect(api.participantChat).toHaveBeenCalledWith('tok_abc','My flight was canceled.');
  const log=screen.getByRole('log');
  expect(within(log).getAllByRole('article').map(a=>a.className)).toEqual(['chat-message user','chat-message assistant']);
  expect(screen.getByText('This conversation is complete. Thank you for taking part.')).toBeVisible();
  expect(screen.getByLabelText('Your message')).toBeDisabled();
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('keeps the typed message and explains rate limits or invalid links',async()=>{
  vi.mocked(api.participantView).mockResolvedValue(view());
  vi.mocked(api.participantChat).mockRejectedValueOnce(new ApiError('You are sending messages too quickly. Wait a moment and try again.',429,true));
  render(<App mode="participant" participantToken="tok_abc"/>);
  await screen.findByText('Ready when you are');
  fireEvent.change(screen.getByLabelText('Your message'),{target:{value:'Hello'}});
  fireEvent.click(screen.getByRole('button',{name:'Send message'}));
  expect(await screen.findByText('You are sending messages too quickly. Wait a moment and try again.')).toBeVisible();
  expect(screen.getByLabelText('Your message')).toHaveValue('Hello');
 });
 it('reports an invalid or expired link without leaking anything',async()=>{
  vi.mocked(api.participantView).mockRejectedValue(new ApiError('This participant link is not valid. Ask the researcher for a new link.',404,true));
  render(<App mode="participant" participantToken="tok_bad"/>);
  expect(await screen.findByText('Link not available')).toBeVisible();
  expect(screen.getByText('This participant link is not valid. Ask the researcher for a new link.')).toBeVisible();
  expect(screen.queryByLabelText('Your message')).not.toBeInTheDocument();
 });
});

describe('researcher participant-session management',()=>{
 it('creates a link from the current draft, lists sessions, and downloads transcripts as importable bundles',async()=>{
  const created:ParticipantSessionSummary={id:'s1',label:'P01',url:'/participant/tok_xyz',createdAt:'2026-11-05T10:00:00Z',expiresAt:'2026-11-06T10:00:00Z',status:'unused',customerTurns:0,maxMessages:30,requestedModel:'chosen-test-model',fingerprint:'f'.repeat(64),conditions:['Emotional language: Low','Competence language: High']};
  vi.mocked(api.createParticipantSession).mockResolvedValue(created);
  vi.mocked(api.participantSessions).mockResolvedValueOnce([]).mockResolvedValue([{...created,status:'active',customerTurns:2}]);
  vi.mocked(api.participantSessionDetail).mockResolvedValue({...created,conversation:{id:'participant-s1',title:'Participant: P01',createdAt:created.createdAt,configuration:researcherDraft(),compilation:compilation(),requestedModel:'chosen-test-model',messages:[]}});
  render(<App/>);
  await screen.findByText('Configured (untested)');
  expect(screen.getByRole('heading',{name:'Module stack'})).toBeVisible();
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  expect(screen.queryByRole('link',{name:'Open participant view'})).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button',{name:'Participant sessions…'}));
  const dialog=await screen.findByRole('dialog',{name:'Participant sessions'});
  expect(within(dialog).getByText(/Emotional language: Low · Competence language: High/)).toBeVisible();
  fireEvent.change(within(dialog).getByLabelText('Label (participant ID or note)'),{target:{value:'P01'}});
  fireEvent.change(within(dialog).getByLabelText('Message limit'),{target:{value:'12'}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Create link'}));
  await within(dialog).findByText(/Link created: http:\/\/localhost:3000\/participant\/tok_xyz/);
  const body=vi.mocked(api.createParticipantSession).mock.calls[0][0];
  expect(body.label).toBe('P01');expect(body.maxMessages).toBe(12);
  expect(body.configuration.modules.map(m=>[m.id,m.selectedOption])).toEqual([['emotional-language','low'],['problem-solving-competence','high']]);
  await within(dialog).findByText('2 / 30');
  fireEvent.click(within(dialog).getByRole('button',{name:'Download transcript'}));
  await waitFor(()=>expect(downloadJson).toHaveBeenCalled());
  const bundle=vi.mocked(downloadJson).mock.calls.at(-1)![0];
  expect(bundle.conversations[0].title).toBe('Participant: P01');
  expect(vi.mocked(downloadJson).mock.calls.at(-1)![1]).toBe('participant-s1.json');
  expect(api.chat).not.toHaveBeenCalled();
 });
 it('explains out-of-range label or message limit before sending, and shows the backend field hint when it rejects',async()=>{
  vi.mocked(api.createParticipantSession).mockClear().mockRejectedValue(new ApiError('Invalid input or unsupported schema version. Check required fields, module IDs, options, and runtime ranges. Problem fields: maxMessages: Input should be less than or equal to 10000.',422,true));
  render(<App/>);
  await screen.findByText('Configured (untested)');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getByRole('button',{name:'Participant sessions…'}));
  const dialog=await screen.findByRole('dialog',{name:'Participant sessions'});
  const label=within(dialog).getByLabelText('Label (participant ID or note)');const limit=within(dialog).getByLabelText('Message limit');
  fireEvent.change(limit,{target:{value:'50000'}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Create link'}));
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Message limit must be a whole number from 1 to 10,000.');
  fireEvent.change(limit,{target:{value:'0'}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Create link'}));
  expect(within(dialog).getByRole('alert')).toHaveTextContent('Message limit must be a whole number from 1 to 10,000.');
  fireEvent.change(limit,{target:{value:'30'}});
  fireEvent.change(label,{target:{value:'P'.repeat(201)}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Create link'}));
  expect(within(dialog).getByRole('alert')).toHaveTextContent('Label must be 200 characters or fewer.');
  expect(api.createParticipantSession).not.toHaveBeenCalled();
  // Blank limit means the server default; a server-side rejection surfaces its field hint instead of the generic text alone.
  fireEvent.change(label,{target:{value:'P02'}});fireEvent.change(limit,{target:{value:''}});
  fireEvent.click(within(dialog).getByRole('button',{name:'Create link'}));
  await waitFor(()=>expect(api.createParticipantSession).toHaveBeenCalledTimes(1));
  expect(vi.mocked(api.createParticipantSession).mock.calls[0][0]).not.toHaveProperty('maxMessages');
  expect(await within(dialog).findByRole('alert')).toHaveTextContent('Problem fields: maxMessages');
 });
});
