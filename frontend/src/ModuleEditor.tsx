import { useId } from 'react';
import type { Module, Option } from './types';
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
   <details className="editor-details"><summary>Advanced</summary><div className="detail-body">
    <p className="technical">Stable ID: {module.id}<br/>Revision {module.revision} / {module.kind}</p>
    {module.options.map((option,i)=><fieldset className="option-editor" key={i}><legend>{option.label} settings</legend>
     <TextField label={option.label+' label'} value={option.label} onChange={label=>optionChange(i,{label})}/>
     <TextField label={option.label+' key'} value={option.key} onChange={key=>{const options=module.options.map((o,n)=>n===i?{...o,key}:o);change({options,selectedOption:module.selectedOption===option.key?key:module.selectedOption});}}/>
     <button className="text-button danger" disabled={module.options.length<=1} onClick={()=>removeOption(i)} aria-label={'Remove '+option.label+' condition'}>Remove condition</button>
    </fieldset>)}
    <button className="button secondary small" onClick={()=>change({options:[...module.options,{key:'option-'+newId().slice(0,8),label:'New condition',...(module.kind==='prompt'?{promptText:'Write the instructions for this condition.'}:{runtime:{targetDelayMs:0}})}]})}>Add condition</button>
    <div className="module-actions"><div><button className="icon-button" title="Move up" aria-label={'Move '+module.name+' up'} disabled={index===0} onClick={()=>onMove(-1)}>Up</button><button className="icon-button" title="Move down" aria-label={'Move '+module.name+' down'} disabled={index===count-1} onClick={()=>onMove(1)}>Down</button></div>
     {builtin?<button className="text-button" onClick={()=>onChange({...JSON.parse(JSON.stringify(builtin)) as Module,order:module.order,revision:module.revision+1})}>Restore defaults</button>:<button className="text-button danger" onClick={onRemove}>Remove module</button>}
    </div>
   </div></details>
  </div></details>
 </article>;
}
