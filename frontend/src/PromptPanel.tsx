import { useId, useState } from 'react';
import type { Compilation, Conversation } from './types';
import { Notice } from './fields';
interface Props {preview:Compilation|null;active:Conversation|undefined;loading:boolean;error:string|null}
export function PromptPanel({preview,active,loading,error}:Props) {
 const [copyFeedback,setCopyFeedback]=useState<string|null>(null);
 const [view,setView]=useState<'draft'|'active'>('draft');const id=useId();
 const compiled=view==='draft'?preview:active?.compilation;
 const copy=async()=>{if(!compiled)return;try{await navigator.clipboard.writeText(compiled.prompt);setCopyFeedback('Compiled prompt copied. Runtime settings and evidence are separate.');}catch{setCopyFeedback('Clipboard access is unavailable. Select the prompt text to copy it.');}};
 return <section className="panel prompt-panel" aria-labelledby="prompt-heading">
  <div className="panel-title"><div><span className="panel-index">03 / INSPECT</span><h2 id="prompt-heading">Compiled prompt</h2></div><button className="button secondary small" disabled={!compiled} onClick={()=>void copy()}>Copy</button></div>
  {copyFeedback&&<div className="copy-feedback"><Notice>{copyFeedback}</Notice></div>}
  <div className="prompt-tabs" role="tablist" aria-label="Prompt source"><button id={id+'-draft'} role="tab" aria-selected={view==='draft'} aria-controls={id+'-content'} tabIndex={view==='draft'?0:-1} onClick={()=>setView('draft')} onKeyDown={e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){setView('active');document.getElementById(id+'-active')?.focus();}}}>Draft preview</button><button id={id+'-active'} role="tab" aria-selected={view==='active'} aria-controls={id+'-content'} tabIndex={view==='active'?0:-1} onClick={()=>setView('active')} onKeyDown={e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){setView('draft');document.getElementById(id+'-draft')?.focus();}}}>Active session</button></div>
  <div className="panel-scroll prompt-scroll" id={id+'-content'} role="tabpanel" aria-labelledby={id+'-'+view}>
   <div className="prompt-source-note"><span className={'source-dot '+(view==='active'?'frozen':'')}/>{view==='draft'?'Live draft · compiled by the backend':'Frozen snapshot · captured at session creation'}</div>
   {view==='draft'&&loading?<div className="preview-state" role="status"><div className="loading-line"/><p>Compiling draft on the backend…</p></div>:view==='draft'&&error?<Notice kind="error">{error}</Notice>:!compiled?<div className="preview-state"><h3>{view==='active'?'No active session':'No compiled preview'}</h3><p>{view==='active'?'Create or select a conversation to inspect its frozen instructions.':'The backend preview will appear here.'}</p></div>:<>
    <div className="fingerprint"><div className="metadata-label">CONFIGURATION FINGERPRINT</div><code>{compiled.fingerprint}</code><p>Full configuration provenance; not an authentication boundary.</p></div>
    <div className="runtime-box"><div><span className="metadata-label">RUNTIME SETTINGS</span><span className="runtime-badge">Outside prompt</span></div><dl><dt>Target reply interval</dt><dd>{(compiled.runtime.targetDelayMs/1000).toFixed(2)} s</dd></dl><p>{compiled.runtime.targetDelayMs===0?'No added response delay. Display when the complete reply arrives.':'Generation starts immediately. Display follows both full arrival and the target interval.'}</p></div>
    {compiled.warnings.map((warning,index)=><Notice key={index} kind="warning">{warning}</Notice>)}
    <div className="prompt-section-heading"><span>LANGUAGE INSTRUCTIONS</span><span>{compiled.sections.length} sections</span></div>
    <div className="compiled-sections" data-testid="compiled-prompt">{compiled.sections.map((section,index)=><section className="compiled-section" key={section.id+'-'+index}><h3><span>{String(index+1).padStart(2,'0')}</span>{section.label}</h3><pre>{section.text}</pre></section>)}</div>
    <p className="prompt-footnote">The customer scenario, evidence records, researcher checklists, disabled modules, unselected options, and runtime settings are excluded from these language instructions.</p>
   </>}
  </div>
  <div className="panel-bottom prompt-bottom"><span className="backend-mark" aria-hidden="true">⌘</span> One server compiler for preview and chat</div>
 </section>;
}
