import { useEffect, useRef } from 'react';
import { TextField } from './fields';
import type { Configuration } from './types';
interface Props {
 draft: Configuration; configurations: Configuration[]; saveBusy: boolean; importBusy: boolean; chatOnly: boolean;
 onLoadDefaults: () => void;
 onChange: (patch: Partial<Configuration>) => void; onSave: () => void; onLoad: (value: Configuration) => void;
 onExport: (all: boolean) => void; onImport: () => void; onChatOnly: () => void; onRefresh: () => void; onAddRuntime: () => void;
}
export function WorkspaceMenu(props: Props) {
 const ref=useRef<HTMLDetailsElement>(null);
 const close=()=>{if(ref.current) ref.current.open=false;};
 useEffect(()=>{
  const outside=(event:PointerEvent)=>{if(!ref.current?.contains(event.target as Node))close();};
  document.addEventListener('pointerdown',outside);
  return()=>document.removeEventListener('pointerdown',outside);
 },[]);
 const action=(callback:()=>void)=>{callback();close();ref.current?.querySelector('summary')?.focus();};
 return <details ref={ref} className="workspace-menu" onKeyDown={event=>{if(event.key==='Escape'){close();ref.current?.querySelector('summary')?.focus();}}}>
  <summary className="button secondary">Menu</summary>
  <div className="menu-content">
   <TextField label="Configuration name" value={props.draft.name} onChange={name=>props.onChange({name})}/>
   <button className="button secondary" onClick={props.onSave} disabled={props.saveBusy}>{props.saveBusy?'Saving...':'Save configuration'}</button>
   {props.configurations.length>0&&<label className="field"><span>Saved configurations</span><select value="" onChange={event=>{const value=props.configurations.find(c=>c.id===event.target.value);if(value)props.onLoad(value);}}><option value="">Load a saved configuration...</option>{props.configurations.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
   <button onClick={()=>action(props.onLoadDefaults)} disabled={props.saveBusy}>Load updated defaults</button>
   <p className="help">Saves a copy of your current draft before loading the latest defaults. Conversations stay unchanged.</p>
   <div className="menu-divider"/>
   <button onClick={()=>action(props.onImport)} disabled={props.importBusy}>{props.importBusy?'Validating import...':'Import JSON'}</button>
   <button onClick={()=>action(()=>props.onExport(false))}>Export configurations</button>
   <button onClick={()=>action(()=>props.onExport(true))}>Export all data</button>
   <div className="menu-divider"/>
   <button onClick={()=>action(props.onAddRuntime)}>Add runtime delay module</button>
   <button onClick={()=>action(props.onChatOnly)} aria-pressed={props.chatOnly}>{props.chatOnly?'Show workspace':'Chat-only view'}</button>
   <a className="menu-link" href="/participant" target="_blank" rel="noopener">Open participant view</a>
   <p className="help">The participant view at /participant uses the current draft saved in this browser and hides all configuration. It is an interface separation, not an access control.</p>
   <button onClick={()=>action(props.onRefresh)}>Check configuration</button>
   <p className="help">Exploratory conditions; behavior is not validated. Data stays in this browser until exported.</p>
  </div>
 </details>;
}
