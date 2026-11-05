import { useEffect, useRef, useState, useSyncExternalStore, type CSSProperties } from 'react';
import { api, errorText } from './api';
import { ChatController, createConversation } from './chat';
import { clone, createModule, newId, reviseConfiguration } from './configuration';
import { downloadJson, mergeImport, persist, readSaved } from './storage';
import { Notice } from './fields';
import { StackPanel } from './StackPanel';
import { ChatPanel } from './ChatPanel';
import { PromptPanel } from './PromptPanel';
import { Dialog } from './Dialog';
import { WorkspaceMenu } from './WorkspaceMenu';
import { ConfigurationDialog } from './ConfigurationDialog';
import { SplitDivider, useStackWidth } from './SplitDivider';
import type { Compilation, Configuration, Conversation, Defaults, ExportBundle, Health } from './types';

export type ViewMode='researcher'|'participant';
/** Participant view hides prompt configuration; it is an interface separation, not an authorization boundary. */
export default function App({mode='researcher'}:{mode?:ViewMode}={}) {
 const participant=mode==='participant';
 const [stackWidth,setStackWidth]=useStackWidth();
 const workspace=useRef<HTMLElement>(null);
 const [controller]=useState(()=>new ChatController({chat:api.chat}));
 const chat=useSyncExternalStore(controller.subscribe,controller.getSnapshot);
 const [defaults,setDefaults]=useState<Defaults|null>(null);
 const [draft,setDraft]=useState<Configuration|null>(null);
 const [configurations,setConfigurations]=useState<Configuration[]>([]);
 const [health,setHealth]=useState<Health|null>(null);
 const [preview,setPreview]=useState<Compilation|null>(null);
 const [previewError,setPreviewError]=useState<string|null>(null);
 const [previewBusy,setPreviewBusy]=useState(false);
 const [bootError,setBootError]=useState<string|null>(null);
 const [notice,setNotice]=useState<string|null>(null);
 const [storageWarning,setStorageWarning]=useState<string|null>(null);
 const [saveReady,setSaveReady]=useState(false);
 const [epoch,setEpoch]=useState(0);
 const [newBusy,setNewBusy]=useState(false);
 const [importBusy,setImportBusy]=useState(false);
 const [saveBusy,setSaveBusy]=useState(false);
 const [chatOnly,setChatOnly]=useState(false);
 const [panel,setPanel]=useState<'stack'|'chat'>('chat');
 const [showPrompt,setShowPrompt]=useState(false);
 const [showConfiguration,setShowConfiguration]=useState(false);
 const mounted=useRef(false);
 const inputFile=useRef<HTMLInputElement>(null);
 const creation=useRef<AbortController|null>(null);
 const importing=useRef<AbortController|null>(null);
 const saving=useRef<AbortController|null>(null);
 const latestDraft=useRef({draft,configurations});
 latestDraft.current={draft,configurations};
 const active=chat.conversations.find(c=>c.id===chat.activeId);
 useEffect(()=>{
  mounted.current=true;const abort=new AbortController();setBootError(null);
  void (async()=>{
   try {
    const [initial,status]=await Promise.all([api.defaults(abort.signal),api.health(abort.signal)]);
    if(abort.signal.aborted)return;
    setDefaults(initial);setHealth(status);
    const saved=readSaved();let ready=!saved.warning;setStorageWarning(saved.warning);
    if(saved.state) {
     try {
      const valid=await api.validate({schemaVersion:1,configurations:saved.state.configurations,conversations:saved.state.conversations},abort.signal);
      if(abort.signal.aborted)return;
      setConfigurations(valid.configurations);controller.replace(valid.conversations,saved.state.activeId);
      setDraft(saved.state.draft);
     } catch(error) {
      if(abort.signal.aborted)return;
      ready=false;setStorageWarning('Saved records did not pass backend validation. Existing browser data is preserved; new work remains in memory. Export before closing. '+errorText(error));setDraft(clone(initial.configuration));
     }
    } else {setDraft(clone(initial.configuration));}
    setSaveReady(ready);
   } catch(error) {if(!abort.signal.aborted)setBootError(errorText(error));}
  })();
  return()=>{mounted.current=false;abort.abort();creation.current?.abort();importing.current?.abort();saving.current?.abort();controller.dispose();};
 },[controller,epoch]);
 useEffect(()=>{
  if(!draft||participant)return;
  const abort=new AbortController();setPreviewBusy(true);setPreview(null);setPreviewError(null);
  const timer=setTimeout(()=>{void api.compile(draft,abort.signal).then(value=>{if(!abort.signal.aborted){setPreview(value);setPreviewBusy(false);}}).catch(error=>{if(!abort.signal.aborted){setPreviewError(errorText(error));setPreviewBusy(false);}});},300);
  return()=>{clearTimeout(timer);abort.abort();};
 },[draft,participant]);
 useEffect(()=>{
  if(!saveReady||!draft)return;
  setStorageWarning(persist({schemaVersion:1,draft,configurations,conversations:chat.conversations,activeId:chat.activeId}));
 },[saveReady,draft,configurations,chat.conversations,chat.activeId]);
 const changeDraft=(patch:Partial<Configuration>)=>setDraft(current=>current?reviseConfiguration(current,patch):current);
 const startConversation=async()=>{
  if(!draft||newBusy)return;
  controller.cancel();creation.current?.abort();const abort=new AbortController();creation.current=abort;setNewBusy(true);setNotice(null);
  const frozen=clone(draft);
  try {
   const [compiled,status]=await Promise.all([api.compile(frozen,abort.signal),api.health(abort.signal)]);
   if(abort.signal.aborted||!mounted.current)return;
   setHealth(status);controller.add(createConversation(frozen,compiled,status.requestedModel));setPanel('chat');
  } catch(error){if(!abort.signal.aborted&&mounted.current)setNotice(errorText(error));}
  finally{if(!abort.signal.aborted&&mounted.current)setNewBusy(false);}
 };
 const saveConfiguration=async()=>{
  if(!draft||saveBusy)return;
  const abort=new AbortController();saving.current=abort;setSaveBusy(true);
  try {
   const candidate={...clone(draft),id:newId()};
   const result=await api.validate({schemaVersion:1,configurations:[candidate],conversations:[]},abort.signal);
   if(!abort.signal.aborted&&mounted.current){setConfigurations(current=>[...current,...result.configurations]);setNotice('Configuration saved locally. Load it from Saved configurations.');}
  } catch(error){if(!abort.signal.aborted&&mounted.current)setNotice(errorText(error));}
  finally{if(!abort.signal.aborted&&mounted.current)setSaveBusy(false);}
 };

 const loadUpdatedDefaults=async()=>{
  if(!draft||!defaults||saveBusy)return;
  const abort=new AbortController();saving.current=abort;setSaveBusy(true);
  const previous={...clone(draft),id:newId()};
  try {
   const valid=await api.validate({schemaVersion:1,configurations:[previous],conversations:[]},abort.signal);
   if(abort.signal.aborted||!mounted.current)return;
   if(latestDraft.current.draft!==draft||latestDraft.current.configurations!==configurations)throw new Error('The draft or saved configurations changed. Try loading updated defaults again to preserve the latest edits.');
   const nextDraft={...clone(defaults.configuration),id:newId()};
   const nextConfigurations=[...configurations,...valid.configurations];
   // Preserve edits durably before replacing the draft. Never rewrite snapshots.
   if(!saveReady)throw new Error('Saved data needs attention. Export all data before loading updated defaults.');
   const warning=persist({schemaVersion:1,draft:nextDraft,configurations:nextConfigurations,conversations:controller.getSnapshot().conversations,activeId:controller.getSnapshot().activeId});
   if(warning)throw new Error(warning);
   setConfigurations(nextConfigurations);setDraft(nextDraft);
   setNotice('Updated defaults loaded. Your previous draft is in Saved configurations; existing conversations are unchanged.');
  } catch(error){if(!abort.signal.aborted&&mounted.current)setNotice(errorText(error));}
  finally{if(!abort.signal.aborted&&mounted.current)setSaveBusy(false);}
 };

 const exportBundle=(all:boolean):ExportBundle=>({schemaVersion:1,configurations:draft?[clone(draft),...configurations.filter(c=>c.id!==draft.id)]:configurations,conversations:all?chat.conversations:[]});
 const exportData=(all:boolean)=>{try{downloadJson(exportBundle(all),all?'csat-all-data.json':'csat-configurations.json');setNotice('Export prepared. Browser-local data is not shared across devices.');}catch{setNotice('Export could not start. Check browser download permissions.');}};
 const importFile=async(file:File)=>{
  if(importBusy)return;
  const abort=new AbortController();importing.current=abort;setImportBusy(true);setNotice(null);
  try {
   if(file.size>20*1024*1024)throw new Error('Import is too large. The maximum file size is 20 MB.');
   let value:unknown;try{value=JSON.parse(await file.text());}catch{throw new Error('This file is not valid JSON. Select a version 1 CSAT export.');}
   const additions=await mergeImport({schemaVersion:1,configurations:[],conversations:[]},value,input=>api.validate(input,abort.signal));
   if(abort.signal.aborted||!mounted.current)return;
   setConfigurations(current=>[...current,...additions.configurations]);controller.append(additions.conversations);
   setNotice('Imported '+additions.configurations.length+' configurations and '+additions.conversations.length+' conversations with fresh IDs. Existing records were preserved.');
  }catch(error){if(!abort.signal.aborted&&mounted.current)setNotice(errorText(error));}
  finally{if(!abort.signal.aborted&&mounted.current)setImportBusy(false);}
 };
 const refreshHealth=()=>setShowConfiguration(true);
 if(participant)return <ParticipantApp draft={draft} defaults={defaults} health={health} bootError={bootError} storageWarning={storageWarning} notice={notice} active={active} conversations={chat.conversations} waiting={chat.waiting} newBusy={newBusy} controller={controller} onRetryBoot={()=>setEpoch(value=>value+1)} onNew={()=>void startConversation()} onNotice={setNotice}/>;
 return <div className={'app '+(chatOnly?'chat-only':'')}>
  <header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>CSAT Prompt Stack Playground</h1></a>
   <div className="header-tools"><button className={'connection '+(health?.configured?'configured':'')} aria-label="Check configuration status" onClick={refreshHealth}><span className="status-dot" aria-hidden="true"/>{health?.configured?'Configured (untested)':health?'Model not configured':'Check configuration'}</button>
    <button className="button secondary" onClick={()=>setShowPrompt(true)} disabled={!draft}>View Prompt</button>
    {draft&&<WorkspaceMenu onLoadDefaults={()=>void loadUpdatedDefaults()} draft={draft} configurations={configurations} saveBusy={saveBusy} importBusy={importBusy} chatOnly={chatOnly} onChange={changeDraft} onSave={()=>void saveConfiguration()} onLoad={value=>{setDraft({...clone(value),id:newId()});setNotice('Saved configuration loaded into the draft.');}} onExport={exportData} onImport={()=>inputFile.current?.click()} onChatOnly={()=>setChatOnly(value=>!value)} onRefresh={()=>void refreshHealth()} onAddRuntime={()=>changeDraft({modules:[...draft.modules,createModule(Math.max(-1,...draft.modules.map(m=>m.order))+1,'runtime')]})}/>}
   </div></header>
  {storageWarning&&<div className="global-notice"><Notice kind="warning">{storageWarning} <button className="text-button" onClick={()=>exportData(true)}>Export all data</button></Notice></div>}
  {notice&&<div className="global-notice"><Notice>{notice}<button className="dismiss" aria-label="Dismiss notification" onClick={()=>setNotice(null)}>×</button></Notice></div>}
  {previewError&&<div className="global-notice"><Notice kind="error">Draft could not compile: {previewError} Review your module conditions or scenario details.</Notice></div>}
  {bootError?<main className="loading-screen" id="main"><h2>Start the local API to open the workspace</h2><p>{bootError}</p><p>The frontend expects the backend at the configured API proxy target.</p><button className="button primary" onClick={()=>setEpoch(value=>value+1)}>Retry connection</button></main>:!draft||!defaults?<main className="loading-screen" id="main"><div className="loading-line"/><p>Opening the research workspace…</p></main>:<>
   <nav className="mobile-tabs" aria-label="Workspace panels">{(['stack','chat'] as const).map(key=><button key={key} aria-current={panel===key?'page':undefined} onClick={()=>setPanel(key)}>{key==='stack'?'Draft modules':'Conversation'}</button>)}</nav>
   <main id="main" className="workspace" data-panel={panel} ref={workspace} style={{'--stack-width':stackWidth+'px'} as CSSProperties}>
    <StackPanel draft={draft} defaults={defaults} onChange={changeDraft}/>
    {!chatOnly&&<SplitDivider width={stackWidth} onChange={setStackWidth} container={workspace}/>}
    <ChatPanel scenario={draft.scenario} draftChanged={Boolean(active&&JSON.stringify(active.configuration)!==JSON.stringify(draft))} active={active} conversations={chat.conversations} waiting={chat.waiting} health={health} newBusy={newBusy} onNew={()=>void startConversation()} onSwitch={id=>{creation.current?.abort();setNewBusy(false);controller.switchTo(id);}} onSend={text=>{void controller.send(text).catch(error=>setNotice(errorText(error)));}} onRetry={()=>{void controller.retry().catch(error=>setNotice(errorText(error)));}} onCancel={controller.cancel} onRefresh={()=>void refreshHealth()}/>

   </main>
   <footer className="app-footer"><span>Exploratory workspace / Behavior not validated</span></footer>
  </>}
  {showConfiguration&&<ConfigurationDialog onClose={()=>setShowConfiguration(false)} onStatus={setHealth} workspaceReady={Boolean(draft)} starting={newBusy} onStart={()=>{setShowConfiguration(false);void startConversation();}} onOpenWorkspace={()=>{setShowConfiguration(false);setEpoch(value=>value+1);}}/>}
  {showPrompt&&<Dialog title="Prompt inspector" onClose={()=>setShowPrompt(false)}><PromptPanel preview={preview} active={active} loading={previewBusy} error={previewError}/></Dialog>}
  <input ref={inputFile} className="sr-only" type="file" accept=".json,application/json" aria-label="Import JSON export" onChange={e=>{const file=e.target.files?.[0];if(file)void importFile(file);e.target.value='';}}/>
 </div>;
}

interface ParticipantProps {
 draft:Configuration|null; defaults:Defaults|null; health:Health|null; bootError:string|null; storageWarning:string|null; notice:string|null;
 active:Conversation|undefined; conversations:Conversation[]; waiting:boolean; newBusy:boolean;
 controller:ChatController; onRetryBoot:()=>void; onNew:()=>void; onNotice:(notice:string|null)=>void;
}
/** Participant-facing shell: case information and the chat only. Configuration, prompts, conditions and model metadata are not rendered. */
function ParticipantApp({draft,defaults,health,bootError,storageWarning,notice,active,conversations,waiting,newBusy,controller,onRetryBoot,onNew,onNotice}:ParticipantProps) {
 const unavailable='The chat service is unavailable right now. Please tell the researcher.';
 return <div className="app chat-only participant-view">
  <header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>Customer Service Chat</h1></a></header>
  {storageWarning&&<div className="global-notice"><Notice kind="warning">This browser could not save the session. Please tell the researcher before closing this page.</Notice></div>}
  {notice&&<div className="global-notice"><Notice>{notice}<button className="dismiss" aria-label="Dismiss notification" onClick={()=>onNotice(null)}>×</button></Notice></div>}
  {bootError?<main className="loading-screen" id="main"><h2>Chat unavailable</h2><p>{unavailable}</p><button className="button primary" onClick={onRetryBoot}>Try again</button></main>:!draft||!defaults?<main className="loading-screen" id="main"><div className="loading-line"/><p>Opening the chat…</p></main>:
   <main id="main" className="workspace">
    <ChatPanel participant scenario={draft.scenario} draftChanged={false} active={active} conversations={conversations} waiting={waiting} health={health} newBusy={newBusy} onNew={onNew} onSwitch={id=>controller.switchTo(id)} onSend={text=>{void controller.send(text).catch(()=>onNotice(unavailable));}} onRetry={()=>{void controller.retry().catch(()=>onNotice(unavailable));}} onCancel={controller.cancel} onRefresh={()=>{}}/>
   </main>}
  <footer className="app-footer"><span>Simulated customer service conversation</span></footer>
 </div>;
}
