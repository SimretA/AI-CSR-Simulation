import { useId } from 'react';
import type { Module, Option } from './types';
import { Field } from './fields';
interface Props {module:Module;index:number;count:number;onChange:(module:Module)=>void;onMove:(direction:-1|1)=>void}
/** One behavioral module: its switch, its condition, its position in the prompt, and the instruction text of each condition. */
export function ModuleEditor({module,index,count,onChange,onMove}:Props) {
 const id=useId();
 const change=(patch:Partial<Module>)=>onChange({...module,...patch,revision:module.revision+1});
 const optionChange=(index:number,patch:Partial<Option>)=>change({options:module.options.map((option,i)=>i===index?{...option,...patch}:option)});
 return <article className={'module-card '+(module.enabled?'enabled':'')} aria-label={module.name}>
  <div className="module-head"><div className="module-heading"><h4>{module.name}</h4></div>
   <div className="module-reorder" role="group" aria-label={'Reorder '+module.name}><button type="button" className="icon-button" title="Move up" aria-label={'Move '+module.name+' up'} disabled={index===0} onClick={()=>onMove(-1)}><span aria-hidden="true">↑</span></button><button type="button" className="icon-button" title="Move down" aria-label={'Move '+module.name+' down'} disabled={index===count-1} onClick={()=>onMove(1)}><span aria-hidden="true">↓</span></button></div>
   <label className="switch"><input type="checkbox" aria-label={'Enable '+module.name} checked={module.enabled} onChange={e=>change({enabled:e.target.checked})}/><span aria-hidden="true"/></label></div>
  <label className="sr-only" htmlFor={id}>Condition for {module.name}</label>
  <select id={id} value={module.selectedOption} onChange={e=>change({selectedOption:e.target.value})}>{module.options.map((o,i)=><option key={i} value={o.key}>{o.label}</option>)}</select>
  <details className="editor-details"><summary>{module.kind==='runtime'?'Delay':'Instructions'}</summary><div className="detail-body">
   {module.options.map((option,i)=><fieldset className="option-editor condition-prompt" key={i}><legend>{option.label}</legend>
    {module.kind==='prompt'?<Field label="Prompt" value={option.promptText??''} onChange={promptText=>optionChange(i,{promptText})} rows={5}/>:
     <label className="field"><span>Target delay (ms)</span><input type="number" min={0} max={60000} step={1} value={option.runtime?.targetDelayMs??0} onChange={e=>optionChange(i,{runtime:{targetDelayMs:Number(e.target.value)}})}/></label>}
   </fieldset>)}
  </div></details>
 </article>;
}
