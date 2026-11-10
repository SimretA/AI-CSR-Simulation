import { useEffect, useRef, useState } from 'react';
import { api, ApiError, errorText } from './api';
import { Notice } from './fields';
import type { ParticipantMessage, ParticipantView } from './types';

/** Participant-facing chat for a researcher-created session. The browser holds only the link token; the frozen configuration,
 *  prompt and transcript live on the server, so nothing here can read or change the experimental condition. */
export function ParticipantChat({token}:{token:string}) {
 const [view,setView]=useState<ParticipantView|null>(null);
 const [error,setError]=useState<string|null>(null);
 const [message,setMessage]=useState('');
 const [pending,setPending]=useState<string|null>(null);
 const [notice,setNotice]=useState<string|null>(null);
 const bottom=useRef<HTMLDivElement>(null);const form=useRef<HTMLFormElement>(null);const mounted=useRef(true);
 useEffect(()=>{
  mounted.current=true;const abort=new AbortController();
  api.participantView(token,abort.signal).then(value=>{if(!abort.signal.aborted)setView(value);}).catch(failure=>{if(!abort.signal.aborted)setError(failure instanceof ApiError&&(failure.status===404||failure.status===410)?failure.message:errorText(failure));});
  return()=>{mounted.current=false;abort.abort();};
 },[token]);
 useEffect(()=>{bottom.current?.scrollIntoView?.({block:'end',behavior:'smooth'});},[view?.messages.length,pending]);
 const finished=view!==null&&(view.status==='complete'||view.status==='expired'||view.status==='revoked'||view.remainingMessages===0);
 const sendable=view!==null&&!finished&&pending===null;
 const send=async()=>{
  const text=message.trim();if(!view||!sendable||!text)return;
  setPending(text);setMessage('');setNotice(null);
  const started=performance.now();
  try {
   const result=await api.participantChat(token,text);
   const remaining=view.targetDelayMs-(performance.now()-started);
   if(remaining>0)await new Promise(resolve=>setTimeout(resolve,remaining));
   if(!mounted.current)return;
   const user:ParticipantMessage={id:'local-'+Date.now(),role:'user',content:text,createdAt:new Date().toISOString()};
   setView(current=>current?{...current,status:'active',remainingMessages:result.remainingMessages,messages:[...current.messages,user,result.reply]}:current);
  } catch(failure) {
   if(!mounted.current)return;
   setMessage(text);
   setNotice(failure instanceof ApiError&&failure.status===429?failure.message:failure instanceof ApiError&&failure.status>=500?'The assistant could not reply right now. Try sending again in a moment.':errorText(failure));
  } finally {if(mounted.current)setPending(null);}
 };
 return <div className="app chat-only participant-view">
  <header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>Customer Service Chat</h1></a></header>
  {error?<main className="loading-screen" id="main"><h2>Link not available</h2><p>{error}</p></main>:!view?<main className="loading-screen" id="main"><div className="loading-line"/><p>Opening the chat…</p></main>:
  <main id="main" className="workspace"><section className="panel chat-panel" aria-labelledby="chat-heading">
   <div className="panel-title"><div><span className="panel-index">YOUR CONVERSATION</span><h2 id="chat-heading">Conversation</h2></div><span className="count-badge">{finished?'Complete':view.remainingMessages+' messages left'}</span></div>
   <div className="chat-top"><div className="active-context case-information" aria-label="Your situation">
    <div className="active-context-title"><strong>Your situation</strong></div>
    <p className="task-brief">{view.customerBrief}</p>
    {view.privateCustomerBackground&&<details className="session-details" open><summary>Background you know as the customer</summary><p className="task-brief">{view.privateCustomerBackground}</p></details>}
   </div></div>
   <div className="chat-messages" role="log" aria-label="Conversation messages" aria-live="polite" aria-relevant="additions text">
    {view.messages.length===0&&!pending?<div className="chat-empty"><span className="empty-mark" aria-hidden="true">↔</span><h3>Ready when you are</h3><p>Read your situation above, then write your first message as the customer.</p></div>:view.messages.map(item=><article className={'chat-message '+item.role} key={item.id}><div className="message-author"><span className="avatar" aria-hidden="true">{item.role==='user'?'U':'C'}</span><span>{item.role==='user'?'You':'Customer service representative'}</span></div><div className="message-content">{item.content}</div></article>)}
    {pending!==null&&<><article className="chat-message user"><div className="message-author"><span className="avatar" aria-hidden="true">U</span><span>You</span></div><div className="message-content">{pending}</div></article><div className="waiting" role="status"><span className="waiting-dots" aria-hidden="true"><i/><i/><i/></span><span>Waiting for a reply…</span></div></>}
    <div ref={bottom}/>
   </div>
   <div className="composer-area">
    {notice&&<Notice kind="warning">{notice}</Notice>}
    {finished&&<Notice>{view.status==='expired'?'This link has expired. Thank you for taking part.':view.status==='revoked'?'This conversation has been closed by the researcher.':'This conversation is complete. Thank you for taking part.'}</Notice>}
    <form ref={form} onSubmit={event=>{event.preventDefault();void send();}}>
     <label className="sr-only" htmlFor="customer-message">Your message</label><textarea id="customer-message" placeholder={finished?'The conversation has ended.':'Write your message…'} value={message} onChange={event=>setMessage(event.target.value)} disabled={!sendable} rows={3} onKeyDown={event=>{if((event.ctrlKey||event.metaKey)&&event.key==='Enter'){event.preventDefault();form.current?.requestSubmit();}}}/>
     <div className="composer-footer"><span>{pending!==null?'One message at a time':'Ctrl / ⌘ + Enter to send'}</span><button className="button primary" disabled={!sendable||!message.trim()} type="submit" aria-label="Send message">Send <span aria-hidden="true">↑</span></button></div>
    </form>
   </div>
  </section></main>}
  <footer className="app-footer"><span>Simulated customer service conversation</span></footer>
 </div>;
}

export function ParticipantLinkRequired() {
 return <div className="app chat-only participant-view">
  <header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>Customer Service Chat</h1></a></header>
  <main className="loading-screen" id="main"><h2>Participant link required</h2><p>Open the personal link the researcher gave you. It looks like <code>/participant/…</code> followed by a code.</p></main>
 </div>;
}
