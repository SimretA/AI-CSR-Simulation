import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { StackPanel } from './StackPanel';
import { createModule, hiddenSettings, policyStatus, reorderModules, reviseConfiguration, standardize, unifyPolicy } from './configuration';
import { configuration } from './test/fixtures';
import type { Configuration, Module } from './types';

function named(order:number,name:string,patch:Partial<Module>={}):Module { return {...createModule(order),id:name.toLowerCase().replace(/\s+/g,'-'),name,...patch}; }
function Harness({initial,defaults=initial,onStandardize}:{initial:Configuration;defaults?:Configuration;onStandardize?:()=>void}) {
 const [draft,setDraft]=useState(initial);
 return <><StackPanel draft={draft} defaults={{configuration:defaults,scenarios:[defaults.scenario]}} onChange={patch=>setDraft(current=>reviseConfiguration(current,patch))} onStandardize={onStandardize}/><output data-testid="state">{JSON.stringify(draft)}</output></>;
}
const state=()=>JSON.parse(screen.getByTestId('state').textContent!) as Configuration;
const visibleOrder=()=>screen.getAllByRole('article').map(article=>article.getAttribute('aria-label'));

describe('prompt module reordering', () => {
 const setup=()=>{
  const draft={...configuration(),modules:[named(0,'Self reference'),named(1,'Competence language',{enabled:true,selectedOption:'low'}),named(2,'Emotional language',{enabled:true,selectedOption:'high'})]};
  render(<Harness initial={draft}/>);
  return draft;
 };
 it('shows three areas in order, each with its question, and nothing after the behavioral modules',()=>{
  setup();
  const follows=(first:Element,second:Element)=>Boolean(first.compareDocumentPosition(second)&Node.DOCUMENT_POSITION_FOLLOWING);
  const scenario=document.querySelector('.scenario-overview')!;const policy=document.querySelector('.policy-editor')!;
  const firstCard=screen.getAllByRole('article')[0];
  expect([follows(scenario,policy),follows(policy,firstCard)]).toEqual([true,true]);
  expect(screen.getAllByRole('heading',{level:3}).map(heading=>heading.textContent)).toEqual(['1Scenario','2CSR Policy','3Behavioral Modules']);
  expect([...document.querySelectorAll('.layer-heading > span')].map(node=>node.textContent)).toEqual(['What happened?','What rules must the agent follow?','How does the agent communicate?']);
  expect(document.querySelector('.stack-scroll')!.lastElementChild).toBe(firstCard.closest('.stack-layer'));
  // No entry point to anything else: no advanced area, base prompt editor or module-adding control.
  expect(document.querySelector('.advanced-settings, .base-editor, .add-module')).toBeNull();
  expect(screen.queryByText(/Advanced|Base prompt|Add module|Add built-in/)).not.toBeInTheDocument();
  expect([...new Set([...document.querySelectorAll('.stack-panel summary')].map(node=>node.textContent))]).toEqual(['Preview','Instructions']);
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

const POLICY='# Test policy\n\n## General Rules\n\n- Confirm before **changing** a reservation.\n- Never invent a flight.\n\n## Escalation\n\nSay it is not available in this chat.';
describe('CSR policy: one shared Markdown document',()=>{
 const defaults=():Configuration=>({...configuration(),policyText:POLICY,modules:[named(0,'Emotional language'),named(1,'CSR expertise',{id:'csr-expertise'}),named(2,'Small talk')]});
 const area=()=>screen.getByLabelText('CSR policy (Markdown)').closest('.policy-editor') as HTMLElement;
 it('is a single text field with no switch, condition or position of its own',()=>{
  const initial=defaults();
  render(<Harness initial={initial}/>);
  const editor=screen.getByLabelText('CSR policy (Markdown)');
  expect(editor).toHaveValue(POLICY);
  expect(within(area()).getByText('One Markdown document, identical in every condition.')).toBeInTheDocument();
  for(const role of ['checkbox','combobox','article'])expect(within(area()).queryByRole(role)).not.toBeInTheDocument();
  expect(within(area()).queryByRole('button',{name:/Move|Enable/})).not.toBeInTheDocument();
  expect(within(area()).getByRole('status')).toHaveTextContent('3 sections');
  expect(within(area()).getByRole('button',{name:'Reset to default policy'})).toBeDisabled(); // nothing to reset while it equals the default
  fireEvent.change(editor,{target:{value:'## Refunds\n\nNo refunds in this chat.'}});
  expect(state().policyText).toBe('## Refunds\n\nNo refunds in this chat.');
  expect(within(area()).getByRole('status')).toHaveTextContent('1 section · 36 characters · auto-saved');
  // Editing the policy touches nothing else in the draft.
  expect(state().scenario).toEqual(initial.scenario);expect(state().modules).toEqual(initial.modules);expect(state().basePrompt).toBe(initial.basePrompt);
 });
 it('resets only the policy to the default, and the reset can be undone',()=>{
  const initial={...defaults(),basePrompt:'My role statement.',policyText:'## My rules\n\nCustom policy.',scenario:{...defaults().scenario,facts:'My facts.'}};
  render(<Harness initial={initial} defaults={defaults()}/>);
  fireEvent.click(within(area()).getByRole('button',{name:'Reset to default policy'}));
  expect(state().policyText).toBe(POLICY);
  expect(state().basePrompt).toBe('My role statement.');expect(state().scenario.facts).toBe('My facts.');expect(state().modules).toEqual(initial.modules);
  fireEvent.click(within(area()).getByRole('button',{name:'Undo reset'}));
  expect(state().policyText).toBe('## My rules\n\nCustom policy.');
  // Typing after a reset keeps the new text; the undo offer ends because it would discard that typing.
  fireEvent.click(within(area()).getByRole('button',{name:'Reset to default policy'}));
  fireEvent.change(screen.getByLabelText('CSR policy (Markdown)'),{target:{value:POLICY+'\n\n## Added'}});
  expect(within(area()).queryByRole('button',{name:'Undo reset'})).not.toBeInTheDocument();
  expect(within(area()).getByRole('button',{name:'Reset to default policy'})).toBeEnabled();
 });
 it('previews the structure and says when the policy is empty',()=>{
  render(<Harness initial={defaults()}/>);
  const preview=area().querySelector('.markdown-preview') as HTMLElement;
  expect(within(preview).getAllByRole('heading').map(heading=>heading.textContent)).toEqual(['Test policy','General Rules','Escalation']);
  expect(within(preview).getAllByRole('listitem').map(item=>item.textContent)).toEqual(['Confirm before changing a reservation.','Never invent a flight.']);
  expect(within(preview).getByText('changing').tagName).toBe('STRONG');
  expect(area().querySelector('.policy-preview')).not.toHaveAttribute('open'); // optional, collapsed by default
  fireEvent.change(screen.getByLabelText('CSR policy (Markdown)'),{target:{value:'<script>alert(1)</script>'}});
  expect(preview.querySelector('script')).toBeNull();expect(preview).toHaveTextContent('<script>alert(1)</script>');
  fireEvent.change(screen.getByLabelText('CSR policy (Markdown)'),{target:{value:'  '}});
  expect(within(area()).getByRole('status')).toHaveTextContent('Empty: the prompt will have no policy section');
  expect(within(preview).getByText('Nothing to preview yet.')).toBeInTheDocument();
 });
 it('shows no card for the experimental expertise module, keeps it in the data and reorders the listed modules past it',()=>{
  render(<Harness initial={defaults()}/>);
  expect(screen.queryByRole('article',{name:'CSR expertise'})).not.toBeInTheDocument();
  expect(visibleOrder()).toEqual(['Emotional language','Small talk']);
  expect(document.querySelector('.stack-panel')).not.toHaveTextContent(/expertise/i); // disabled, so it is not an active unseen setting
  expect(screen.getByRole('button',{name:'Move Emotional language up'})).toBeDisabled();
  fireEvent.click(screen.getByRole('button',{name:'Move Small talk up'}));
  expect(Object.fromEntries(state().modules.map(module=>[module.name,module.order]))).toEqual({'Small talk':0,'CSR expertise':1,'Emotional language':2});
  expect(state().modules.find(module=>module.id==='csr-expertise')).toMatchObject({enabled:false,selectedOption:'high'});
 });
});
describe('scenario: name, customer task and case record',()=>{
 const consolidated=():Configuration=>({...configuration(),scenario:{...configuration().scenario,promptVersion:2,privateCustomerBackground:'Private stakes',policies:'',requiredInformation:'',permittedAssistance:''}});
 const area=()=>document.querySelector('.scenario-overview') as HTMLElement;
 // A field's hint is part of its label, so labels are matched by their leading text.
 const field=(label:string)=>within(area()).getByLabelText(label,{exact:false});
 it('shows exactly three fields, with no disclosure and no researcher-only field',()=>{
  render(<Harness initial={consolidated()}/>);
  expect([...area().querySelectorAll('label>span')].map(label=>label.textContent)).toEqual(['Scenario name','Customer task','Case record (Markdown)']);
  expect(['Scenario name','Customer task','Case record (Markdown)'].map(label=>(field(label) as HTMLInputElement).value)).toEqual(['Fictional test','Need help','Only guidance is available.']);
  expect(area().querySelectorAll('input,textarea')).toHaveLength(3);
  expect(area().querySelector('details')).toBeNull();
  for(const removed of ['Private customer background','Resolution criteria','Scenario-specific rules','Information the customer may need to supply','Available actions and alternatives'])expect(screen.queryByLabelText(removed,{exact:false})).not.toBeInTheDocument();
  expect(document.querySelector('.stack-panel')).not.toHaveTextContent('Private stakes');expect(document.querySelector('.stack-panel')).not.toHaveTextContent('No false claims');
  expect(field('Customer task').closest('label')).toHaveTextContent('Shown to the customer, not to the CSR.');
  expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument();
 });
 it('edits the three fields and carries the private background and resolution criteria through unchanged',()=>{
  const initial=consolidated();
  render(<Harness initial={initial}/>);
  const edits:[string,keyof Configuration['scenario'],string][]=[['Scenario name','name','Lost parcel'],['Customer task','customerBrief','You are the customer.'],['Case record (Markdown)','facts','## Order\n\n- Parcel 42 is delayed.']];
  for(const [label,,value] of edits)fireEvent.change(field(label),{target:{value}});
  expect(state().scenario).toEqual({...initial.scenario,...Object.fromEntries(edits.map(([,key,value])=>[key,value]))});
  expect(state().scenario).toMatchObject({privateCustomerBackground:'Private stakes',researcherChecklist:'No false claims',promptVersion:2});
  expect({...state(),scenario:null,revision:0}).toEqual({...initial,scenario:null,revision:0});
 });
 it('says when an earlier-format scenario also sends the customer task to the CSR',()=>{
  render(<Harness initial={configuration()}/>); // no promptVersion
  expect(field('Customer task').closest('label')).toHaveTextContent('This earlier-format scenario also sends it to the CSR.');
 });
});
describe('settings that have no control on the screen',()=>{
 const standard=():Configuration=>({...configuration(),basePrompt:'Standard role statement.',scenario:{...configuration().scenario,promptVersion:2,privateCustomerBackground:'Private stakes',policies:'',requiredInformation:'',permittedAssistance:''},
  modules:[named(0,'Emotional language'),named(1,'Small talk'),named(2,'CSR expertise',{id:'csr-expertise'}),named(3,'Response speed',{kind:'runtime',options:[{key:'high',label:'Fast',runtime:{targetDelayMs:2000}},{key:'low',label:'Slow',runtime:{targetDelayMs:8000}}]})]});
 const older=():Configuration=>{const base=standard();return {...base,name:'Older study',basePrompt:'My own role statement with extra rules.',policyText:'## My policy\n\nCustom.',
  scenario:{...base.scenario,facts:'Booking 42.  ',requiredInformation:' Order number ',permittedAssistance:'Explain steps'},
  modules:[{...base.modules[0],enabled:true,selectedOption:'low',definition:'An edited definition.',options:[{key:'high',label:'High',promptText:'My High wording.'},{key:'low',label:'Low',promptText:'My Low wording.'}]},
   {...base.modules[2],enabled:true,selectedOption:'low',order:1},named(2,'House style',{enabled:true}),{...base.modules[3],order:3}]};}; // Small talk is missing
 const notice=()=>screen.queryByRole('status',{name:'Settings not shown on this screen'});
 it('finds nothing in a draft made from the defaults, including when listed modules are switched on',()=>{
  expect(hiddenSettings(standard(),standard())).toEqual([]);
  const active={...standard(),modules:standard().modules.map(module=>module.id==='csr-expertise'?module:{...module,enabled:true,selectedOption:'low',options:module.options.map(option=>option.promptText?{...option,promptText:'Edited instruction.'}:option)})};
  expect(hiddenSettings(active,standard())).toEqual([]); // switches, conditions and instruction text are all on the screen
  render(<Harness initial={standard()}/>);
  expect(notice()).not.toBeInTheDocument();
 });
 it('names every active setting an older configuration carries, without changing it',()=>{
  const draft=older();const before=JSON.stringify(draft);
  expect(hiddenSettings(draft,standard())).toEqual([
   'The base prompt differs from the standard one.',
   'The earlier scenario field "Information the customer may need to supply" holds text.',
   'The earlier scenario field "Available actions and alternatives" holds text.',
   '"Emotional language" has a name, definition or set of conditions that differs from the standard module.',
   'The experimental module "CSR expertise" is enabled (Low).',
   'The custom module "House style" is enabled (High).',
   'The standard module "Small talk" is missing.']);
  const onStandardize=vi.fn();
  render(<Harness initial={draft} defaults={standard()} onStandardize={onStandardize}/>);
  expect(within(notice()!).getAllByRole('listitem')).toHaveLength(7);
  expect(notice()).toHaveTextContent('The experimental module "CSR expertise" is enabled (Low).');
  expect(visibleOrder()).toEqual(['Emotional language','Response speed']); // neither the expertise module nor the custom module gets a card
  expect(JSON.stringify(state())).toBe(before); // showing the draft converts nothing
  fireEvent.click(within(notice()!).getByRole('button',{name:'Use standard settings'}));
  expect(onStandardize).toHaveBeenCalledTimes(1);
  expect(JSON.stringify(state())).toBe(before); // the panel itself never rewrites the draft
 });
 it('ignores settings that are present but switched off',()=>{
  const draft={...older(),basePrompt:standard().basePrompt,scenario:standard().scenario,modules:[...older().modules.map(module=>({...module,enabled:false})),standard().modules[1]]};
  expect(hiddenSettings(draft,standard())).toEqual([]);
 });
 it('returns to standard settings without deleting anything',()=>{
  const draft=older();const before=JSON.stringify(draft);
  const result=standardize(draft,standard());
  expect(JSON.stringify(draft)).toBe(before);
  expect(hiddenSettings(result,standard())).toEqual([]);
  expect(result.basePrompt).toBe('Standard role statement.');
  // Earlier scenario text is moved into the case record under headings, never dropped.
  expect(result.scenario).toEqual({...draft.scenario,facts:'Booking 42.\n\n## Information the customer may need to supply\n\nOrder number\n\n## Available actions and alternatives\n\nExplain steps',policies:'',requiredInformation:'',permittedAssistance:''});
  // What the screen shows is kept exactly: name, policy, customer task, private background, resolution criteria.
  expect(result).toMatchObject({name:'Older study',policyText:'## My policy\n\nCustom.',revision:draft.revision+1});
  expect(result.scenario).toMatchObject({customerBrief:draft.scenario.customerBrief,privateCustomerBackground:'Private stakes',researcherChecklist:draft.scenario.researcherChecklist});
  const byName=Object.fromEntries(result.modules.map(module=>[module.name,module]));
  // The edited built-in module gets its standard definition back but keeps its switch, condition, position and instruction wording.
  expect(byName['Emotional language']).toMatchObject({enabled:true,selectedOption:'low',order:0,definition:standard().modules[0].definition});
  expect(byName['Emotional language'].options.map(option=>option.promptText)).toEqual(['My High wording.','My Low wording.']);
  // Modules without a card are switched off and kept.
  expect(byName['CSR expertise']).toMatchObject({enabled:false,selectedOption:'low',order:1});
  expect(byName['House style']).toMatchObject({enabled:false,order:2});
  expect(byName['Response speed']).toEqual(draft.modules[3]); // already standard: untouched
  expect(byName['Small talk']).toMatchObject({enabled:false,order:4}); // the missing standard module is added, switched off
  expect(result.modules).toHaveLength(5);
  // Applying it again changes nothing but the revision counter.
  expect({...standardize(result,standard()),revision:0}).toEqual({...result,revision:0});
  expect({...standardize(standard(),standard()),revision:0}).toEqual({...standard(),revision:0});
 });
});
describe('configurations saved in the earlier policy format',()=>{
 const legacy=():Configuration=>{const {policyText:_unused,...rest}=configuration();return rest;};
 it('carries the rules that were in effect into one document instead of replacing them with defaults',()=>{
  const saved:Configuration={...legacy(),scenario:{...legacy().scenario,policies:' No transactions. ',csrPolicy:{version:1,enabled:true,entries:[{id:'refunds',title:'Refund eligibility',text:'Unknown; do not offer.'},{id:'blank',title:'Unused topic',text:'  '}]}}};
  const before=JSON.stringify(saved);
  const converted=unifyPolicy(saved);
  expect(converted.policyText).toBe('## Scenario rules\n\nNo transactions.\n\n## Refund eligibility\n\nUnknown; do not offer.');
  expect(converted.scenario).toEqual({...legacy().scenario,policies:''});
  expect({...converted,scenario:null,policyText:null}).toEqual({...saved,scenario:null,policyText:null});
  expect(JSON.stringify(saved)).toBe(before); // the saved record itself is never modified
  expect(unifyPolicy(converted)).toBe(converted);
 });
 it('leaves out a topic layer that was switched off and tolerates a configuration with no rules at all',()=>{
  const off:Configuration={...legacy(),scenario:{...legacy().scenario,csrPolicy:{version:1,enabled:false,entries:[{id:'refunds',title:'Refund eligibility',text:'Unknown.'}]}}};
  expect(unifyPolicy(off).policyText).toBe('## Scenario rules\n\nNo transactions.');
  expect(unifyPolicy({...legacy(),scenario:{...legacy().scenario,policies:''}}).policyText).toBe('');
 });
 it('describes how each format carries its policy',()=>{
  expect(policyStatus(configuration()).label).toBe('Unified policy');
  expect(policyStatus({...configuration(),policyText:' '}).label).toBe('Empty policy');
  expect(policyStatus(legacy()).label).toBe('Not present');
  expect(policyStatus({...legacy(),scenario:{...legacy().scenario,csrPolicy:{version:1,enabled:true,entries:[]}}}).label).toBe('On');
  expect(policyStatus({...legacy(),scenario:{...legacy().scenario,csrPolicy:{version:1,enabled:false,entries:[]}}}).label).toBe('Off');
 });
});
