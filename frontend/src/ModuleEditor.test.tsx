import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { useState } from 'react';
import { ModuleEditor } from './ModuleEditor';
import { createModule } from './configuration';
import type { Module } from './types';
function Harness({runtime=false}:{runtime?:boolean}) {
 const [module,setModule]=useState<Module>(()=>createModule(0,runtime?'runtime':'prompt'));
 return <><ModuleEditor module={module} index={0} count={1} onChange={setModule} onMove={()=>{}} onRemove={()=>{}} /><output data-testid="state">{JSON.stringify(module)}</output></>;
}
describe('generic module editor', () => {
 it('keeps definitions, sources and structure collapsed while prompts can be edited',()=>{
  render(<Harness/>);
  expect(screen.getByRole('checkbox',{name:'Enable Custom module'})).toBeVisible();
  expect(screen.getByRole('combobox',{name:'Condition for Custom module'})).toBeVisible();
  fireEvent.click(screen.getByText('Edit'));
  expect(within(screen.getByRole('group',{name:'High'})).getByLabelText('Prompt')).toBeVisible();
  expect(screen.getByLabelText('Behavioral definition')).not.toBeVisible();
  expect(screen.getByLabelText('High key')).not.toBeVisible();
  fireEvent.click(screen.getByText('Definitions and sources'));
  expect(screen.getByLabelText('Behavioral definition')).toBeVisible();
  expect(screen.getByLabelText('Evidence limitations')).toBeVisible();
 });
 it('edits arbitrary conditions, keeps selection consistent when renaming keys, and supports add/remove',()=>{
  render(<Harness/>); fireEvent.click(screen.getByText('Edit'));
  fireEvent.change(screen.getByLabelText('Module name'),{target:{value:'Diagnostic structure'}});
  fireEvent.click(screen.getByText('Advanced'));
  fireEvent.change(screen.getByLabelText('High label'),{target:{value:'Stepwise'}});
  fireEvent.change(screen.getByLabelText('Stepwise key'),{target:{value:'stepwise'}});
  fireEvent.change(within(screen.getByRole('group',{name:'Stepwise'})).getByLabelText('Prompt'),{target:{value:'Ask one relevant question at a time.'}});
  fireEvent.click(screen.getByRole('button',{name:'Add condition'}));
  fireEvent.change(screen.getByLabelText('New condition label'),{target:{value:'Customer-led'}});
  fireEvent.click(screen.getByRole('button',{name:'Remove Low condition'}));
  const value=JSON.parse(screen.getByTestId('state').textContent!);
  expect(value.options.map((x:{label:string})=>x.label)).toEqual(['Stepwise','Customer-led']);
  expect(value.options[0].promptText).toBe('Ask one relevant question at a time.');
  expect(value.selectedOption).toBe('stepwise');
  fireEvent.change(screen.getByRole('combobox',{name:'Condition for Diagnostic structure'}),{target:{value:value.options[1].key}});
  fireEvent.click(screen.getByRole('button',{name:'Remove Customer-led condition'}));
  expect(JSON.parse(screen.getByTestId('state').textContent!).selectedOption).toBe('stepwise');
 });
 it('edits typed runtime delay separately from prompts',()=>{
  render(<Harness runtime/>); fireEvent.click(screen.getByText('Edit'));
  fireEvent.change(within(screen.getByRole('group',{name:'High'})).getByLabelText('Target delay (ms)'),{target:{value:'3500'}});
  expect(JSON.parse(screen.getByTestId('state').textContent!).options[0].runtime.targetDelayMs).toBe(3500);
  expect(screen.queryByLabelText('Prompt')).not.toBeInTheDocument();
 });
});
