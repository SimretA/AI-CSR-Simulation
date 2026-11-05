import { useCallback, useEffect, useState } from 'react';
import { api, errorText } from './api';
import { Dialog } from './Dialog';
import { Notice, TextField } from './fields';
import { downloadJson } from './storage';
import type { Configuration, ParticipantSessionSummary } from './types';

interface Props { draft:Configuration; onClose:()=>void }
/** Researcher tool: freeze the current draft into a server-side participant session and hand out its link. */
export function ParticipantSessionsDialog({draft,onClose}:Props) {
 const [sessions,setSessions]=useState<ParticipantSessionSummary[]|null>(null);
 const [label,setLabel]=useState('');const [maxMessages,setMaxMessages]=useState('30');
 const [busy,setBusy]=useState(false);const [notice,setNotice]=useState<{kind:'info'|'error';text:string}|null>(null);
 const refresh=useCallback(async()=>{try{setSessions(await api.participantSessions());}catch(error){setNotice({kind:'error',text:errorText(error)});}},[]);
 useEffect(()=>{void refresh();},[refresh]);
 const enabled=[...draft.modules].filter(m=>m.enabled).sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id)).map(m=>m.name+': '+(m.options.find(o=>o.key===m.selectedOption)?.label??m.selectedOption));
 const absolute=(url:string)=>new URL(url,window.location.origin).toString();
 const create=async()=>{
  if(busy)return;setBusy(true);setNotice(null);
  try {
   const limit=Number(maxMessages);
   const created=await api.createParticipantSession({configuration:draft,label:label.trim()||'Participant session',...(Number.isInteger(limit)&&limit>0?{maxMessages:limit}:{})});
   setNotice({kind:'info',text:'Link created: '+absolute(created.url)+' — copy it and give it to the participant. It expires automatically.'});
   await refresh();
  } catch(error){setNotice({kind:'error',text:errorText(error)});}
  finally{setBusy(false);}
 };
 const copy=async(session:ParticipantSessionSummary)=>{try{await navigator.clipboard.writeText(absolute(session.url));setNotice({kind:'info',text:'Link copied for "'+session.label+'".'});}catch{setNotice({kind:'error',text:'Clipboard unavailable. Copy the link text manually: '+absolute(session.url)});}};
 const revoke=async(session:ParticipantSessionSummary)=>{try{await api.revokeParticipantSession(session.id);await refresh();}catch(error){setNotice({kind:'error',text:errorText(error)});}};
 const download=async(session:ParticipantSessionSummary)=>{
  try {const detail=await api.participantSessionDetail(session.id);downloadJson({schemaVersion:1,configurations:[],conversations:[detail.conversation]},'participant-'+session.id+'.json');setNotice({kind:'info',text:'Transcript downloaded. Use Menu > Import JSON to review it in the workspace.'});}
  catch(error){setNotice({kind:'error',text:errorText(error)});}
 };
 return <Dialog title="Participant sessions" onClose={onClose}>
  <div className="sessions-dialog">
   <section className="sessions-create">
    <h3>Create a participant link from the current draft</h3>
    <p className="help">The draft is compiled and frozen on the server now. The participant sees only the customer brief, the customer-only background and the chat. Current condition: <b>{enabled.length?enabled.join(' · '):'all behavioral modules disabled'}</b>.</p>
    <div className="sessions-form">
     <TextField label="Label (participant ID or note)" value={label} onChange={setLabel}/>
     <label className="field"><span>Message limit</span><input type="number" min={1} max={10000} value={maxMessages} onChange={event=>setMaxMessages(event.target.value)}/></label>
     <button className="button primary" onClick={()=>void create()} disabled={busy}>{busy?'Creating…':'Create link'}</button>
    </div>
    <p className="help">Anyone with the link can chat until it expires, reaches its message limit or is revoked; links are not tied to a person. Sessions live in server memory and disappear when the service restarts, so download transcripts you want to keep.</p>
   </section>
   {notice&&<Notice kind={notice.kind}>{notice.text}</Notice>}
   <section>
    <div className="sessions-head"><h3>Existing sessions</h3><button className="button secondary small" onClick={()=>void refresh()}>Refresh</button></div>
    {sessions===null?<p className="help">Loading…</p>:sessions.length===0?<p className="help">No participant sessions yet.</p>:<table className="sessions-table"><thead><tr><th>Label</th><th>Created</th><th>Status</th><th>Turns</th><th>Condition</th><th>Actions</th></tr></thead><tbody>
     {sessions.map(session=><tr key={session.id}><td>{session.label}<br/><code>{session.id}</code></td><td>{new Date(session.createdAt).toLocaleString()}</td><td>{session.status}</td><td>{session.customerTurns} / {session.maxMessages}</td><td>{session.conditions.length?session.conditions.join('; '):'none enabled'}</td><td className="sessions-actions"><button className="text-button" onClick={()=>void copy(session)}>Copy link</button><button className="text-button" onClick={()=>void download(session)} disabled={session.customerTurns===0}>Download transcript</button>{session.status!=='revoked'&&<button className="text-button danger" onClick={()=>void revoke(session)}>Revoke</button>}</td></tr>)}
    </tbody></table>}
   </section>
  </div>
 </Dialog>;
}
