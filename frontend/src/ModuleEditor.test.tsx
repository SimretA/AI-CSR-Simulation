import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { useState } from 'react';
import { ModuleEditor } from './ModuleEditor';
import { createModule } from './configuration';
import type { Module } from './types';
function Harness({runtime=false}:{runtime?:boolean}) {
 const [module,setModule]=useState<Module>(()=>createModule(0,runtime?'runtime':'prompt'));
 return <><ModuleEditor module={module} index={0} count={1} onChange={setModule} onMove={()=>{}}/><output data-testid="state">{JSON.stringify(module)}</output></>;
}
const state=()=>JSON.parse(screen.getByTestId('state').textContent!) as Module;
describe('behavioral module card', () => {
 it('offers a switch, a condition and the instruction text of each condition, and nothing else',()=>{
  render(<Harness/>);
  const before=state();
  expect(screen.getByRole('checkbox',{name:'Enable Custom module'})).toBeVisible();
  expect(screen.getByRole('combobox',{name:'Condition for Custom module'})).toBeVisible();
  expect(within(screen.getByRole('group',{name:'High'})).getByLabelText('Prompt')).not.toBeVisible(); // collapsed until opened
  fireEvent.click(screen.getByText('Instructions'));
  expect(within(screen.getByRole('group',{name:'High'})).getByLabelText('Prompt')).toBeVisible();
  expect(within(screen.getByRole('group',{name:'Low'})).getByLabelText('Prompt')).toBeVisible();
  // No structural, provenance or identity controls: those stay in the data and are not editable here.
  for(const label of ['Module name','Behavioral definition','Scope','Exclusions','Evidence limitations','High key','High label'])expect(screen.queryByLabelText(label)).not.toBeInTheDocument();
  for(const name of [/Add/,/Remove/,/Restore/])expect(screen.queryByRole('button',{name})).not.toBeInTheDocument();
  expect(document.querySelectorAll('details')).toHaveLength(1);
  expect(screen.queryByText(/Stable ID|Revision/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('checkbox',{name:'Enable Custom module'}));
  fireEvent.change(screen.getByRole('combobox',{name:'Condition for Custom module'}),{target:{value:'low'}});
  fireEvent.change(within(screen.getByRole('group',{name:'Low'})).getByLabelText('Prompt'),{target:{value:'Ask one relevant question at a time.'}});
  const after=state();
  expect(after).toMatchObject({enabled:true,selectedOption:'low'});
  expect(after.options[1].promptText).toBe('Ask one relevant question at a time.');
  // Everything the card does not show is carried through unchanged.
  for(const key of ['id','name','definition','scope','exclusions','applicability','kind','order','evidence'] as const)expect(after[key]).toEqual(before[key]);
  expect(after.options.map(option=>[option.key,option.label])).toEqual(before.options.map(option=>[option.key,option.label]));
 });
 it('edits the display delay of a runtime module separately from prompts',()=>{
  render(<Harness runtime/>); fireEvent.click(screen.getByText('Delay'));
  fireEvent.change(within(screen.getByRole('group',{name:'High'})).getByLabelText('Target delay (ms)'),{target:{value:'3500'}});
  expect(state().options[0].runtime!.targetDelayMs).toBe(3500);
  expect(screen.queryByLabelText('Prompt')).not.toBeInTheDocument();
 });
});
