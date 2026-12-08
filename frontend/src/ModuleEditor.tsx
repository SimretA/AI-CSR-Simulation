import { useId, useState } from 'react';
import type { Module, Option } from './types';
import { newId } from './configuration';
import { Field, TextField } from './fields';
interface Props {module:Module;onChange:(module:Module)=>void;
 /** Position in the prompt order and the handler that changes it. A card outside the reorderable list (a failure setting) has neither. */
 index?:number;count?:number;onMove?:(direction:-1|1)=>void;
 /** A researcher-made module: its card also edits the name, the definition texts and the set of conditions, and can remove it. */
 custom?:boolean;onRemove?:()=>void;
 /** Opens the editing area at once, for a module that was just added. */
 defaultOpen?:boolean;
 /** Replaces the switch by a first entry in the condition list: choosing it switches the module off, choosing a condition switches it on. */
 offLabel?:string;
 /** A card that is switched together with another one and so has no switch or off entry of its own. */
 linked?:boolean;
 /** Why the module cannot be used right now. The condition list is disabled and shows this text instead of a condition. */
 unavailable?:string}
/** One module: its switch, its condition, its position in the prompt, and the instruction text of each condition.
 *  A built-in module offers nothing else. A custom module additionally offers the fields a researcher has to write to define it. */
export function ModuleEditor({module,index=0,count=1,onChange,onMove,custom=false,onRemove,defaultOpen=false,offLabel,linked=false,unavailable}:Props) {
 const id=useId();
 const [removing,setRemoving]=useState(false);
 const change=(patch:Partial<Module>)=>onChange({...module,...patch,revision:module.revision+1});
 const optionChange=(index:number,patch:Partial<Option>)=>change({options:module.options.map((option,i)=>i===index?{...option,...patch}:option)});
 const removeOption=(index:number)=>{const options=module.options.filter((_,i)=>i!==index);change({options,selectedOption:options.some(o=>o.key===module.selectedOption)?module.selectedOption:options[0].key});};
 const addOption=()=>change({options:[...module.options,{key:'option-'+newId().slice(0,8),label:'New condition',...(module.kind==='prompt'?{promptText:'Write the instructions for this condition.'}:{runtime:{targetDelayMs:0}})}]});
 const switched=offLabel===undefined&&!linked;
 return <article className={'module-card '+(module.enabled?'enabled':'')+(switched?'':' stacked')+(unavailable===undefined?'':' unavailable')} aria-label={module.name}>
  <div className="module-head"><div className="module-heading"><h4>{module.name}</h4></div>
   {onMove&&<div className="module-reorder" role="group" aria-label={'Reorder '+module.name}><button type="button" className="icon-button" title="Move up" aria-label={'Move '+module.name+' up'} disabled={index===0} onClick={()=>onMove(-1)}><span aria-hidden="true">↑</span></button><button type="button" className="icon-button" title="Move down" aria-label={'Move '+module.name+' down'} disabled={index===count-1} onClick={()=>onMove(1)}><span aria-hidden="true">↓</span></button></div>}
   {switched&&<label className="switch"><input type="checkbox" aria-label={'Enable '+module.name} checked={module.enabled} onChange={e=>change({enabled:e.target.checked})}/><span aria-hidden="true"/></label>}</div>
  <label className="sr-only" htmlFor={id}>Condition for {module.name}</label>
  {unavailable!==undefined?<select id={id} value="" disabled aria-describedby={id+'-unavailable'}><option id={id+'-unavailable'} value="">{unavailable}</option></select>
   :offLabel===undefined?<select id={id} value={module.selectedOption} onChange={e=>change({selectedOption:e.target.value})}>{module.options.map((o,i)=><option key={i} value={o.key}>{o.label}</option>)}</select>
   :<select id={id} value={module.enabled?module.selectedOption:''} onChange={e=>change(e.target.value?{enabled:true,selectedOption:e.target.value}:{enabled:false})}><option value="">{offLabel}</option>{module.options.map((o,i)=><option key={i} value={o.key}>{o.label}</option>)}</select>}
  <details className="editor-details" open={defaultOpen||undefined}><summary>{custom?'Edit module':module.kind==='runtime'?'Delay':'Instructions'}</summary><div className="detail-body">
   {custom&&<>
    <TextField label="Module name" value={module.name} onChange={name=>change({name})}/>
    <Field label="Behavioral definition" value={module.definition} onChange={definition=>change({definition})} hint="What this module controls. Sent to the CSR together with the selected condition."/>
    <div className="editor-subheading">Conditions</div>
   </>}
   {module.options.map((option,i)=><fieldset className="option-editor condition-prompt" key={i}><legend>{option.label}</legend>
    {custom&&<TextField label="Condition name" value={option.label} onChange={label=>optionChange(i,{label})}/>}
    {module.kind==='prompt'?<Field label="Prompt" value={option.promptText??''} onChange={promptText=>optionChange(i,{promptText})} rows={5}/>:
     <label className="field"><span>Target delay (ms)</span><input type="number" min={0} max={60000} step={1} value={option.runtime?.targetDelayMs??0} onChange={e=>optionChange(i,{runtime:{targetDelayMs:Number(e.target.value)}})}/></label>}
    {custom&&<button type="button" className="text-button danger" disabled={module.options.length<=1} onClick={()=>removeOption(i)} aria-label={'Remove '+option.label+' condition'}>Remove condition</button>}
   </fieldset>)}
   {custom&&<>
    <button type="button" className="button secondary small" onClick={addOption}>Add condition</button>
    <details className="editor-details scope-details"><summary>Scope and constraints</summary><div className="detail-body">
     <p className="help">These three texts are also sent to the CSR with the selected condition.</p>
     <Field label="Scope" value={module.scope} onChange={scope=>change({scope})}/>
     <Field label="Applicability and triggers" value={module.applicability} onChange={applicability=>change({applicability})}/>
     <Field label="Exclusions" value={module.exclusions} onChange={exclusions=>change({exclusions})}/>
    </div></details>
    {onRemove&&<div className="module-actions">{removing?
     <><span className="help">Remove this module from the draft?</span><div><button type="button" className="text-button danger" onClick={onRemove}>Remove</button><button type="button" className="text-button" onClick={()=>setRemoving(false)}>Keep</button></div></>:
     <button type="button" className="text-button danger" onClick={()=>setRemoving(true)}>Remove module</button>}</div>}
   </>}
  </div></details>
 </article>;
}
