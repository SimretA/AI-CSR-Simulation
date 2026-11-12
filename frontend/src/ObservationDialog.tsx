import { useState } from 'react';
import { Dialog } from './Dialog';
import { Field, Notice, TextField } from './fields';
import { type ManipulationSuccess, type Observation, downloadText, prefill, readObservations, toCsv, writeObservations } from './observations';
import type { Conversation } from './types';

interface Props { active:Conversation|undefined; onClose:()=>void }
/** Record what a researcher observed in the active conversation. Records stay in this browser until exported. */
export function ObservationDialog({active,onClose}:Props) {
 const [records,setRecords]=useState<Observation[]>(()=>readObservations());
 const [draft,setDraft]=useState<Observation|null>(()=>active?prefill(active,readObservations().length+1):null);
 const [notice,setNotice]=useState<{kind:'info'|'warning'|'error';text:string}|null>(null);
 const change=(patch:Partial<Observation>)=>setDraft(current=>current?{...current,...patch}:current);
 const save=()=>{
  if(!draft)return;
  if(!draft.observedBehavior.trim()){setNotice({kind:'error',text:'Describe the observed behavior before saving.'});return;}
  const next=[...records,{...draft,recordedAt:new Date().toISOString()}];
  const warning=writeObservations(next);
  setRecords(next);setNotice(warning?{kind:'warning',text:warning}:{kind:'info',text:'Observation '+draft.testId+' saved in this browser. Export regularly.'});
  setDraft(active?prefill(active,next.length+1):null);
 };
 const remove=(id:string)=>{const next=records.filter(r=>r.id!==id);writeObservations(next);setRecords(next);};
 const exportCsv=()=>{downloadText(toCsv(records),'csat-observations.csv','text/csv');setNotice({kind:'info',text:'CSV export prepared.'});};
 const exportJson=()=>{downloadText(JSON.stringify(records,null,2),'csat-observations.json','application/json');setNotice({kind:'info',text:'JSON export prepared.'});};
 return <Dialog title="Observation record" onClose={onClose}>
  <div className="sessions-dialog observation-dialog">
   {!draft?<Notice kind="warning">Start or select a conversation first. Observations are attached to the active conversation's frozen condition.</Notice>:<section>
    <h3>New observation for the active conversation</h3>
    <dl className="observation-auto">
     <div><dt>Test ID</dt><dd><code>{draft.testId}</code></dd></div>
     <div><dt>Model</dt><dd>{draft.model}</dd></div>
     <div><dt>Scenario</dt><dd>{draft.scenario}</dd></div>
     <div><dt>Emotional language</dt><dd>{draft.emotionalLanguage}</dd></div>
     <div><dt>Competence language</dt><dd>{draft.competenceLanguage}</dd></div>
     <div><dt>All enabled conditions</dt><dd>{draft.conditions}</dd></div>
     <div><dt>CSR policy layer</dt><dd>{draft.policyLayer}</dd></div>
     <div><dt>Module order</dt><dd>{draft.moduleOrder}</dd></div>
    </dl>
    <Field label="Expected behavior (intended manipulation)" value={draft.expectedBehavior} onChange={expectedBehavior=>change({expectedBehavior})} rows={2}/>
    <Field label="Observed behavior" value={draft.observedBehavior} onChange={observedBehavior=>change({observedBehavior})} rows={4} required/>
    <label className="field"><span>Manipulation success</span><select value={draft.manipulationSuccess} onChange={event=>change({manipulationSuccess:event.target.value as ManipulationSuccess})}>{(['Yes','Partial','No','Unclear'] as const).map(value=><option key={value} value={value}>{value}</option>)}</select></label>
    <Field label="Unexpected behavior (errors, leakage, policy violations)" value={draft.unexpectedBehavior} onChange={unexpectedBehavior=>change({unexpectedBehavior})} rows={2}/>
    <TextField label="Notes" value={draft.notes} onChange={notes=>change({notes})}/>
    <p className="help">Judge language style separately from task handling: a Low competence-language reply can still solve the problem completely. CSR expertise is a task-handling condition; describe what was resolved, not how it was worded.</p>
    <button className="button primary" onClick={save}>Save observation</button>
   </section>}
   {notice&&<Notice kind={notice.kind}>{notice.text}</Notice>}
   <section>
    <div className="sessions-head"><h3>Saved observations ({records.length})</h3><div><button className="button secondary small" onClick={exportCsv} disabled={records.length===0}>Export CSV</button> <button className="button secondary small" onClick={exportJson} disabled={records.length===0}>Export JSON</button></div></div>
    {records.length===0?<p className="help">No observations recorded in this browser yet.</p>:<table className="sessions-table"><thead><tr><th>Test ID</th><th>Conditions</th><th>Success</th><th>Observed</th><th></th></tr></thead><tbody>
     {[...records].reverse().map(record=><tr key={record.id}><td><code>{record.testId}</code><br/>{record.model}</td><td>{record.conditions.startsWith('Not recorded')?'Emotional '+record.emotionalLanguage+' / Competence '+record.competenceLanguage:record.conditions}<br/>Policy layer: {record.policyLayer}</td><td>{record.manipulationSuccess}</td><td>{record.observedBehavior.slice(0,140)}{record.observedBehavior.length>140?'…':''}</td><td><button className="text-button danger" onClick={()=>remove(record.id)} aria-label={'Delete '+record.testId}>Delete</button></td></tr>)}
    </tbody></table>}
   </section>
  </div>
 </Dialog>;
}
