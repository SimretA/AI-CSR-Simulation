import type { ChatMessage, ChatRequest, ChatResponse, Compilation, Configuration, Conversation } from './types';
import { clone, newId } from './configuration';
import { errorText } from './api';
function abortable<T>(promise:Promise<T>,signal:AbortSignal):Promise<T> {
 return new Promise<T>((resolve,reject)=>{
  const stop=()=>reject(new DOMException('Cancelled','AbortError'));
  if(signal.aborted){stop();return;}
  signal.addEventListener('abort',stop,{once:true});
  promise.then(value=>{signal.removeEventListener('abort',stop);resolve(value);},error=>{signal.removeEventListener('abort',stop);reject(error);});
 });
}
function displayHandoff(signal:AbortSignal):Promise<void> {
 if(document.visibilityState!=='visible'||typeof requestAnimationFrame!=='function')return Promise.resolve();
 return new Promise<void>((resolve,reject)=>{
  let frame:number|undefined;
  const clean=()=>{clearTimeout(timer);if(frame!==undefined)cancelAnimationFrame(frame);signal.removeEventListener('abort',stop);};
  const done=()=>{clean();resolve();};
  const stop=()=>{clean();reject(new DOMException('Cancelled','AbortError'));};
  const timer=setTimeout(done,100);
  signal.addEventListener('abort',stop,{once:true});
  frame=requestAnimationFrame(done);
 });
}


export function createConversation(configuration:Configuration,compilation:Compilation,requestedModel:string|null):Conversation {
 return {id:newId(),title:configuration.name,createdAt:new Date().toISOString(),configuration:clone(configuration),compilation:clone(compilation),requestedModel,messages:[]};
}
export function unresolvedTurn(conversation:Conversation|undefined):ChatMessage|undefined {
 const last=conversation?.messages.at(-1); return last?.role==='user'&&last.status!=='complete'?last:undefined;
}
interface Dependencies {
 chat:(body:ChatRequest,signal:AbortSignal)=>Promise<ChatResponse>; beforeDisplay?:(signal:AbortSignal)=>Promise<void>;
 now?:()=>number; wallNow?:()=>string; visibility?:()=>string; listenVisibility?:(callback:()=>void)=>()=>void;
}
interface Snapshot { conversations:Conversation[]; activeId:string|null; waiting:boolean }
interface Pending { sessionId:string; userId:string; requestId:string; abort:AbortController }
export class ChatController {
 private state:Snapshot={conversations:[],activeId:null,waiting:false};
 private listeners=new Set<()=>void>(); private pending:Pending|null=null;
 private readonly now:()=>number;private readonly wallNow:()=>string;private readonly visibility:()=>string;
 constructor(private readonly deps:Dependencies) {
  this.now=deps.now??(()=>performance.now());this.wallNow=deps.wallNow??(()=>new Date().toISOString());this.visibility=deps.visibility??(()=>document.visibilityState);
 }
 getSnapshot=():Snapshot=>this.state;
 subscribe=(listener:()=>void):(()=>void)=>{this.listeners.add(listener);return()=>{this.listeners.delete(listener);};};
 private emit(patch:Partial<Snapshot>) {this.state={...this.state,...patch};this.listeners.forEach(listener=>listener());}
 private update(id:string,change:(conversation:Conversation)=>Conversation) {this.emit({conversations:this.state.conversations.map(c=>c.id===id?change(c):c)});}
 replace(conversations:Conversation[],activeId:string|null) {this.cancel();this.emit({conversations,activeId:conversations.some(c=>c.id===activeId)?activeId:null});}
 add(conversation:Conversation) {this.cancel();this.emit({conversations:[...this.state.conversations,conversation],activeId:conversation.id});}
 append(conversations:Conversation[]) {this.emit({conversations:[...this.state.conversations,...conversations]});}
 switchTo(id:string|null) {if(id!==this.state.activeId){this.cancel();this.emit({activeId:id});}}
 cancel=()=> {
  const pending=this.pending;if(!pending)return;this.pending=null;pending.abort.abort();
  this.update(pending.sessionId,c=>({...c,messages:c.messages.map(m=>m.id===pending.userId?{...m,status:'cancelled',error:'Cancelled. Retry this turn manually or start a new conversation.'}:m)}));
  this.emit({waiting:false});
 };
 dispose=()=>{this.cancel();};
 async send(text:string):Promise<void> {return this.run(text,false);}
 async retry():Promise<void> {return this.run('',true);}
 private async run(text:string,retry:boolean):Promise<void> {
  if(this.pending)throw new Error('A reply is already in progress.');
  const conversation=this.state.conversations.find(c=>c.id===this.state.activeId);
  if(!conversation)throw new Error('Start a conversation first.');
  const unresolved=unresolvedTurn(conversation);
  if(!retry&&unresolved)throw new Error('Retry the unresolved turn or start a new conversation.');
  if(retry&&!unresolved)throw new Error('There is no unresolved turn to retry.');
  const content=retry?unresolved!.content:text.trim();if(!content)throw new Error('Enter a message.');
  const userId=retry?unresolved!.id:newId();const requestId=newId();const abort=new AbortController();
  const pending:Pending={sessionId:conversation.id,userId,requestId,abort}; this.pending=pending;
  const started=this.now();const submittedAt=this.wallNow();const visibilityAtSubmit=this.visibility();let backgrounded=visibilityAtSubmit!=='visible';
  const changed=()=>{if(this.visibility()!=='visible')backgrounded=true;};
  const cleanup=this.deps.listenVisibility?this.deps.listenVisibility(changed):(()=>{
   document.addEventListener('visibilitychange',changed);return()=>document.removeEventListener('visibilitychange',changed);
  })();
  const user:ChatMessage={id:userId,role:'user',content,status:'pending',requestId};
  const history=conversation.messages.filter(m=>m.id!==userId&&m.status==='complete').map(({role,content})=>({role,content}));
  this.update(conversation.id,c=>({...c,title:c.messages.length===0?content.slice(0,65):c.title,messages:retry?c.messages.map(m=>m.id===userId?user:m):[...c.messages,user]}));
  this.emit({waiting:true});
  try {
   const result=await abortable(this.deps.chat({configuration:conversation.configuration,history,message:content,sessionId:conversation.id,requestId,requestedModel:conversation.requestedModel,fingerprint:conversation.compilation.fingerprint},abort.signal),abort.signal);
   if(this.pending!==pending||abort.signal.aborted)return;
   if(result.sessionId!==conversation.id||result.requestId!==requestId||result.fingerprint!==conversation.compilation.fingerprint)throw new Error('Response identity did not match this frozen conversation. Start a new conversation.');
   const remaining=conversation.compilation.runtime.targetDelayMs-(this.now()-started);
   if(remaining>0)await new Promise<void>((resolve,reject)=>{
    const finish=()=>{abort.signal.removeEventListener('abort',stop);resolve();};
    const timer=setTimeout(finish,remaining);
    const stop=()=>{clearTimeout(timer);reject(new DOMException('Cancelled','AbortError'));};
    abort.signal.addEventListener('abort',stop,{once:true});
   });
   if(this.pending!==pending||abort.signal.aborted)return;
   await abortable((this.deps.beforeDisplay??displayHandoff)(abort.signal),abort.signal);
   if(this.pending!==pending||abort.signal.aborted)return;
   const assistant:ChatMessage={id:newId(),role:'assistant',content:result.text,status:'complete',requestId,actualModel:result.actualModel,
    timing:{targetDelayMs:conversation.compilation.runtime.targetDelayMs,modelLatencyMs:result.modelLatencyMs,actualVisibleLatencyMs:Math.max(0,this.now()-started),submittedAt,displayedAt:this.wallNow(),visibilityAtSubmit,visibilityAtDisplay:this.visibility(),backgrounded}};
   this.update(conversation.id,c=>({...c,messages:[...c.messages.map(m=>m.id===userId?{...m,status:'complete' as const}:m),assistant]}));
  } catch(error) {
   if(this.pending!==pending||abort.signal.aborted)return;
   this.update(conversation.id,c=>({...c,messages:c.messages.map(m=>m.id===userId?{...m,status:'failed',error:errorText(error)}:m)}));
  } finally {
   cleanup();if(this.pending===pending){this.pending=null;this.emit({waiting:false});}
  }
 }
}
