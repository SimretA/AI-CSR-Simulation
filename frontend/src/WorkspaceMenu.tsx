import { useEffect, useRef } from 'react';
import { TextField } from './fields';
import type { Configuration } from './types';
interface Props {
 draft: Configuration; configurations: Configuration[]; saveBusy: boolean; importBusy: boolean; chatOnly: boolean;
 onLoadDefaults: () => void;
 onChange: (patch: Partial<Configuration>) => void; onSave: () => void; onLoad: (value: Configuration) => void;
 onExport: (all: boolean) => void; onImport: () => void; onChatOnly: () => void; onRefresh: () => void; onAddRuntime: () => void;
 authRequired: boolean; onSignOut: () => void; onParticipantSessions: () => void; onObserve: () => void;
 setAsideCount?: number; onDownloadSetAside?: () => void;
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
   {Boolean(props.setAsideCount)&&props.onDownloadSetAside&&<button onClick={()=>action(props.onDownloadSetAside!)}>Download set-aside drafts ({props.setAsideCount})</button>}
   <div className="menu-divider"/>
   <button onClick={()=>action(props.onAddRuntime)}>Add runtime delay module</button>
   <button onClick={()=>action(props.onChatOnly)} aria-pressed={props.chatOnly}>{props.chatOnly?'Show workspace':'Chat-only view'}</button>
   <button onClick={()=>action(props.onObserve)}>Observation record…</button>
   <button onClick={()=>action(props.onParticipantSessions)}>Participant sessions…</button>
   <p className="help">Create participant links from the current draft. The condition is frozen on the server; participants see only the case and the chat.</p>
   <button onClick={()=>action(props.onRefresh)}>Check configuration</button>
   {props.authRequired&&<button onClick={()=>action(props.onSignOut)}>Sign out</button>}
   <p className="help">Exploratory conditions; behavior is not validated. Data stays in this browser until exported.</p>
  </div>
 </details>;
}
