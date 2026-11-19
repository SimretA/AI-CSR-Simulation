import { useEffect, useRef, useState, useSyncExternalStore, type CSSProperties } from 'react';
import { api, ApiError, errorText } from './api';
import { ChatController, createConversation } from './chat';
import { clone, hasUnifiedPolicy, hiddenSettings, newId, reviseConfiguration, standardize, unifyPolicy } from './configuration';
import { downloadJson, mergeImport, persist, readSaved, readSetAside, setAsideDraft } from './storage';
import { Notice } from './fields';
import { downloadText } from './observations';
import { StackPanel } from './StackPanel';
import { ChatPanel } from './ChatPanel';
import { PromptPanel } from './PromptPanel';
import { Dialog } from './Dialog';
import { WorkspaceMenu } from './WorkspaceMenu';
import { ConfigurationDialog } from './ConfigurationDialog';
import { SplitDivider, useStackWidth } from './SplitDivider';
import { LoginScreen } from './LoginScreen';
import { ParticipantChat, ParticipantLinkRequired } from './ParticipantChat';
import { ParticipantSessionsDialog } from './ParticipantSessionsDialog';
import { ObservationDialog } from './ObservationDialog';
import type { ViewMode } from './viewMode';
import type { Compilation, Configuration, Defaults, ExportBundle, Health, SessionInfo } from './types';

/** Researcher workspace (sign-in required when the backend has a password) or the participant chat for a server-side session token. */
export default function App({mode='researcher',participantToken=null}:{mode?:ViewMode;participantToken?:string|null}={}) {
 const participant=mode==='participant';
 const [session,setSession]=useState<SessionInfo|null>(null);
 const [showSessions,setShowSessions]=useState(false);
 const [showObservation,setShowObservation]=useState(false);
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
 const [setAside,setSetAside]=useState(()=>participant?0:readSetAside().length);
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
  if(participant)return()=>{mounted.current=false;abort.abort();};
  void (async()=>{
   try {
    const info=await api.session(abort.signal);
    if(abort.signal.aborted)return;
    setSession(info);
    if(info.authRequired&&!info.role)return; // The sign-in screen takes over; nothing else is requested until a session exists.
    const [initial,status]=await Promise.all([api.defaults(abort.signal),api.health(abort.signal)]);
    if(abort.signal.aborted)return;
    setDefaults(initial);setHealth(status);
    const saved=readSaved();let ready=!saved.warning;setStorageWarning(saved.warning);
    if(saved.state) {
     try {
      const valid=await api.validate({schemaVersion:1,configurations:saved.state.configurations,conversations:saved.state.conversations},abort.signal);
      if(abort.signal.aborted)return;
      setConfigurations(valid.configurations);controller.replace(valid.conversations,saved.state.activeId);
      const stored=saved.state.draft;
      if(!hasUnifiedPolicy(stored)) {
       // A draft from before the single policy document: carry its rules over and keep the original downloadable. Saved configurations and conversations are not rewritten.
       const failure=setAsideDraft(stored,'Converted to the single CSR policy document; this is the draft as it was before.');setSetAside(readSetAside().length);
       setNotice('This draft used the earlier policy format. The rules it was using are now one CSR Policy document; none were replaced by defaults. '+(failure??'The draft as it was is kept under Menu > Download set-aside drafts.')+' To adopt the new default policy, use Reset to default policy.');
      }
      setDraft(unifyPolicy(stored));
     } catch(error) {
      if(abort.signal.aborted)return;
      ready=false;setStorageWarning('Saved records did not pass backend validation. Existing browser data is preserved; new work remains in memory. Export before closing. '+errorText(error));setDraft(unifyPolicy(clone(initial.configuration)));
     }
    } else {setDraft(unifyPolicy(clone(initial.configuration)));}
    setSaveReady(ready);
   } catch(error) {if(!abort.signal.aborted)setBootError(errorText(error));}
  })();
  return()=>{mounted.current=false;abort.abort();creation.current?.abort();importing.current?.abort();saving.current?.abort();controller.dispose();};
 },[controller,epoch,participant]);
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

 /** Replaces the draft only after the current one is safely kept: as a saved configuration, or set aside when the backend rejects it. */
 const replaceDraft=async(next:(current:Configuration,defaults:Defaults)=>Configuration,done:string)=>{
  if(!draft||!defaults||saveBusy)return;
  const abort=new AbortController();saving.current=abort;setSaveBusy(true);
  const previous={...clone(draft),id:newId()};
  try {
   let kept:Configuration[]=[];let unsupported:string|null=null;
   try {kept=(await api.validate({schemaVersion:1,configurations:[previous],conversations:[]},abort.signal)).configurations;}
   catch(error) {
    // A draft the backend rejects (typically one saved by an older build on the same address) can never become a saved configuration.
    // Refusing here left no way back to a valid draft, so every later request (compile, participant session) kept failing with 422.
    if(!(error instanceof ApiError)||error.status!==422)throw error;
    unsupported=error.message;
   }
   if(abort.signal.aborted||!mounted.current)return;
   if(latestDraft.current.draft!==draft||latestDraft.current.configurations!==configurations)throw new Error('The draft or saved configurations changed. Try again to preserve the latest edits.');
   const nextDraft={...next(clone(draft),defaults),id:newId()};
   const nextConfigurations=[...configurations,...kept];
   // Preserve edits durably before replacing the draft. Never rewrite snapshots.
   if(!saveReady)throw new Error('Saved data needs attention. Export all data before replacing the draft.');
   if(unsupported!==null){const failure=setAsideDraft(draft,unsupported);if(failure)throw new Error(failure);}
   const warning=persist({schemaVersion:1,draft:nextDraft,configurations:nextConfigurations,conversations:controller.getSnapshot().conversations,activeId:controller.getSnapshot().activeId});
   if(warning)throw new Error(warning);
   setConfigurations(nextConfigurations);setDraft(nextDraft);setSetAside(readSetAside().length);
   setNotice(done+(unsupported!==null?' Your previous draft is not valid in this version of the app, so it was set aside in this browser instead of being saved as a configuration; nothing was deleted. Download it with Menu > Download set-aside drafts. Existing conversations are unchanged.':' Your previous draft is in Saved configurations; existing conversations are unchanged.'));
  } catch(error){if(!abort.signal.aborted&&mounted.current)setNotice(errorText(error));}
  finally{if(!abort.signal.aborted&&mounted.current)setSaveBusy(false);}
 };
 const loadUpdatedDefaults=()=>replaceDraft((_current,latest)=>unifyPolicy(clone(latest.configuration)),'Updated defaults loaded.');
 // The explicit way back from settings the screen no longer shows: only those settings change, and the draft as it was is kept first.
 const applyStandardSettings=()=>replaceDraft((current,latest)=>standardize(current,latest.configuration),'Standard settings applied: the configuration is now exactly what this screen shows.');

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
 const signOut=async()=>{controller.cancel();try{await api.logout();}catch{/* The reload below re-checks the session either way. */}if(mounted.current){setDraft(null);setEpoch(value=>value+1);}};
 if(participant)return participantToken?<ParticipantChat token={participantToken}/>:<ParticipantLinkRequired/>;
 if(session?.authRequired&&!session.role)return <div className="app"><header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>CSAT Prompt Stack Playground</h1></a></header><LoginScreen onSignedIn={()=>setEpoch(value=>value+1)}/></div>;
 return <div className={'app '+(chatOnly?'chat-only':'')}>
  <header className="app-header"><a className="brand" href="#main"><span className="brand-mark" aria-hidden="true">S</span><h1>CSAT Prompt Stack Playground</h1></a>
   <div className="header-tools"><button className={'connection '+(health?.configured?'configured':'')} aria-label="Check configuration status" onClick={refreshHealth}><span className="status-dot" aria-hidden="true"/>{health?.configured?'Configured (untested)':health?'Model not configured':'Check configuration'}</button>
    <button className="button secondary" onClick={()=>setShowPrompt(true)} disabled={!draft}>View Prompt</button>
    {draft&&<WorkspaceMenu onLoadDefaults={()=>void loadUpdatedDefaults()} draft={draft} configurations={configurations} saveBusy={saveBusy} importBusy={importBusy} chatOnly={chatOnly} onChange={changeDraft} onSave={()=>void saveConfiguration()} onLoad={value=>{setDraft({...unifyPolicy(clone(value)),id:newId()});setNotice(hasUnifiedPolicy(value)?'Saved configuration loaded into the draft.':'Saved configuration loaded into the draft. It used the earlier policy format, so its rules were combined into the single CSR Policy document; the saved copy is unchanged.');}} onExport={exportData} onImport={()=>inputFile.current?.click()} onChatOnly={()=>setChatOnly(value=>!value)} onRefresh={()=>void refreshHealth()} authRequired={session?.authRequired===true} onSignOut={()=>void signOut()} onParticipantSessions={()=>setShowSessions(true)} onObserve={()=>setShowObservation(true)} setAsideCount={setAside} onDownloadSetAside={()=>{try{downloadText(JSON.stringify(readSetAside(),null,2),'csat-set-aside-drafts.json','application/json');setNotice('Set-aside drafts downloaded. They stay in this browser until site data is cleared.');}catch{setNotice('Export could not start. Check browser download permissions.');}}}/>}
   </div></header>
  {storageWarning&&<div className="global-notice"><Notice kind="warning">{storageWarning} <button className="text-button" onClick={()=>exportData(true)}>Export all data</button></Notice></div>}
  {notice&&<div className="global-notice"><Notice>{notice}<button className="dismiss" aria-label="Dismiss notification" onClick={()=>setNotice(null)}>×</button></Notice></div>}
  {previewError&&<div className="global-notice"><Notice kind="error">Draft could not compile: {previewError} Review your module conditions or scenario details. If this draft came from an older version of the app, use Menu &gt; Load updated defaults: the old draft is set aside for download, not deleted.</Notice></div>}
  {bootError?<main className="loading-screen" id="main"><h2>Start the local API to open the workspace</h2><p>{bootError}</p><p>The frontend expects the backend at the configured API proxy target.</p><button className="button primary" onClick={()=>setEpoch(value=>value+1)}>Retry connection</button></main>:!draft||!defaults?<main className="loading-screen" id="main"><div className="loading-line"/><p>Opening the research workspace…</p></main>:<>
   <nav className="mobile-tabs" aria-label="Workspace panels">{(['stack','chat'] as const).map(key=><button key={key} aria-current={panel===key?'page':undefined} onClick={()=>setPanel(key)}>{key==='stack'?'Draft modules':'Conversation'}</button>)}</nav>
   <main id="main" className="workspace" data-panel={panel} ref={workspace} style={{'--stack-width':stackWidth+'px'} as CSSProperties}>
    <StackPanel draft={draft} defaults={defaults} onChange={changeDraft} onStandardize={()=>void applyStandardSettings()} busy={saveBusy}/>
    {!chatOnly&&<SplitDivider width={stackWidth} onChange={setStackWidth} container={workspace}/>}
    <ChatPanel scenario={draft.scenario} hiddenInSnapshot={active?hiddenSettings(active.configuration,defaults.configuration):[]} draftChanged={Boolean(active&&JSON.stringify(active.configuration)!==JSON.stringify(draft))} active={active} conversations={chat.conversations} waiting={chat.waiting} health={health} newBusy={newBusy} onNew={()=>void startConversation()} onSwitch={id=>{creation.current?.abort();setNewBusy(false);controller.switchTo(id);}} onSend={text=>{void controller.send(text).catch(error=>setNotice(errorText(error)));}} onRetry={()=>{void controller.retry().catch(error=>setNotice(errorText(error)));}} onCancel={controller.cancel} onRefresh={()=>void refreshHealth()} onObserve={()=>setShowObservation(true)}/>

   </main>
   <footer className="app-footer"><span>Exploratory workspace / Behavior not validated</span></footer>
  </>}
  {showConfiguration&&<ConfigurationDialog onClose={()=>setShowConfiguration(false)} onStatus={setHealth} workspaceReady={Boolean(draft)} starting={newBusy} onStart={()=>{setShowConfiguration(false);void startConversation();}} onOpenWorkspace={()=>{setShowConfiguration(false);setEpoch(value=>value+1);}}/>}
  {showPrompt&&<Dialog title="Prompt inspector" onClose={()=>setShowPrompt(false)}><PromptPanel preview={preview} active={active} loading={previewBusy} error={previewError}/></Dialog>}
  {showSessions&&draft&&<ParticipantSessionsDialog draft={draft} onClose={()=>setShowSessions(false)}/>}
  {showObservation&&<ObservationDialog active={active} onClose={()=>setShowObservation(false)}/>}
  <input ref={inputFile} className="sr-only" type="file" accept=".json,application/json" aria-label="Import JSON export" onChange={e=>{const file=e.target.files?.[0];if(file)void importFile(file);e.target.value='';}}/>
 </div>;
}
