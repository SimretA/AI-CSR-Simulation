import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { ModuleEditor } from './ModuleEditor';
import { createModule } from './configuration';
import type { Module } from './types';
function Harness({runtime=false}:{runtime?:boolean}) {
 const [module,setModule]=useState<Module>(()=>createModule(0,runtime?'runtime':'prompt'));
 return <><ModuleEditor module={module} onChange={setModule} onRemove={()=>{}} /><output data-testid="state">{JSON.stringify(module)}</output></>;
}
describe('generic module editor', () => {
 it('edits conditions without exposing metadata fields and preserves metadata',()=>{
  render(<Harness/>);
  const before=JSON.parse(screen.getByTestId('state').textContent!);
  expect(screen.getByRole('checkbox',{name:'Enable Custom module'})).toBeVisible();
  expect(screen.getByRole('combobox',{name:'Condition for Custom module'})).toBeVisible();
  fireEvent.click(screen.getByText('Edit'));
  const prompt=within(screen.getByRole('group',{name:'High'})).getByLabelText('Prompt');
  fireEvent.change(prompt,{target:{value:'Revised condition'}});
  for(const label of ['Behavioral definition','Scope','Exclusions','Applicability and triggers','Evidence limitations']) {
   expect(screen.queryByLabelText(label)).not.toBeInTheDocument();
  }
  const after=JSON.parse(screen.getByTestId('state').textContent!);
  expect(after.options[0].promptText).toBe('Revised condition');
  for(const key of ['definition','scope','exclusions','applicability','evidence']) expect(after[key]).toEqual(before[key]);
  expect(screen.getByLabelText('High key')).not.toBeVisible();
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


it('has no reorder controls and restores defaults without changing stored order',()=>{
 const module={...createModule(7),name:'Ordered module',selectedOption:'low'};
 const builtin={...module,order:0,selectedOption:'high'};
 const onChange=vi.fn();
 render(<ModuleEditor module={module} builtin={builtin} onChange={onChange} onRemove={()=>{}}/>);
 fireEvent.click(screen.getByText('Edit'));
 fireEvent.click(screen.getByText('Advanced'));
 expect(screen.queryAllByRole('button',{name:/Move .* (up|down)/i})).toHaveLength(0);
 expect(screen.queryByRole('button',{name:/^(Up|Down)$/})).not.toBeInTheDocument();
 expect(screen.getByRole('combobox',{name:'Condition for Ordered module'})).toHaveValue('low');
 fireEvent.click(screen.getByRole('button',{name:'Restore defaults'}));
 expect(onChange).toHaveBeenCalledWith({...builtin,order:7,revision:module.revision+1});
});
