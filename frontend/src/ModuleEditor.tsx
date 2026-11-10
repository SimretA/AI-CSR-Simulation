import { useId } from 'react';
import type { Evidence, Module, Option, Source } from './types';
import { newId } from './configuration';
import { Field, TextField } from './fields';
interface Props {module:Module;index:number;count:number;builtin?:Module;onChange:(module:Module)=>void;onMove:(direction:-1|1)=>void;onRemove:()=>void}
export function ModuleEditor({module,index,count,builtin,onChange,onMove,onRemove}:Props) {
 const id=useId();
 const change=(patch:Partial<Module>)=>onChange({...module,...patch,revision:module.revision+1});
 const optionChange=(index:number,patch:Partial<Option>)=>change({options:module.options.map((option,i)=>i===index?{...option,...patch}:option)});
 const removeOption=(index:number)=>{const options=module.options.filter((_,i)=>i!==index);change({options,selectedOption:options.some(o=>o.key===module.selectedOption)?module.selectedOption:options[0]?.key??''});};
 return <article className={'module-card '+(module.enabled?'enabled':'')} aria-label={module.name}>
  <div className="module-head"><div className="module-heading"><h3>{module.name}</h3></div>
   <div className="module-reorder" role="group" aria-label={'Reorder '+module.name}><button type="button" className="icon-button" title="Move up" aria-label={'Move '+module.name+' up'} disabled={index===0} onClick={()=>onMove(-1)}><span aria-hidden="true">↑</span></button><button type="button" className="icon-button" title="Move down" aria-label={'Move '+module.name+' down'} disabled={index===count-1} onClick={()=>onMove(1)}><span aria-hidden="true">↓</span></button></div>
   <label className="switch"><input type="checkbox" aria-label={'Enable '+module.name} checked={module.enabled} onChange={e=>change({enabled:e.target.checked})}/><span aria-hidden="true"/></label></div>
  <label className="sr-only" htmlFor={id}>Condition for {module.name}</label>
  <select id={id} value={module.selectedOption} onChange={e=>change({selectedOption:e.target.value})}>{module.options.map((o,i)=><option key={i} value={o.key}>{o.label}</option>)}</select>
  <details className="editor-details"><summary>Edit</summary><div className="detail-body">
   <TextField label="Module name" value={module.name} onChange={name=>change({name})}/>
   <div className="editor-subheading">Conditions</div>
   {module.kind==='runtime'&&<p className="help">Delay controls when a completed reply appears. Only one delay module can be enabled.</p>}
   {module.options.map((option,i)=><fieldset className="option-editor condition-prompt" key={i}><legend>{option.label}</legend>
    {module.kind==='prompt'?<Field label="Prompt" value={option.promptText??''} onChange={promptText=>optionChange(i,{promptText})} rows={5}/>:
     <label className="field"><span>Target delay (ms)</span><input type="number" min={0} max={60000} step={1} value={option.runtime?.targetDelayMs??0} onChange={e=>optionChange(i,{runtime:{targetDelayMs:Number(e.target.value)}})}/></label>}
   </fieldset>)}
   <details className="editor-details"><summary>Definitions and sources</summary><div className="detail-body">
    <Field label="Behavioral definition" value={module.definition} onChange={definition=>change({definition})}/>
    <Field label="Scope" value={module.scope} onChange={scope=>change({scope})}/>
    <Field label="Exclusions" value={module.exclusions} onChange={exclusions=>change({exclusions})}/>
    <Field label="Applicability and triggers" value={module.applicability} onChange={applicability=>change({applicability})}/>
    <p className="help">Definitions guide the prompt. Evidence records are researcher metadata and are excluded. Source verification does not validate behavior.</p>
    <EvidenceEditor value={module.evidence} onChange={evidence=>change({evidence})}/>
   </div></details>
   <details className="editor-details"><summary>Advanced</summary><div className="detail-body">
    <p className="technical">Stable ID: {module.id}<br/>Revision {module.revision} / {module.kind}</p>
    {module.options.map((option,i)=><fieldset className="option-editor" key={i}><legend>{option.label} settings</legend>
     <TextField label={option.label+' label'} value={option.label} onChange={label=>optionChange(i,{label})}/>
     <TextField label={option.label+' key'} value={option.key} onChange={key=>{const options=module.options.map((o,n)=>n===i?{...o,key}:o);change({options,selectedOption:module.selectedOption===option.key?key:module.selectedOption});}}/>
     <button className="text-button danger" disabled={module.options.length<=1} onClick={()=>removeOption(i)} aria-label={'Remove '+option.label+' condition'}>Remove condition</button>
    </fieldset>)}
    <button className="button secondary small" onClick={()=>change({options:[...module.options,{key:'option-'+newId().slice(0,8),label:'New condition',...(module.kind==='prompt'?{promptText:'Write the instructions for this condition.'}:{runtime:{targetDelayMs:0}})}]})}>Add condition</button>
    <div className="module-actions"><p className="help">Prompt position {index+1} of {count}. Use the arrows in the card header to reorder; the Base Prompt always comes first.</p>
     {builtin?<button className="text-button" onClick={()=>onChange({...JSON.parse(JSON.stringify(builtin)) as Module,order:module.order,revision:module.revision+1})}>Restore defaults</button>:<button className="text-button danger" onClick={onRemove}>Remove module</button>}
    </div>
   </div></details>
  </div></details>
 </article>;
}
function EvidenceEditor({value,onChange}:{value:Evidence;onChange:(evidence:Evidence)=>void}) {
 const change=(patch:Partial<Evidence>)=>onChange({...value,...patch});
 const sourceChange=(index:number,patch:Partial<Source>)=>change({sources:value.sources.map((s,i)=>i===index?{...s,...patch}:s)});
 return <>
  <Field label="Original definition support" value={value.originalDefinition} onChange={originalDefinition=>change({originalDefinition})}/>
  <Field label="Original measurement or manipulation" value={value.originalMeasurement} onChange={originalMeasurement=>change({originalMeasurement})}/>
  <Field label="Our adaptation" value={value.adaptation} onChange={adaptation=>change({adaptation})}/>
  <Field label="Evidence limitations" value={value.limitations} onChange={limitations=>change({limitations})}/>
  <label className="checkbox-label"><input type="checkbox" checked={value.examplesAuthorCreated} onChange={e=>change({examplesAuthorCreated:e.target.checked})}/>Examples are author-created</label>
  <label className="field"><span>Local source verification</span><select value={value.localVerification} onChange={e=>change({localVerification:e.target.value as Evidence['localVerification']})}><option value="pending">Pending</option><option value="verified">Verified by researcher</option><option value="not-applicable">Not applicable</option></select></label>
  <label className="field"><span>LLM behavioral validation</span><select value={value.behavioralValidation} onChange={e=>change({behavioralValidation:e.target.value as Evidence['behavioralValidation']})}><option value="not-validated">Not validated</option><option value="pilot-reviewed">Pilot reviewed (not formal validation)</option></select></label>
  {value.sources.map((source,i)=><fieldset className="option-editor" key={i}><legend>Source {i+1}</legend>
   <TextField label={'Source '+(i+1)+' title'} value={source.title} onChange={title=>sourceChange(i,{title})}/>
   <TextField label={'Source '+(i+1)+' authors'} value={source.authors??''} onChange={authors=>sourceChange(i,{authors})}/>
   <label className="field"><span>{'Source '+(i+1)+' year (when verified)'}</span><input type="number" min={1800} max={2200} value={source.year??''} onChange={e=>sourceChange(i,{year:e.target.value?Number(e.target.value):undefined})}/></label>
   <TextField label={'Source '+(i+1)+' URL (when verified)'} value={source.url??''} onChange={url=>sourceChange(i,{url})}/>
   <TextField label={'Source '+(i+1)+' DOI (when verified)'} value={source.doi??''} onChange={doi=>sourceChange(i,{doi})}/>
   <TextField label={'Source '+(i+1)+' section, table or page'} value={source.location} onChange={location=>sourceChange(i,{location})}/>
   <Field label={'Source '+(i+1)+' checked excerpt'} value={source.excerpt??''} onChange={excerpt=>sourceChange(i,{excerpt})} hint="Only record an excerpt checked against the source."/>
   <label className="field"><span>{'Source '+(i+1)+' verification'}</span><select value={source.verification} onChange={e=>sourceChange(i,{verification:e.target.value as Source['verification']})}><option value="supplied-unverified">Supplied, unverified</option><option value="locally-verified">Locally verified by researcher</option></select></label>
   <button className="text-button danger" onClick={()=>change({sources:value.sources.filter((_,n)=>n!==i)})}>Remove source {i+1}</button>
  </fieldset>)}
  <button className="button secondary small" onClick={()=>change({sources:[...value.sources,{title:'New source',location:'Verification pending',verification:'supplied-unverified'}]})}>Add source</button>
 </>;
}
