import { useState } from 'react';
import { addedModule, failurePatch, failureSettings, hiddenSettings, isCustomModule, recoveryApplies, reorderModules } from './configuration';
import type { Configuration, Defaults, Module, Scenario } from './types';
import { Field, TextField } from './fields';
import { ModuleEditor } from './ModuleEditor';
import { PolicyEditor } from './PolicyEditor';
interface Props {draft:Configuration;defaults:Defaults;onChange:(patch:Partial<Configuration>)=>void;onStandardize?:()=>void;busy?:boolean}
/** The draft configuration as six areas, in the order the CSR prompt is assembled. Four hold the scenario: the customer scenario
 *  (what the customer wants; never sent to the CSR), the CSR case record (what is already on file), the searchable records (what a
 *  lookup returns) and the shared CSR policy (what rules the agent must follow). Then the behavioral modules (how the agent
 *  communicates): every module of the draft, built-in or researcher-made, in one list in prompt order, ending with Add module.
 *  Last, Failures: one scripted failure, None by default, and what the agent does after it, which is available only with the
 *  failure it is paired with. Everything else a configuration can
 *  carry has no control here; if a draft carries such a setting anyway, it is named at the top so it cannot act as an unseen
 *  experimental variable. */
export function StackPanel({draft,defaults,onChange,onStandardize,busy=false}:Props) {
 const [added,setAdded]=useState<string|null>(null);
 const behavioral=[...draft.modules].sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id));
 const update=(module:Module)=>onChange({modules:draft.modules.map(current=>current.id===module.id?module:current)});
 const addModule=()=>{const module=addedModule(draft.modules);setAdded(module.id);onChange({modules:[...draft.modules,module]});};
 const scenario=draft.scenario;
 const setScenario=(patch:Partial<Scenario>)=>onChange({scenario:{...scenario,...patch}});
 const hidden=hiddenSettings(draft,defaults.configuration);
 const failures=failureSettings(draft,defaults.configuration);
 // The recovery comparison belongs to the failures it names (every failure in the defaults); with None it stays switched off.
 const paired=failures?(failures.recovery.appliesTo??[]).map(key=>failures.failure.options.find(option=>option.key===key)?.label??key).join(' or '):'';
 const recoveryOn=failures?recoveryApplies(failures.failure,failures.recovery):false;
 return <section className="panel stack-panel" aria-labelledby="stack-heading">
  <div className="panel-title"><div><span className="panel-index">DRAFT</span><h2 id="stack-heading">Module stack</h2></div><span className="count-badge">{draft.modules.filter(m=>m.enabled).length} enabled</span></div>
  <div className="panel-scroll stack-scroll">
   {hidden.length>0&&<div className="hidden-settings" role="status" aria-label="Settings not shown on this screen">
    <p><strong>This draft has settings that this screen does not show.</strong> They still apply to new conversations:</p>
    <ul>{hidden.map(item=><li key={item}>{item}</li>)}</ul>
    {onStandardize&&<p><button type="button" className="text-button" onClick={onStandardize} disabled={busy}>Use standard settings</button> A copy of this draft is saved first. View Prompt shows the full text either way.</p>}
   </div>}
   <section className="stack-layer scenario-overview" aria-labelledby="customer-heading">
    <div className="layer-heading"><h3 id="customer-heading"><span className="layer-number" aria-hidden="true">1</span>Customer Scenario</h3><span>What does the customer want?</span></div>
    <TextField label="Scenario name" value={scenario.name} onChange={name=>setScenario({name})}/>
    <Field label="Customer task" value={scenario.customerBrief} onChange={customerBrief=>setScenario({customerBrief})} rows={3} hint={scenario.promptVersion==null?'Shown to the customer. This earlier-format scenario also sends it to the CSR.':'Shown to the customer, not to the CSR.'}/>
    <Field label="Preferences and private constraints" value={scenario.privateCustomerBackground??''} onChange={privateCustomerBackground=>setScenario({privateCustomerBackground})} rows={5} hint="Shown only to the customer. The CSR learns it when the customer says it."/>
   </section>
   <section className="stack-layer scenario-overview" aria-labelledby="record-heading">
    <div className="layer-heading"><h3 id="record-heading"><span className="layer-number" aria-hidden="true">2</span>CSR Case Record</h3><span>What is already on file?</span></div>
    <Field label="Case record (Markdown)" value={scenario.facts} onChange={facts=>setScenario({facts})} rows={8} hint="Sent to the CSR as written."/>
   </section>
   <section className="stack-layer scenario-overview" aria-labelledby="records-heading">
    <div className="layer-heading"><h3 id="records-heading"><span className="layer-number" aria-hidden="true">3</span>Searchable Records</h3><span>What can the agent look up?</span></div>
    <Field label="Searchable records (Markdown)" value={scenario.searchableRecords??''} onChange={searchableRecords=>setScenario({searchableRecords})} rows={6} hint={scenario.promptVersion===3?'Static data standing in for airline systems. Sent to the CSR as written.':'Static data standing in for airline systems. This earlier-format scenario keeps its flight options in the case record; Menu > Load updated defaults brings in the four-section scenario.'}/>
   </section>
   <PolicyEditor number={4} value={draft.policyText??''} defaultValue={defaults.configuration.policyText??null} onChange={policyText=>onChange({policyText})}/>
   <section className="stack-layer" aria-labelledby="modules-heading">
    <div className="layer-heading"><h3 id="modules-heading"><span className="layer-number" aria-hidden="true">5</span>Behavioral Modules</h3><span>How does the agent communicate?</span></div>
    <div className="module-list">{behavioral.map((module,index)=><ModuleEditor key={module.id} module={module} index={index} count={behavioral.length} onChange={update} onMove={direction=>onChange({modules:reorderModules(draft.modules,module.id,direction)})}
     {...(isCustomModule(module,defaults.configuration)?{custom:true,defaultOpen:module.id===added,onRemove:()=>onChange({modules:draft.modules.filter(current=>current.id!==module.id)})}:{})}/>)}</div>
    <button type="button" className="add-module" onClick={addModule}><span aria-hidden="true">+</span> Add module</button>
   </section>
   {failures&&<section className="stack-layer" aria-labelledby="failures-heading">
    <div className="layer-heading"><h3 id="failures-heading"><span className="layer-number" aria-hidden="true">6</span>Failures</h3><span>What goes wrong, and what follows?</span></div>
    <div className="failure-list">
     <ModuleEditor module={failures.failure} offLabel="None" onChange={failure=>onChange(failurePatch(failure,failures.recovery))}/>
     <ModuleEditor module={failures.recovery} linked unavailable={recoveryOn?undefined:'Only with '+paired} onChange={changed=>onChange({failure:failures.failure,failureRecovery:{...failures.recovery,...changed}})}/>
    </div>
    <p className="help">After the failure is the recovery comparison for {paired}: once that failure is complete, either no way forward or one concrete next step. It is switched off only when Failure is None.</p>
   </section>}
  </div>
  <div className="draft-footnote">Used for the next conversation</div>
 </section>;
}
