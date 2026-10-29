import { createModule, reorderModules } from './configuration';
import type { Configuration, Defaults, Module, Scenario } from './types';
import { Field, TextField } from './fields';
import { ModuleEditor } from './ModuleEditor';
interface Props {draft:Configuration;defaults:Defaults;onChange:(patch:Partial<Configuration>)=>void}
const scenarioFields:{key:Exclude<keyof Scenario,'id'|'name'|'promptVersion'|'privateCustomerBackground'>;label:string;hint?:string}[]=[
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
 return <section className="panel stack-panel" aria-labelledby="stack-heading">
  <div className="panel-title"><div><span className="panel-index">DRAFT</span><h2 id="stack-heading">Module stack</h2></div><span className="count-badge">{draft.modules.filter(m=>m.enabled).length} enabled</span></div>
  <div className="panel-scroll stack-scroll">
   <div className="scenario-overview">
    <h3 className="scenario-title">{draft.scenario.name}</h3>
    <p className="task-brief">{draft.scenario.customerBrief}</p>
    <details className="foundation-card scenario-details"><summary><span>Scenario details</span></summary><div className="detail-body">
     <TextField label="Scenario name" value={draft.scenario.name} onChange={name=>onChange({scenario:{...draft.scenario,name}})}/>
     {scenarioFields.map(({key,label,hint})=><Field key={key} label={label} value={draft.scenario[key]} onChange={value=>onChange({scenario:{...draft.scenario,[key]:value}})} hint={hint} rows={key==='facts'||key==='policies'?5:3}/>)}
     <details className="editor-details"><summary>Private customer background</summary><Field label="Customer-only background" value={draft.scenario.privateCustomerBackground??''} onChange={privateCustomerBackground=>onChange({scenario:{...draft.scenario,privateCustomerBackground}})} hint="Excluded from CSR instructions. Share details in customer messages only when you choose." rows={5}/></details>
    </div></details>
   </div>
   <p className="help">Select modules and conditions before starting a new conversation. {draft.promptMode==='conditions'?'Only selected condition prompts are included.':draft.promptMode==='expanded'?'This configuration also includes definition, scope and exclusions. Load updated defaults from Menu to adopt condition-only prompts; your draft is saved first.':'This saved draft uses legacy definitions, scope, applicability and exclusions. Load updated defaults from Menu to adopt condition-only prompts; your draft is saved first.'}</p>
   <div className="module-list">{ordered.map((module,index)=><ModuleEditor key={module.id} module={module} builtin={defaults.configuration.modules.find(m=>m.id===module.id)} index={index} count={ordered.length} onChange={update} onMove={direction=>onChange({modules:reorderModules(draft.modules,module.id,direction)})} onRemove={()=>onChange({modules:draft.modules.filter(m=>m.id!==module.id)})}/>)}</div>
   <button className="add-module" onClick={()=>onChange({modules:[...draft.modules,createModule(Math.max(-1,...draft.modules.map(m=>m.order))+1)]})}><span aria-hidden="true">+</span> Add module</button>
   <details className="foundation-card base-editor"><summary><span>Base prompt</span></summary><div className="detail-body"><Field label="Base prompt instructions" value={draft.basePrompt} onChange={basePrompt=>onChange({basePrompt})} rows={14}/><p className="help">Facts and permissions take precedence. Stack order does not reliably resolve semantic conflicts.</p></div></details>
  </div>
  <div className="draft-footnote">Changes apply to a new conversation.</div>
 </section>;
}
