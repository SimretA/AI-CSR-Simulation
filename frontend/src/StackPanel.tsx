import { clone, createModule, reorderModules } from './configuration';
import type { Configuration, CsrPolicy, Defaults, Module, Scenario } from './types';
import { Field, TextField } from './fields';
import { ModuleEditor } from './ModuleEditor';
interface Props {draft:Configuration;defaults:Defaults;onChange:(patch:Partial<Configuration>)=>void}
const scenarioFields:{key:Exclude<keyof Scenario,'id'|'name'|'promptVersion'|'privateCustomerBackground'|'csrPolicy'>;label:string;hint?:string}[]=[
 {key:'customerBrief',label:'Customer-facing task brief'},
 {key:'facts',label:'Facts available to the CSR'},
 {key:'policies',label:'Simulated service rules'},
 {key:'requiredInformation',label:'Information the customer may need to supply'},
 {key:'permittedAssistance',label:'Permitted assistance'},
 {key:'researcherChecklist',label:'Researcher-only resolution criteria',hint:'Researcher reference only. Excluded from the model prompt; these fictional fixtures are not a benchmark.'}
];
export function StackPanel({draft,defaults,onChange}:Props) {
 const ordered=[...draft.modules].sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id));
 const update=(module:Module)=>onChange({modules:draft.modules.map(current=>current.id===module.id?module:current)});
 // Built-in modules added after this draft was created (for example the exploratory expertise module) can be added without replacing the draft.
 const missing=defaults.configuration.modules.filter(module=>!draft.modules.some(current=>current.id===module.id));
 const builtinScenario=defaults.scenarios.find(s=>s.id===draft.scenario.id);
 const selectScenario=(id:string)=>{
  const next=defaults.scenarios.find(s=>s.id===id);
  if(!next||next.id===draft.scenario.id)return;
  const edited=JSON.stringify(draft.scenario)!==JSON.stringify(builtinScenario);
  if(edited&&!window.confirm(`Replace "${draft.scenario.name}" and discard your edits to its scenario details?`))return;
  onChange({scenario:clone(next)});
 };
 return <section className="panel stack-panel" aria-labelledby="stack-heading">
  <div className="panel-title"><div><span className="panel-index">DRAFT</span><h2 id="stack-heading">Module stack</h2></div><span className="count-badge">{draft.modules.filter(m=>m.enabled).length} enabled</span></div>
  <div className="panel-scroll stack-scroll">
   <div className="scenario-overview">
    {defaults.scenarios.length>1&&<label className="field scenario-picker"><span>Scenario</span><select aria-label="Scenario" value={builtinScenario?draft.scenario.id:''} onChange={e=>selectScenario(e.target.value)}>
     {!builtinScenario&&<option value="" disabled>{draft.scenario.name} (custom)</option>}
     {defaults.scenarios.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
    </select></label>}
    <h3 className="scenario-title">{draft.scenario.name}</h3>
    <p className="task-brief">{draft.scenario.customerBrief}</p>
    <details className="foundation-card scenario-details"><summary><span>Scenario details</span></summary><div className="detail-body">
     <TextField label="Scenario name" value={draft.scenario.name} onChange={name=>onChange({scenario:{...draft.scenario,name}})}/>
     {scenarioFields.map(({key,label,hint})=><Field key={key} label={label} value={draft.scenario[key]} onChange={value=>onChange({scenario:{...draft.scenario,[key]:value}})} hint={hint} rows={key==='facts'||key==='policies'?5:3}/>)}
     <details className="editor-details"><summary>Private customer background</summary><Field label="Customer-only background" value={draft.scenario.privateCustomerBackground??''} onChange={privateCustomerBackground=>onChange({scenario:{...draft.scenario,privateCustomerBackground}})} hint="Excluded from CSR instructions. Share details in customer messages only when you choose." rows={5}/></details>
    </div></details>
   </div>
   <PolicyCard scenario={draft.scenario} builtin={builtinScenario?builtinScenario.csrPolicy??null:defaults.configuration.scenario.csrPolicy??null} onChange={csrPolicy=>onChange({scenario:{...draft.scenario,csrPolicy}})}/>
   <div className="module-order-heading"><span>Behavioral modules</span><span>Prompt order, top to bottom</span></div>
   <div className="module-list">{ordered.map((module,index)=><ModuleEditor key={module.id} module={module} builtin={defaults.configuration.modules.find(m=>m.id===module.id)} index={index} count={ordered.length} onChange={update} onMove={direction=>onChange({modules:reorderModules(draft.modules,module.id,direction)})} onRemove={()=>onChange({modules:draft.modules.filter(m=>m.id!==module.id)})}/>)}</div>
   {missing.map(module=><button key={module.id} className="add-module" onClick={()=>onChange({modules:[...draft.modules,{...clone(module),enabled:false,order:Math.max(-1,...draft.modules.map(m=>m.order))+1}]})}><span aria-hidden="true">+</span> Add built-in module: {module.name}</button>)}
   <button className="add-module" onClick={()=>onChange({modules:[...draft.modules,createModule(Math.max(-1,...draft.modules.map(m=>m.order))+1)]})}><span aria-hidden="true">+</span> Add module</button>
  </div>
  <div className="draft-footnote">Used for the next conversation</div>
 </section>;
}
/** CSR Policy & Task Knowledge: what the CSR knows and may do, by topic. A controlled baseline kept apart from the style modules. */
function PolicyCard({scenario,builtin,onChange}:{scenario:Scenario;builtin:CsrPolicy|null;onChange:(policy:CsrPolicy)=>void}) {
 const policy=scenario.csrPolicy;
 if(!policy)return <details className="foundation-card policy-editor"><summary><span>CSR policy &amp; task knowledge</span><span className="order-tag">Not in this draft</span></summary><div className="detail-body">
  <p className="help">This draft was created before the policy layer existed, so its prompt contains the scenario details only.</p>
  {builtin&&<button className="button secondary small" onClick={()=>onChange(clone(builtin))}>Add the default policy layer</button>}
 </div></details>;
 return <details className="foundation-card policy-editor"><summary><span>CSR policy &amp; task knowledge</span><span className="order-tag">{policy.enabled?'On':'Off'}</span></summary><div className="detail-body">
  <label className="checkbox-label"><input type="checkbox" aria-label="Include CSR policy and task knowledge in the prompt" checked={policy.enabled} onChange={e=>onChange({...policy,enabled:e.target.checked})}/>Include in the prompt</label>
  <p className="help">What the CSR knows and which actions are permitted, by topic. This is a controlled baseline: the same text is sent in every behavioral condition, as its own prompt section after the scenario and before the modules, and it is never shown to participants. Topics marked “not defined” are unknown to the CSR; it must not offer, deny or invent them. All actions are simulated in dialogue; the backend performs no booking, refund or messaging.</p>
  {policy.entries.map((entry,index)=><Field key={entry.id} label={entry.title} value={entry.text} onChange={text=>onChange({...policy,entries:policy.entries.map((item,i)=>i===index?{...item,text}:item)})} rows={4}/>)}
  {builtin&&<button className="text-button" onClick={()=>onChange({...clone(builtin),enabled:policy.enabled})}>Restore default policy text</button>}
 </div></details>;
}
