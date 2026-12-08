import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { StackPanel } from './StackPanel';
import { createModule, reorderModules, reviseConfiguration } from './configuration';
import { configuration } from './test/fixtures';
import type { Configuration, Module, Scenario } from './types';

function named(order:number,name:string,patch:Partial<Module>={}):Module { return {...createModule(order),id:name.toLowerCase().replace(/\s+/g,'-'),name,...patch}; }
function Harness({initial,scenarios=[initial.scenario]}:{initial:Configuration;scenarios?:Scenario[]}) {
 const [draft,setDraft]=useState(initial);
 return <><StackPanel draft={draft} defaults={{configuration:initial,scenarios}} onChange={patch=>setDraft(current=>reviseConfiguration(current,patch))}/><output data-testid="state">{JSON.stringify(draft)}</output></>;
}
const state=()=>JSON.parse(screen.getByTestId('state').textContent!) as Configuration;
const visibleOrder=()=>screen.getAllByRole('article').map(article=>article.getAttribute('aria-label'));

describe('prompt module reordering', () => {
 const setup=()=>{
  const draft={...configuration(),modules:[named(0,'Self reference'),named(1,'Competence language',{enabled:true,selectedOption:'low'}),named(2,'Emotional language',{enabled:true,selectedOption:'high'})]};
  render(<Harness initial={draft}/>);
  return draft;
 };
 it('shows the base prompt above the modules and keeps it outside the reorderable list',()=>{
  setup();
  const scroll=document.querySelector('.stack-scroll') as HTMLElement;
  const base=within(scroll).getByText('Base prompt',{selector:'summary span'}).closest('.foundation-card') as HTMLElement;
  const firstCard=screen.getAllByRole('article')[0];
  expect(base.compareDocumentPosition(firstCard)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(base.compareDocumentPosition(document.querySelector('.scenario-overview')!)&Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(within(base).queryByRole('button',{name:/Move/})).not.toBeInTheDocument();
  expect(visibleOrder()).toEqual(['Self reference','Competence language','Emotional language']);
 });
 it('disables unavailable moves for the first and last modules',()=>{
  setup();
  expect(screen.getByRole('button',{name:'Move Self reference up'})).toBeDisabled();
  expect(screen.getByRole('button',{name:'Move Self reference down'})).toBeEnabled();
  expect(screen.getByRole('button',{name:'Move Emotional language down'})).toBeDisabled();
  expect(screen.getByRole('button',{name:'Move Emotional language up'})).toBeEnabled();
 });
 it('moves a module up and down, persisting the order field and preserving every other setting',()=>{
  const draft=setup();
  fireEvent.click(screen.getByRole('button',{name:'Move Emotional language up'}));
  expect(visibleOrder()).toEqual(['Self reference','Emotional language','Competence language']);
  let modules=state().modules;
  expect(modules.find(m=>m.name==='Emotional language')!.order).toBe(1);
  expect(modules.find(m=>m.name==='Competence language')!.order).toBe(2);
  expect(state().revision).toBe(draft.revision+1);
  fireEvent.click(screen.getByRole('button',{name:'Move Emotional language up'}));
  expect(visibleOrder()).toEqual(['Emotional language','Self reference','Competence language']);
  expect(screen.getByRole('button',{name:'Move Emotional language up'})).toBeDisabled();
  fireEvent.click(screen.getByRole('button',{name:'Move Self reference down'}));
  expect(visibleOrder()).toEqual(['Emotional language','Competence language','Self reference']);
  modules=state().modules;
  for(const original of draft.modules) {
   const current=modules.find(m=>m.id===original.id)!;
   const {order:_o,revision:_r,...rest}=current; const {order:_oo,revision:_rr,...originalRest}=original;
   expect(rest).toEqual(originalRest);
  }
  expect(modules.find(m=>m.name==='Competence language')!.enabled).toBe(true);
  expect(modules.find(m=>m.name==='Competence language')!.selectedOption).toBe('low');
  expect(modules.find(m=>m.name==='Emotional language')!.selectedOption).toBe('high');
 });
 it('reorderModules ignores impossible moves and unknown ids',()=>{
  const modules=[named(0,'A'),named(1,'B')];
  expect(reorderModules(modules,'a',-1)).toBe(modules);
  expect(reorderModules(modules,'b',1)).toBe(modules);
  expect(reorderModules(modules,'missing',1)).toBe(modules);
  expect(reorderModules(modules,'b',-1).map(m=>m.id)).toEqual(['b','a']);
 });
});

describe('scenario selection', () => {
 const setup=()=>{
  const draft={...configuration(),modules:[named(0,'Self reference',{enabled:true})]};
  const other:Scenario={...draft.scenario,id:'lost-package',name:'Delayed package',facts:'Order NW-30522'};
  render(<Harness initial={draft} scenarios={[draft.scenario,other]}/>);
  return {draft,other};
 };
 it('replaces only the scenario when another built-in scenario is chosen',()=>{
  const {draft,other}=setup();
  fireEvent.change(screen.getByRole('combobox',{name:'Scenario'}),{target:{value:'lost-package'}});
  expect(state().scenario).toEqual(other);
  expect(state().modules).toEqual(draft.modules);
  expect(state().basePrompt).toBe(draft.basePrompt);
 });
 it('asks before discarding edits to the current scenario',()=>{
  const {draft}=setup();
  fireEvent.change(screen.getByLabelText('Facts available to the CSR'),{target:{value:'Edited facts'}});
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(false);
  fireEvent.change(screen.getByRole('combobox',{name:'Scenario'}),{target:{value:'lost-package'}});
  expect(confirm).toHaveBeenCalledOnce();
  expect(state().scenario.id).toBe(draft.scenario.id);
  expect(state().scenario.facts).toBe('Edited facts');
  confirm.mockRestore();
 });
});
