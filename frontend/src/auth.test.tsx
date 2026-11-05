import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { api, ApiError } from './api';
import { configuration, compilation } from './test/fixtures';
vi.mock('./api',async importOriginal=>({...await importOriginal<typeof import('./api')>(),api:{defaults:vi.fn(),health:vi.fn(),compile:vi.fn(),chat:vi.fn(),validate:vi.fn(),session:vi.fn(),login:vi.fn(),logout:vi.fn(),participantSessions:vi.fn(),createParticipantSession:vi.fn(),participantSessionDetail:vi.fn(),revokeParticipantSession:vi.fn(),participantView:vi.fn(),participantChat:vi.fn()}}));
beforeEach(()=>{
 localStorage.clear();
 vi.mocked(api.defaults).mockResolvedValue({configuration:configuration(),scenarios:[configuration().scenario]});
 vi.mocked(api.health).mockResolvedValue({status:'ok',configured:true,apiKeyPresent:true,requestedModel:'chosen-test-model',providerVerified:false});
 vi.mocked(api.compile).mockResolvedValue(compilation());
 vi.mocked(api.validate).mockImplementation(async value=>value as Awaited<ReturnType<typeof api.validate>>);
});

describe('researcher sign-in gate',()=>{
 it('shows the sign-in screen and requests nothing else until a session exists',async()=>{
  vi.mocked(api.session).mockResolvedValue({authRequired:true,role:null});
  render(<App/>);
  expect(await screen.findByRole('heading',{name:'Researcher sign-in'})).toBeVisible();
  expect(api.defaults).not.toHaveBeenCalled();expect(api.health).not.toHaveBeenCalled();expect(api.compile).not.toHaveBeenCalled();
  expect(screen.queryByRole('heading',{name:'Module stack'})).not.toBeInTheDocument();
  expect(screen.queryByRole('button',{name:'View Prompt'})).not.toBeInTheDocument();
 });
 it('signs in with the password, then opens the workspace without storing the password',async()=>{
  vi.mocked(api.session).mockResolvedValueOnce({authRequired:true,role:null}).mockResolvedValue({authRequired:true,role:'researcher'});
  vi.mocked(api.login).mockRejectedValueOnce(new ApiError('Incorrect password.',401,true)).mockResolvedValue({authRequired:true,role:'researcher'});
  render(<App/>);
  const input=await screen.findByLabelText('Research-team password');
  fireEvent.change(input,{target:{value:'wrong'}});
  fireEvent.click(screen.getByRole('button',{name:'Sign in'}));
  expect(await screen.findByText('Incorrect password.')).toBeVisible();
  fireEvent.change(input,{target:{value:'correct-horse-battery-staple-2026'}});
  fireEvent.click(screen.getByRole('button',{name:'Sign in'}));
  expect(await screen.findByRole('heading',{name:'Module stack'})).toBeVisible();
  expect(api.login).toHaveBeenLastCalledWith('correct-horse-battery-staple-2026');
  expect(JSON.stringify(localStorage)).not.toContain('correct-horse');
  await waitFor(()=>expect(api.compile).toHaveBeenCalled());
 });
 it('offers sign-out only when authentication is active and returns to the sign-in screen',async()=>{
  vi.mocked(api.session).mockResolvedValueOnce({authRequired:true,role:'researcher'}).mockResolvedValue({authRequired:true,role:null});
  vi.mocked(api.logout).mockResolvedValue({authRequired:true,role:null});
  render(<App/>);
  await screen.findByText('Configured (untested)');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  fireEvent.click(screen.getByRole('button',{name:'Sign out'}));
  expect(await screen.findByRole('heading',{name:'Researcher sign-in'})).toBeVisible();
  expect(api.logout).toHaveBeenCalled();
 });
 it('hides sign-out when the backend has no password',async()=>{
  vi.mocked(api.session).mockResolvedValue({authRequired:false,role:'researcher'});
  render(<App/>);
  await screen.findByText('Configured (untested)');
  fireEvent.click(screen.getByText('Menu',{selector:'summary'}));
  expect(screen.queryByRole('button',{name:'Sign out'})).not.toBeInTheDocument();
  expect(screen.getByRole('button',{name:'Participant sessions…'})).toBeVisible();
 });
});
