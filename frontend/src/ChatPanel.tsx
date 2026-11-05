import { useEffect, useRef, useState } from 'react';
import type { Conversation, Health, Timing, Scenario } from './types';
import { unresolvedTurn } from './chat';
import { Notice } from './fields';
interface Props {participant?:boolean;scenario:Scenario;draftChanged:boolean;active:Conversation|undefined;conversations:Conversation[];waiting:boolean;health:Health|null;newBusy:boolean;onNew:()=>void;onSwitch:(id:string|null)=>void;onSend:(message:string)=>void;onRetry:()=>void;onCancel:()=>void;onRefresh:()=>void}
const seconds=(ms:number)=>(ms/1000).toFixed(2)+' s';
export function ChatPanel({participant=false,scenario,draftChanged,active,conversations,waiting,health,newBusy,onNew,onSwitch,onSend,onRetry,onCancel,onRefresh}:Props) {
 const [message,setMessage]=useState('');const bottom=useRef<HTMLDivElement>(null);const form=useRef<HTMLFormElement>(null);
 useEffect(()=>{setMessage('');},[active?.id]);
 useEffect(()=>{bottom.current?.scrollIntoView?.({block:'end',behavior:'smooth'});},[active?.messages.length,active?.id,waiting]);
 const unresolved=unresolvedTurn(active);
 const configured=health?.configured===true;
 const sendable=Boolean(active&&configured&&!waiting&&!unresolved&&!newBusy);
 const enabled=active?.configuration.modules.filter(m=>m.enabled).sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id))??[];
 return <section className="panel chat-panel" aria-labelledby="chat-heading">
  <div className="panel-title"><div><span className="panel-index">{participant?'YOUR CONVERSATION':active?'ACTIVE CONVERSATION':'CHAT'}</span><h2 id="chat-heading">Conversation</h2></div><button className="button primary small" onClick={onNew} disabled={newBusy}>{newBusy?(participant?'Starting…':'Creating snapshot…'):participant?(active?'Start a new conversation':'Start conversation'):'New conversation'}</button></div>
  <div className="chat-top">{!participant&&<label className="conversation-picker"><span className="sr-only">Conversation history</span><select value={active?.id??''} onChange={e=>onSwitch(e.target.value||null)}><option value="">Select a conversation</option>{[...conversations].reverse().map(c=><option key={c.id} value={c.id}>{c.title} · {new Date(c.createdAt).toLocaleString()}</option>)}</select></label>}
   {participant&&<CaseInformation scenario={active?active.configuration.scenario:scenario}/>}
   {!participant&&!active&&<div className="active-context"><h3>{scenario.name}</h3><p className="task-brief">{scenario.customerBrief}</p></div>}
   {!participant&&active&&<div className="active-context">
    <div className="active-context-title"><strong>{active.configuration.scenario.name.replace('Fictional fixture: ','')}</strong><span className={'draft-status '+(draftChanged?'changed':'')}>{draftChanged?'Draft changes pending':'Draft matches session'}</span></div>
    <p className="task-brief">{active.configuration.scenario.customerBrief}</p>
    <details className="session-details"><summary>Session details</summary><div className="snapshot-summary">
     <span className="snapshot-title">Active snapshot</span>
     <div className="condition-chips">{enabled.length?enabled.map(m=><span key={m.id}>{m.name}: <b>{m.options.find(o=>o.key===m.selectedOption)?.label??m.selectedOption}</b></span>):<span>All behavioral modules disabled</span>}</div>
     <p className="snapshot-model">Requested model: <code>{active.requestedModel??'Not configured at creation'}</code></p>
     <p className="help">Revision {active.configuration.revision}. Changes to the draft apply to a new conversation.</p>
    </div></details>
   </div>}

  </div>
  <div className="chat-messages" role="log" aria-label="Conversation messages" aria-live="polite" aria-relevant="additions text">
   {!active||active.messages.length===0?<div className="chat-empty"><span className="empty-mark" aria-hidden="true">↔</span><h3>{active?(participant?'Ready when you are':'Ready for a customer message'):'Start a conversation'}</h3><p>{active?'Write as the customer using the task above.':participant?'Read your situation above, then start the conversation.':configured?'Start a new conversation.':'Review your modules, then check configuration.'}</p></div>:active.messages.map(item=><article className={'chat-message '+item.role} key={item.id}><div className="message-author"><span className="avatar" aria-hidden="true">{item.role==='user'?'U':'C'}</span><span>{item.role==='user'?'Customer':'AI customer service representative'}</span>{item.status==='failed'&&<span className="message-state failed">Failed</span>}{item.status==='cancelled'&&<span className="message-state">Cancelled</span>}</div><div className="message-content">{item.content}</div>{item.error&&<div className="message-error" role="alert">{item.error}</div>}{item.role==='assistant'&&!participant&&<details className="response-details"><summary>Response details</summary><div className="response-model">Actual model: <code>{item.actualModel??'Not reported by provider'}</code></div>{item.timing&&<TimingDetails timing={item.timing}/>}</details>}</article>)}
   {waiting&&<div className="waiting" role="status"><span className="waiting-dots" aria-hidden="true"><i/><i/><i/></span><span>Waiting for a complete reply…</span><button className="text-button" onClick={onCancel}>Cancel</button></div>}
   <div ref={bottom}/>
  </div>
  <div className="composer-area">
   {!configured&&(participant?<Notice kind="warning">The assistant is not available right now. Please tell the researcher.</Notice>:<Notice kind="warning">Model not configured. <button className="text-button" onClick={onRefresh}>Check configuration</button></Notice>)}
   {active&&active.requestedModel!==health?.requestedModel&&configured&&(participant?<Notice kind="warning">This conversation can no longer continue. Start a new conversation.</Notice>:<Notice kind="warning">The configured model differs from this snapshot. Start a new conversation to use the current model.</Notice>)}
   {unresolved&&!waiting&&<div className="retry-bar"><span>This turn is unresolved. Retry it or start a new conversation.</span><button className="button secondary small" disabled={!configured||newBusy} onClick={onRetry}>Retry turn</button></div>}
   <form ref={form} onSubmit={e=>{e.preventDefault();if(sendable&&message.trim()){onSend(message);setMessage('');}}}>
    <label className="sr-only" htmlFor="customer-message">Customer message</label><textarea id="customer-message" placeholder={active?'Write a customer message…':'Start a new conversation to write a message…'} value={message} onChange={e=>setMessage(e.target.value)} disabled={!sendable} rows={3} onKeyDown={e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();form.current?.requestSubmit();}}}/>
    <div className="composer-footer"><span>{waiting?'One request at a time':active?'Ctrl / ⌘ + Enter to send':'No active conversation'}</span><button className="button primary" disabled={!sendable||!message.trim()} type="submit" aria-label="Send message">Send <span aria-hidden="true">↑</span></button></div>
   </form>
  </div>
 </section>;
}
function TimingDetails({timing}:{timing:Timing}) {
 return <details className="timing-details"><summary>Visible {seconds(timing.actualVisibleLatencyMs)} <span>· Provider {seconds(timing.modelLatencyMs)} · Target {seconds(timing.targetDelayMs)}</span></summary><dl><dt>Submitted</dt><dd>{timing.submittedAt}</dd><dt>Displayed</dt><dd>{timing.displayedAt}</dd><dt>Tab at submission / display</dt><dd>{timing.visibilityAtSubmit} / {timing.visibilityAtDisplay}</dd><dt>Backgrounded during wait</dt><dd>{timing.backgrounded?'Yes':'No'}</dd></dl><p>Visible latency uses a monotonic client clock. Provider latency excludes client/network and rendering time. Background tabs may delay presentation.</p></details>;
}
/** Customer-facing case information only: the role brief and the customer-only background. CSR facts, policies and researcher criteria are not shown here. */
function CaseInformation({scenario}:{scenario:Scenario}) {
 return <div className="active-context case-information" aria-label="Your situation">
  <div className="active-context-title"><strong>Your situation</strong></div>
  <p className="task-brief">{scenario.customerBrief}</p>
  {scenario.privateCustomerBackground&&<details className="session-details" open><summary>Background you know as the customer</summary><p className="task-brief">{scenario.privateCustomerBackground}</p></details>}
 </div>;
}
