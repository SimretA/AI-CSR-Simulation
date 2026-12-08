import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { StackPanel } from './StackPanel';
import { activeConditions, conditionLabel, createModule, hiddenSettings, policyStatus, reorderModules, reviseConfiguration, standardize, unifyPolicy } from './configuration';
import { configuration } from './test/fixtures';
import type { Configuration, FailureRecovery, Module } from './types';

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
 it('shows the areas in prompt order, each with its question, with Add module closing the behavioral modules',()=>{
  setup();
  const follows=(first:Element,second:Element)=>Boolean(first.compareDocumentPosition(second)&Node.DOCUMENT_POSITION_FOLLOWING);
  const scenario=document.querySelector('.scenario-overview')!;const policy=document.querySelector('.policy-editor')!;
  const firstCard=screen.getAllByRole('article')[0];
  expect([follows(scenario,policy),follows(policy,firstCard)]).toEqual([true,true]);
  expect(screen.getAllByRole('heading',{level:3}).map(heading=>heading.textContent)).toEqual(['1Customer Scenario','2CSR Case Record','3Searchable Records','4CSR Policy','5Behavioral Modules']);
  expect([...document.querySelectorAll('.layer-heading > span')].map(node=>node.textContent)).toEqual(['What does the customer want?','What is already on file?','What can the agent look up?','What rules must the agent follow?','How does the agent communicate?']);
  // The defaults of this fixture define no failures, so the behavioral modules are the last area here; the Failures area has its own tests below.
  expect(document.querySelector('.stack-scroll')!.lastElementChild).toBe(firstCard.closest('.stack-layer'));
  // The one extra entry point is Add module, last in the behavioral modules. No advanced area, base prompt editor or built-in offers.
  expect(firstCard.closest('.stack-layer')!.lastElementChild).toBe(screen.getByRole('button',{name:'Add module'}));
  expect(document.querySelector('.advanced-settings, .base-editor')).toBeNull();
  expect(screen.queryByText(/Advanced|Base prompt|Add built-in|Module name|Remove/)).not.toBeInTheDocument();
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
 it('lists CSR expertise as an ordinary module card and reorders it with the others',()=>{
  const initial=defaults();
  render(<Harness initial={initial}/>);
  // No area of its own: the expertise card is inside the behavioral module list at its prompt position.
  expect(screen.getAllByRole('heading',{level:3}).map(heading=>heading.textContent)).toEqual(['1Customer Scenario','2CSR Case Record','3Searchable Records','4CSR Policy','5Behavioral Modules']);
  expect(document.querySelectorAll('.stack-layer')).toHaveLength(5);
  expect(visibleOrder()).toEqual(['Emotional language','CSR expertise','Small talk']);
  const card=screen.getByRole('article',{name:'CSR expertise'});const layer=card.closest('.stack-layer') as HTMLElement;
  expect(card.parentElement).toBe(document.querySelector('.module-list'));
  expect(layer.lastElementChild).toBe(screen.getByRole('button',{name:'Add module'})); // Add module stays after every card
  // Exactly the controls of any built-in module: switch, condition, instructions and the two arrows.
  expect(within(card).getAllByRole('button').map(button=>button.getAttribute('aria-label'))).toEqual(['Move CSR expertise up','Move CSR expertise down']);
  expect([...card.querySelectorAll('summary')].map(node=>node.textContent)).toEqual(['Instructions']);
  expect(within(card).getByRole('checkbox',{name:'Enable CSR expertise'})).not.toBeChecked(); // off unless switched on
  expect(document.querySelector('.stack-panel')).not.toHaveTextContent(/Separate from Competence language|How capably/);
  // Its arrows move it within the one prompt order, and nothing else about it changes.
  fireEvent.click(screen.getByRole('button',{name:'Move CSR expertise down'}));
  expect(visibleOrder()).toEqual(['Emotional language','Small talk','CSR expertise']);
  expect(Object.fromEntries(state().modules.map(module=>[module.name,module.order]))).toEqual({'Emotional language':0,'Small talk':1,'CSR expertise':2});
  expect(screen.getByRole('button',{name:'Move CSR expertise down'})).toBeDisabled();
  fireEvent.click(screen.getByRole('button',{name:'Move CSR expertise up'}));fireEvent.click(screen.getByRole('button',{name:'Move CSR expertise up'}));
  expect(visibleOrder()).toEqual(['CSR expertise','Emotional language','Small talk']);
  const {order:_order,revision:_revision,...moved}=state().modules.find(module=>module.id==='csr-expertise')!;
  const {order:_o,revision:_r,...original}=initial.modules[1];
  expect(moved).toEqual(original);
  // High or Low is chosen on the card, and choosing it changes no other module.
  fireEvent.click(screen.getByRole('checkbox',{name:'Enable CSR expertise'}));
  fireEvent.change(screen.getByRole('combobox',{name:'Condition for CSR expertise'}),{target:{value:'low'}});
  expect(state().modules.map(module=>[module.name,module.enabled,module.selectedOption,module.order])).toEqual([['CSR expertise',true,'low',0],['Emotional language',false,'high',1],['Small talk',false,'high',2]]);
  expect(hiddenSettings(state(),initial)).toEqual(hiddenSettings(initial,initial)); // it has a card, so switching it on adds no unseen setting
 });
 it('names a missing expertise module like any other missing built-in, and adds it switched off only on request',()=>{
  const older={...defaults(),modules:defaults().modules.filter(module=>module.id!=='csr-expertise')};const before=JSON.stringify(older);
  render(<Harness initial={older} defaults={defaults()}/>);
  expect(visibleOrder()).toEqual(['Emotional language','Small talk']);
  expect(screen.getByRole('status',{name:'Settings not shown on this screen'})).toHaveTextContent('The standard module "CSR expertise" is missing.');
  expect(JSON.stringify(state())).toBe(before); // opening the draft adds nothing to it
  const result=standardize(older,defaults());
  expect(result.modules.map(module=>[module.name,module.enabled,module.order])).toEqual([['Emotional language',false,0],['Small talk',false,2],['CSR expertise',false,3]]);
  expect(result.modules.slice(0,2)).toEqual(older.modules);
  expect(hiddenSettings(result,defaults()).join(' ')).not.toMatch(/missing/);
 });
});
describe('custom modules',()=>{
 const defaults=():Configuration=>({...configuration(),scenario:{...configuration().scenario,policies:'',requiredInformation:'',permittedAssistance:''},modules:[named(0,'Emotional language'),named(1,'CSR expertise',{id:'csr-expertise'}),named(2,'Small talk')]});
 const custom=()=>state().modules.filter(module=>!defaults().modules.some(item=>item.id===module.id));
 it('adds a module that is switched off, opens its fields, and lets the researcher name it and define its conditions',()=>{
  const initial=defaults();
  render(<Harness initial={initial}/>);
  expect(screen.queryByLabelText('Module name')).not.toBeInTheDocument(); // built-in cards never show the added fields
  fireEvent.click(screen.getByRole('button',{name:'Add module'}));
  expect(state().modules.slice(0,3)).toEqual(initial.modules); // nothing else in the draft changes
  expect(custom()).toHaveLength(1);
  expect(custom()[0]).toMatchObject({name:'Custom module',kind:'prompt',enabled:false,order:3,selectedOption:'high'});
  expect(visibleOrder()).toEqual(['Emotional language','CSR expertise','Small talk','Custom module']);
  expect(screen.getAllByRole('article')[3].closest('.stack-layer')!.lastElementChild).toBe(screen.getByRole('button',{name:'Add module'})); // the button stays below the new card
  const card=()=>screen.getAllByRole('article')[3];
  expect(within(card()).getByLabelText('Module name')).toBeVisible(); // a module that was just added opens for editing
  expect(screen.getAllByLabelText('Module name')).toHaveLength(1);
  fireEvent.change(within(card()).getByLabelText('Module name'),{target:{value:'Politeness'}});
  fireEvent.change(within(card()).getByLabelText('Behavioral definition',{exact:false}),{target:{value:'How formally the CSR addresses the customer.'}});
  fireEvent.change(within(within(card()).getByRole('group',{name:'High'})).getByLabelText('Condition name'),{target:{value:'Formal'}});
  fireEvent.change(within(within(card()).getByRole('group',{name:'Formal'})).getByLabelText('Prompt'),{target:{value:'Address the customer formally.'}});
  fireEvent.click(within(card()).getByRole('button',{name:'Add condition'}));
  fireEvent.change(within(within(card()).getByRole('group',{name:'New condition'})).getByLabelText('Prompt'),{target:{value:'Address the customer casually.'}});
  fireEvent.click(within(card()).getByRole('button',{name:'Remove Low condition'}));
  fireEvent.change(within(card()).getByLabelText('Scope'),{target:{value:'Forms of address only.'}});
  fireEvent.click(within(card()).getByRole('checkbox',{name:'Enable Politeness'}));
  fireEvent.change(within(card()).getByRole('combobox',{name:'Condition for Politeness'}),{target:{value:custom()[0].options[1].key}});
  expect(custom()[0]).toMatchObject({name:'Politeness',definition:'How formally the CSR addresses the customer.',scope:'Forms of address only.',enabled:true,order:3});
  expect(custom()[0].options.map(option=>[option.label,option.promptText])).toEqual([['Formal','Address the customer formally.'],['New condition','Address the customer casually.']]);
  expect(custom()[0].selectedOption).toBe(custom()[0].options[1].key);
  expect(new Set(custom()[0].options.map(option=>option.key)).size).toBe(2);
  // Every text of a custom module is on its card, so an enabled one is not an unseen setting.
  expect(hiddenSettings(state(),defaults())).toEqual([]);
  expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument();
  expect(state().modules.slice(0,3)).toEqual(initial.modules);
  // Further modules get names that tell them apart and take the next prompt positions.
  fireEvent.click(screen.getByRole('button',{name:'Add module'}));fireEvent.click(screen.getByRole('button',{name:'Add module'}));
  expect(custom().map(module=>[module.name,module.order,module.enabled])).toEqual([['Politeness',3,true],['Custom module',4,false],['Custom module 2',5,false]]);
  expect(new Set(state().modules.map(module=>module.id)).size).toBe(6);
 });
 it('keeps the last condition, and removes a custom module only after a second confirmation',()=>{
  render(<Harness initial={{...defaults(),modules:[...defaults().modules,named(3,'House style',{enabled:true,options:[{key:'only',label:'Only',promptText:'Use house style.'}],selectedOption:'only'})]}} defaults={defaults()}/>);
  const card=screen.getByRole('article',{name:'House style'});
  expect([...card.querySelectorAll('summary')].map(node=>node.textContent)).toEqual(['Edit module','Scope and constraints']); // an existing custom module stays editable
  expect(within(card).getByRole('button',{name:'Remove Only condition'})).toBeDisabled();
  fireEvent.click(within(card).getByRole('button',{name:'Remove module'}));
  expect(state().modules).toHaveLength(4);
  fireEvent.click(within(card).getByRole('button',{name:'Keep'}));
  fireEvent.click(within(card).getByRole('button',{name:'Remove module'}));
  fireEvent.click(within(card).getByRole('button',{name:'Remove'}));
  expect(state().modules).toEqual(defaults().modules);
  expect(screen.queryByRole('button',{name:/Remove/})).not.toBeInTheDocument(); // built-in modules cannot be removed
 });
});
describe('scenario: customer scenario, case record and searchable records',()=>{
 const consolidated=():Configuration=>({...configuration(),scenario:{...configuration().scenario,promptVersion:3,privateCustomerBackground:'Private stakes',searchableRecords:'Flight 12 has seats.',policies:'',requiredInformation:'',permittedAssistance:''}});
 const areas=()=>[...document.querySelectorAll('.scenario-overview')] as HTMLElement[];
 const FIELDS=['Scenario name','Customer task','Preferences and private constraints','Case record (Markdown)','Searchable records (Markdown)'];
 // A field's hint is part of its label, so labels are matched by their leading text.
 const field=(label:string)=>within(areas().find(area=>within(area).queryByLabelText(label,{exact:false}))!).getByLabelText(label,{exact:false});
 it('gives the customer scenario, the case record and the searchable records an area each, with no disclosure and no resolution criteria',()=>{
  render(<Harness initial={consolidated()}/>);
  expect(areas().map(area=>[area.querySelector('h3')!.textContent,[...area.querySelectorAll('label>span')].map(label=>label.textContent)])).toEqual([
   ['1Customer Scenario',['Scenario name','Customer task','Preferences and private constraints']],['2CSR Case Record',['Case record (Markdown)']],['3Searchable Records',['Searchable records (Markdown)']]]);
  expect(FIELDS.map(label=>(field(label) as HTMLInputElement).value)).toEqual(['Fictional test','Need help','Private stakes','Only guidance is available.','Flight 12 has seats.']);
  expect(areas().flatMap(area=>[...area.querySelectorAll('input,textarea')])).toHaveLength(5);
  expect(areas().some(area=>area.querySelector('details'))).toBe(false);
  for(const removed of ['Resolution criteria','Scenario-specific rules','Information the customer may need to supply','Available actions and alternatives'])expect(screen.queryByLabelText(removed,{exact:false})).not.toBeInTheDocument();
  expect(document.querySelector('.stack-panel')).not.toHaveTextContent('No false claims');
  // Each field says who receives it: the customer scenario never reaches the CSR, the two records are sent as written.
  expect(field('Customer task').closest('label')).toHaveTextContent('Shown to the customer, not to the CSR.');
  expect(field('Preferences and private constraints').closest('label')).toHaveTextContent('Shown only to the customer. The CSR learns it when the customer says it.');
  expect(field('Case record (Markdown)').closest('label')).toHaveTextContent('Sent to the CSR as written.');
  expect(field('Searchable records (Markdown)').closest('label')).toHaveTextContent('Static data standing in for airline systems. Sent to the CSR as written.');
  expect(screen.queryByRole('status',{name:'Settings not shown on this screen'})).not.toBeInTheDocument();
 });
 it('edits each field by itself and carries the resolution criteria through unchanged',()=>{
  const initial=consolidated();
  render(<Harness initial={initial}/>);
  const edits:[string,keyof Configuration['scenario'],string][]=[['Scenario name','name','Lost parcel'],['Customer task','customerBrief','You are the customer.'],['Preferences and private constraints','privateCustomerBackground','Must have it by Friday.'],
   ['Case record (Markdown)','facts','## Order\n\n- Parcel 42 is delayed.'],['Searchable records (Markdown)','searchableRecords','## Depot\n\n- Parcel 42 is in the depot.']];
  for(const [label,key,value] of edits) {
   const before=state().scenario;
   fireEvent.change(field(label),{target:{value}});
   expect(state().scenario).toEqual({...before,[key]:value});
  }
  expect(state().scenario).toEqual({...initial.scenario,...Object.fromEntries(edits.map(([,key,value])=>[key,value]))});
  expect(state().scenario).toMatchObject({researcherChecklist:'No false claims',promptVersion:3});
  expect({...state(),scenario:null,revision:0}).toEqual({...initial,scenario:null,revision:0});
 });
 it('leaves an earlier-format scenario as it is and says where its flight options are',()=>{
  const earlier:Configuration={...configuration(),scenario:{...configuration().scenario,promptVersion:2,policies:'',requiredInformation:'',permittedAssistance:''}};
  render(<Harness initial={earlier}/>);
  expect((field('Searchable records (Markdown)') as HTMLTextAreaElement).value).toBe('');
  expect(field('Searchable records (Markdown)').closest('label')).toHaveTextContent('This earlier-format scenario keeps its flight options in the case record; Menu > Load updated defaults brings in the four-section scenario.');
  expect(state()).toEqual(earlier); // opening the draft adds no field to it
  expect('searchableRecords' in state().scenario).toBe(false);
 });
 it('says when an earlier-format scenario also sends the customer task to the CSR',()=>{
  render(<Harness initial={configuration()}/>); // no promptVersion
  expect(field('Customer task').closest('label')).toHaveTextContent('This earlier-format scenario also sends it to the CSR.');
 });
});
describe('failures: one scripted failure, None by default, and a recovery comparison paired with Broken promise',()=>{
 const option=(key:string,label:string)=>({key,label,promptText:'Instruction for '+label});
 const failure=():Module=>({...named(0,'Failure'),selectedOption:'wrong_information',options:[option('wrong_information','Wrong information'),option('repeated_or_looped','Repeated or looped'),option('broken_promise','Broken promise')]});
 const recovery=():FailureRecovery=>({...named(1,'After the failure'),id:'failure-recovery',selectedOption:'no_way_forward',appliesTo:['broken_promise'],options:[option('no_way_forward','No way forward'),option('offer_next_step','Offer a next step')]});
 const standard=():Configuration=>({...configuration(),scenario:{...configuration().scenario,policies:'',requiredInformation:'',permittedAssistance:''},modules:[named(0,'Emotional language',{enabled:true})],failure:failure(),failureRecovery:recovery()});
 const area=()=>screen.getByRole('heading',{level:3,name:/Failures/}).closest('.stack-layer') as HTMLElement;
 const choice=(name:string)=>within(area()).getByLabelText('Condition for '+name) as HTMLSelectElement;
 const entries=(select:HTMLSelectElement)=>[...select.options].map(entry=>[entry.value,entry.textContent]);
 const unavailable=()=>{expect(choice('After the failure')).toBeDisabled();expect(entries(choice('After the failure'))).toEqual([['','Only with Broken promise']]);};
 it('is the last area, defaults to None and offers the three failures under their Code V2 identifiers',()=>{
  render(<Harness initial={standard()}/>);
  expect(screen.getAllByRole('heading',{level:3}).map(heading=>heading.textContent)).toEqual(['1Customer Scenario','2CSR Case Record','3Searchable Records','4CSR Policy','5Behavioral Modules','6Failures']);
  expect(document.querySelector('.stack-scroll')!.lastElementChild).toBe(area());
  expect(area().querySelector('.layer-heading > span')).toHaveTextContent('What goes wrong, and what follows?');
  expect(entries(choice('Failure'))).toEqual([['','None'],['wrong_information','Wrong information'],['repeated_or_looped','Repeated or looped'],['broken_promise','Broken promise']]);
  expect(choice('Failure').value).toBe('');
  // None: what follows a failure is visible, switched off, and says which failure it belongs to. Neither card has a switch or a position.
  expect(within(area()).getAllByRole('article').map(card=>card.getAttribute('aria-label'))).toEqual(['Failure','After the failure']);
  unavailable();
  expect(area()).toHaveTextContent('After the failure is the recovery comparison for Broken promise: the same failed outcome, with or without one way forward. It is switched off for None and for every other failure.');
  expect(within(area()).queryByRole('checkbox')).not.toBeInTheDocument();
  expect(within(area()).queryByRole('button',{name:/Move|Remove|Add/})).not.toBeInTheDocument();
  // The behavioral modules keep their list, their count and Add module as their last element.
  expect(screen.getByRole('button',{name:'Add module'}).closest('.stack-layer')).not.toBe(area());
  expect(document.querySelector('.count-badge')).toHaveTextContent('1 enabled');
  expect(state()).toEqual(standard());
  expect(activeConditions(state()).map(conditionLabel)).toEqual(['Emotional language: High']);
 });
 it('enables what follows the failure only while Broken promise is selected, and keeps the two recovery variants on that one failure',()=>{
  render(<Harness initial={standard()}/>);
  // The two Ability failures: the failure is on, the recovery comparison stays off and cannot be chosen.
  for(const ability of ['wrong_information','repeated_or_looped']) {
   fireEvent.change(choice('Failure'),{target:{value:ability}});
   expect(state().failure).toMatchObject({enabled:true,selectedOption:ability});
   expect(state().failureRecovery).toMatchObject({enabled:false});
   unavailable();
   expect(activeConditions(state()).map(conditionLabel)).toEqual(['Emotional language: High','Failure: '+(ability==='wrong_information'?'Wrong information':'Repeated or looped')]);
  }
  // Broken promise: the comparison is switched on with it and offers its two variants.
  fireEvent.change(choice('Failure'),{target:{value:'broken_promise'}});
  expect(state().failure).toMatchObject({enabled:true,selectedOption:'broken_promise'});
  expect(state().failureRecovery).toMatchObject({enabled:true,selectedOption:'no_way_forward'});
  expect(choice('After the failure')).toBeEnabled();
  expect(entries(choice('After the failure'))).toEqual([['no_way_forward','No way forward'],['offer_next_step','Offer a next step']]);
  expect(within(area()).queryByRole('checkbox')).not.toBeInTheDocument();
  const promise=JSON.stringify(state().failure);
  fireEvent.change(choice('After the failure'),{target:{value:'offer_next_step'}});
  expect(state().failureRecovery).toMatchObject({enabled:true,selectedOption:'offer_next_step',appliesTo:['broken_promise']});
  expect(JSON.stringify(state().failure)).toBe(promise); // the same broken promise under both variants
  expect(activeConditions(state()).map(conditionLabel)).toEqual(['Emotional language: High','Failure: Broken promise','After the failure: Offer a next step']);
  // The selection changes nothing else in the draft: scenario, policy and modules are as they were.
  expect({...state(),failure:null,failureRecovery:null,revision:0}).toEqual({...standard(),failure:null,failureRecovery:null,revision:0});
  // Leaving Broken promise switches the comparison off and keeps its variant for the next time; instructions stay editable like a module's.
  fireEvent.change(choice('Failure'),{target:{value:'wrong_information'}});
  expect(state().failureRecovery).toMatchObject({enabled:false,selectedOption:'offer_next_step'});
  unavailable();
  const card=within(area()).getByRole('article',{name:'Failure'});
  fireEvent.click(within(card).getByText('Instructions'));
  expect(within(card).getAllByLabelText('Prompt').map(node=>(node as HTMLTextAreaElement).value)).toEqual(['Instruction for Wrong information','Instruction for Repeated or looped','Instruction for Broken promise']);
  fireEvent.change(within(card).getAllByLabelText('Prompt')[0],{target:{value:'Say the flight leaves today.'}});
  expect(state().failure!.options[0]).toEqual({key:'wrong_information',label:'Wrong information',promptText:'Say the flight leaves today.'});
  expect(state().failureRecovery).toMatchObject({enabled:false});
  fireEvent.change(choice('Failure'),{target:{value:'broken_promise'}});
  expect(state().failureRecovery).toMatchObject({enabled:true,selectedOption:'offer_next_step'});
  fireEvent.change(choice('Failure'),{target:{value:''}});
  expect(state().failure).toMatchObject({enabled:false,selectedOption:'broken_promise'});
  expect(state().failureRecovery).toMatchObject({enabled:false,selectedOption:'offer_next_step'});
  unavailable();
  expect(activeConditions(state()).map(conditionLabel)).toEqual(['Emotional language: High']);
 });
 it('offers the standard failures to a draft saved before they existed and writes them into it only when one is chosen',()=>{
  const older:Configuration={...configuration(),modules:[]};
  render(<Harness initial={older} defaults={standard()}/>);
  expect(choice('Failure').value).toBe('');
  unavailable();
  expect(state()).toEqual(older);
  fireEvent.change(choice('Failure'),{target:{value:'repeated_or_looped'}});
  expect(state().failure).toMatchObject({id:'failure',enabled:true,selectedOption:'repeated_or_looped'});
  expect(state().failureRecovery).toMatchObject({id:'failure-recovery',enabled:false,appliesTo:['broken_promise']});
  fireEvent.change(choice('Failure'),{target:{value:'broken_promise'}});
  expect(state().failureRecovery).toMatchObject({id:'failure-recovery',enabled:true,selectedOption:'no_way_forward'});
 });
 it('names an active failure setting whose fixed part differs from the standard one and restores it only on request',()=>{
  const edited:Configuration={...standard(),failure:{...failure(),enabled:true,selectedOption:'broken_promise',definition:'Edited elsewhere'},failureRecovery:{...recovery(),enabled:true}};
  expect(hiddenSettings(edited,standard())).toEqual(['"Failure" has a name, definition or set of conditions that differs from the standard one.']);
  expect(hiddenSettings({...edited,failure:{...edited.failure!,enabled:false},failureRecovery:recovery()},standard())).toEqual([]);
  // Which failures the recovery comparison belongs to is not editable on the card either, so a different list is named too.
  const widened:Configuration={...standard(),failure:{...failure(),enabled:true,selectedOption:'broken_promise'},failureRecovery:{...recovery(),enabled:true,appliesTo:['broken_promise','wrong_information']}};
  expect(hiddenSettings(widened,standard())).toEqual(['"After the failure" has a name, definition or set of conditions that differs from the standard one.']);
  expect(standardize(widened,standard()).failureRecovery).toMatchObject({appliesTo:['broken_promise'],enabled:true});
  // An edited instruction is on the card, so it is neither named nor reset.
  const reworded:Configuration={...edited,failure:{...edited.failure!,options:edited.failure!.options.map(item=>({...item,promptText:'Reworded '+item.key}))}};
  const restored=standardize(reworded,standard());
  expect(restored.failure).toMatchObject({definition:failure().definition,enabled:true,selectedOption:'broken_promise'});
  expect(restored.failure!.options.map(item=>item.promptText)).toEqual(['Reworded wrong_information','Reworded repeated_or_looped','Reworded broken_promise']);
  expect(restored.failureRecovery).toEqual(edited.failureRecovery);
  expect(hiddenSettings(restored,standard())).toEqual([]);
  // A draft without failure settings gets none from Use standard settings: absent stays the None condition.
  expect('failure' in standardize({...configuration(),modules:[]},standard())).toBe(false);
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
  const active={...standard(),modules:[...standard().modules.map(module=>({...module,enabled:true,selectedOption:'low',options:module.options.map(option=>option.promptText?{...option,promptText:'Edited instruction.'}:option)})),named(4,'House style',{enabled:true})]};
  expect(hiddenSettings(active,standard())).toEqual([]); // switches, conditions, instruction text, the expertise module and custom modules are all on the screen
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
   'The standard module "Small talk" is missing.']);
  // The expertise module is a built-in too: one whose definition was edited elsewhere is named, because its card cannot show that.
  expect(hiddenSettings({...standard(),modules:standard().modules.map(module=>module.id==='csr-expertise'?{...module,enabled:true,definition:'An edited definition.'}:module)},standard())).toEqual(['"CSR expertise" has a name, definition or set of conditions that differs from the standard module.']);
  const onStandardize=vi.fn();
  render(<Harness initial={draft} defaults={standard()} onStandardize={onStandardize}/>);
  expect(within(notice()!).getAllByRole('listitem')).toHaveLength(5);
  expect(notice()).not.toHaveTextContent(/expertise|House style/); // both have a card, so neither is listed as unseen
  expect(visibleOrder()).toEqual(['Emotional language','CSR expertise','House style','Response speed']); // one list, in the draft's own prompt order
  expect(screen.getByRole('checkbox',{name:'Enable CSR expertise'})).toBeChecked();expect(screen.getByRole('combobox',{name:'Condition for CSR expertise'})).toHaveValue('low');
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
  // The expertise condition and the custom module have cards of their own: they are left exactly as they were.
  expect(byName['CSR expertise']).toEqual(draft.modules[1]);
  expect(byName['House style']).toEqual(draft.modules[2]);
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
