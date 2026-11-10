import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api } from './api';
import { configuration, compilation } from './test/fixtures';
import { DEFAULT_STACK_WIDTH, KEYBOARD_STEP, MIN_STACK_WIDTH, SPLIT_KEY, clampStackWidth, readStackWidth } from './SplitDivider';
import { viewModeFor } from './viewMode';
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn(),session:vi.fn(),login:vi.fn(),logout:vi.fn(),participantSessions:vi.fn(),createParticipantSession:vi.fn(),participantSessionDetail:vi.fn(),revokeParticipantSession:vi.fn(),participantView:vi.fn(),participantChat:vi.fn()}}));
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.session).mockResolvedValue({authRequired:false,role:'researcher'});
 vi.mocked(api.defaults).mockResolvedValue({configuration:configuration(),scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:false,apiKeyPresent:false,requestedModel:null,providerVerified:false});
 vi.mocked(api.compile).mockResolvedValue(compilation());
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
});
const stackWidth=()=>screen.getByRole('main').style.getPropertyValue('--stack-width');

describe('resizable prompt editor / conversation split',()=>{
 it('clamps widths to the minimums of both panels',()=>{
  expect(clampStackWidth(100,1200)).toBe(MIN_STACK_WIDTH);
  expect(clampStackWidth(5000,1200)).toBe(1200-440);
  expect(clampStackWidth(400.4,1200)).toBe(400);
  expect(clampStackWidth(5000,0)).toBe(5000);
  expect(clampStackWidth(100,500)).toBe(MIN_STACK_WIDTH);
 });
 it('reads a persisted width and falls back to the default for missing or invalid values',()=>{
  expect(readStackWidth({getItem:()=>null})).toBe(DEFAULT_STACK_WIDTH);
  expect(readStackWidth({getItem:()=>'abc'})).toBe(DEFAULT_STACK_WIDTH);
  expect(readStackWidth({getItem:()=>'12'})).toBe(DEFAULT_STACK_WIDTH);
  expect(readStackWidth({getItem:()=>'412'})).toBe(412);
  expect(readStackWidth({getItem:()=>{throw new Error('blocked');}})).toBe(DEFAULT_STACK_WIDTH);
 });
 it('renders a separator between the panels, resizes with the keyboard and pointer, and persists the width',async()=>{
  render(<App/>);await screen.findByText('Model not configured');
  const main=screen.getByRole('main');
  const divider=screen.getByRole('separator',{name:'Resize prompt editor'});
  expect(main.children[0]).toHaveClass('stack-panel');
  expect(main.children[1]).toBe(divider);
  expect(main.children[2]).toHaveClass('chat-panel');
  expect(stackWidth()).toBe(DEFAULT_STACK_WIDTH+'px');
  fireEvent.keyDown(divider,{key:'ArrowRight'});
  expect(stackWidth()).toBe(DEFAULT_STACK_WIDTH+KEYBOARD_STEP+'px');
  expect(localStorage.getItem(SPLIT_KEY)).toBe(String(DEFAULT_STACK_WIDTH+KEYBOARD_STEP));
  fireEvent.keyDown(divider,{key:'Home'});
  expect(stackWidth()).toBe(MIN_STACK_WIDTH+'px');
  fireEvent.pointerDown(divider,{button:0,pointerId:1,clientX:300});
  expect(document.body).toHaveClass('resizing-panels');
  fireEvent.pointerMove(divider,{pointerId:1,clientX:420});
  expect(stackWidth()).toBe(MIN_STACK_WIDTH+120+'px');
  fireEvent.pointerMove(divider,{pointerId:1,clientX:100});
  expect(stackWidth()).toBe(MIN_STACK_WIDTH+'px');
  fireEvent.pointerUp(divider,{pointerId:1,clientX:100});
  expect(document.body).not.toHaveClass('resizing-panels');
  fireEvent.doubleClick(divider);
  expect(stackWidth()).toBe(DEFAULT_STACK_WIDTH+'px');
  expect(screen.getByRole('heading',{name:'Module stack'})).toBeVisible();
  expect(screen.getByRole('button',{name:'New conversation'})).toBeEnabled();
  await waitFor(()=>expect(api.compile).toHaveBeenCalled());
 });
 it('restores the persisted width on the next load',async()=>{
  localStorage.setItem(SPLIT_KEY,'500');
  render(<App/>);await screen.findByText('Model not configured');
  expect(stackWidth()).toBe('500px');
 });
});

describe('view mode routing',()=>{
 it('selects the participant view for the dedicated route or query flag only',()=>{
  expect(viewModeFor({pathname:'/',search:''})).toBe('researcher');
  expect(viewModeFor({pathname:'/participant',search:''})).toBe('participant');
  expect(viewModeFor({pathname:'/participant/',search:''})).toBe('participant');
  expect(viewModeFor({pathname:'/',search:'?view=participant'})).toBe('participant');
  expect(viewModeFor({pathname:'/participants',search:''})).toBe('researcher');
  expect(viewModeFor({pathname:'/',search:'?view=researcher'})).toBe('researcher');
 });
});
