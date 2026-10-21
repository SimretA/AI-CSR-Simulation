import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError, errorText } from './api';
import { Dialog } from './Dialog';
import { Notice } from './fields';
import type { Health } from './types';

interface Props {
 onClose:()=>void; onStatus:(health:Health|null)=>void;
 onStart:()=>void; workspaceReady:boolean; starting:boolean; onOpenWorkspace:()=>void;
}
type Check = {kind:'checking'} | {kind:'ready';health:Health} | {kind:'failed';error:string;reachable:boolean};
export function ConfigurationDialog({onClose,onStatus,onStart,workspaceReady,starting,onOpenWorkspace}:Props) {
 const [check,setCheck]=useState<Check>({kind:'checking'});
 const request=useRef<AbortController|null>(null);
 const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const recheck=useCallback(()=>{
  request.current?.abort();clearTimeout(timer.current);
  const abort=new AbortController();request.current=abort;
  let reachable=false;
  setCheck({kind:'checking'});
  timer.current=setTimeout(()=>{
   abort.abort();
   setCheck({kind:'failed',reachable:false,error:'The configuration request timed out. Check the backend and recheck.'});
   onStatus(null);
  },8000);
  void api.health(abort.signal).then(health=>{
   if(abort.signal.aborted)return;
   reachable=true;
   // Require the presence field rather than inferring a missing key from configured=false.
   if(typeof health.apiKeyPresent!=='boolean')throw new Error('Restart the backend to load the configuration diagnostics, then recheck.');
   setCheck({kind:'ready',health});onStatus(health);
  }).catch(error=>{
   if(abort.signal.aborted)return;
   setCheck({kind:'failed',reachable:reachable||(error instanceof ApiError&&error.backendResponded),error:errorText(error)});onStatus(null);
  }).finally(()=>{if(request.current===abort)clearTimeout(timer.current);});
 },[onStatus]);
 useEffect(()=>{recheck();return()=>{request.current?.abort();clearTimeout(timer.current);};},[recheck]);
 const health=check.kind==='ready'?check.health:null;
 const unknown=check.kind==='checking'?'Checking...':'Unknown';
 return <Dialog title="Configuration" compact onClose={onClose}>
  <div className="configuration-dialog-body" aria-busy={check.kind==='checking'}>
   <dl className="configuration-status">
    <div><dt>API key</dt><dd>{health?(health.apiKeyPresent?'Present':'Missing'):unknown}</dd></div>
    <div><dt>Model</dt><dd>{health?(health.requestedModel||'Missing'):unknown}</dd></div>
    <div><dt>Backend</dt><dd>{check.kind==='ready'?'Reachable':check.kind==='failed'?(check.reachable?'Reachable':'Unreachable'):'Checking...'}</dd></div>
    <div><dt>Live authentication</dt><dd>Not tested</dd></div>
   </dl>
   {check.kind==='failed'&&<Notice kind="error">{check.error}</Notice>}
   {health&&!health.requestedModel&&<p className="configuration-instruction">Set OPENAI_MODEL in backend/.env, restart the backend, then recheck.</p>}
   {health&&!health.apiKeyPresent&&<p className="configuration-instruction">Set OPENAI_API_KEY in backend/.env, restart the backend, then recheck.</p>}
   <p className="help">Recheck reads backend settings only. It does not test OpenAI authentication or send a model request.</p>
   <div className="configuration-actions">
    <button className="button secondary" onClick={recheck} disabled={check.kind==='checking'}>{check.kind==='checking'?'Checking...':'Recheck'}</button>
    {health?.configured&&(workspaceReady
     ?<button className="button primary" onClick={onStart} disabled={starting}>Start a new conversation.</button>
     :<button className="button primary" onClick={onOpenWorkspace}>Open workspace</button>)}
   </div>
  </div>
 </Dialog>;
}
