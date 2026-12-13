import type { ExportBundle, SavedState } from './types';
import { clone, newId } from './configuration';
export const STORAGE_KEY='csat-prompt-stack:v1';
export function persist(state:SavedState,storage:Pick<Storage,'setItem'>|undefined=undefined):string|null {
 try {(storage??window.localStorage).setItem(STORAGE_KEY,JSON.stringify(state));return null;}
 catch {return 'Browser storage is unavailable or full. Your work remains in memory. Export all data before closing this page.';}
}
function hasDraftShape(value:unknown):boolean {
 const record=(item:unknown):item is Record<string,unknown>=>typeof item==='object'&&item!==null&&!Array.isArray(item);
 const text=(item:Record<string,unknown>,keys:string[])=>keys.every(key=>typeof item[key]==='string');
 const optionalText=(item:Record<string,unknown>,keys:string[])=>keys.every(key=>item[key]==null||typeof item[key]==='string');
 if(!record(value)||value.schemaVersion!==1||!text(value,['id','name','basePrompt'])||!optionalText(value,['policyText'])||typeof value.revision!=='number'||!record(value.scenario)||!Array.isArray(value.modules))return false;
 if(!text(value.scenario,['id','name','customerBrief','facts','policies','requiredInformation','permittedAssistance','researcherChecklist']))return false;
 const policy=value.scenario.csrPolicy;
 if(policy!=null&&(!record(policy)||typeof policy.enabled!=='boolean'||!Array.isArray(policy.entries)||!policy.entries.every(entry=>record(entry)&&text(entry,['id','title','text']))))return false;
 if(!optionalText(value.scenario,['searchableRecords','privateCustomerBackground','customerBooking']))return false;
 // The failure settings use the module format and are absent in drafts saved before they existed.
 return [...value.modules,...[value.failure,value.failureRecovery].filter(item=>item!=null)].every(module=>{
  if(!record(module)||!text(module,['id','name','definition','scope','exclusions','applicability','selectedOption'])||!['prompt','runtime'].includes(String(module.kind))||typeof module.enabled!=='boolean'||typeof module.order!=='number'||typeof module.revision!=='number'||!Array.isArray(module.options)||!record(module.evidence))return false;
  if(!module.options.every(option=>record(option)&&text(option,['key','label'])&&optionalText(option,['promptText'])&&(option.runtime==null||(record(option.runtime)&&typeof option.runtime.targetDelayMs==='number'))))return false;
  const evidence=module.evidence;
  if(!text(evidence,['originalDefinition','originalMeasurement','adaptation','limitations','localVerification','behavioralValidation'])||typeof evidence.examplesAuthorCreated!=='boolean'||!Array.isArray(evidence.sources))return false;
  return evidence.sources.every(source=>record(source)&&text(source,['title','location','verification'])&&optionalText(source,['authors','url','doi','excerpt'])&&(source.year==null||typeof source.year==='number'));
 });
}

export function readSaved(storage:Pick<Storage,'getItem'>|undefined=undefined):{state:SavedState|null;warning:string|null} {
 try {
  const raw=(storage??window.localStorage).getItem(STORAGE_KEY);if(!raw)return {state:null,warning:null};
  const data=JSON.parse(raw) as SavedState;
  if(data.schemaVersion!==1||!hasDraftShape(data.draft)||!Array.isArray(data.configurations)||!Array.isArray(data.conversations))throw new Error('Invalid data');
  data.conversations=data.conversations.map(c=>({...c,messages:c.messages.map(m=>m.status==='pending'?{...m,status:'cancelled' as const,error:'Interrupted when this page closed. Retry manually.'}:m)}));
  return {state:data,warning:null};
 } catch {return {state:null,warning:'Saved data could not be read. Defaults are available; no saved records were applied.'};}
}
export async function mergeImport(current:ExportBundle,input:unknown,validate:(input:unknown)=>Promise<ExportBundle>):Promise<ExportBundle> {
 const valid=await validate(input);
 return {schemaVersion:1,configurations:[...current.configurations,...valid.configurations.map(c=>({...clone(c),id:newId()}))],
 conversations:[...current.conversations,...valid.conversations.map(c=>({...clone(c),id:newId(),messages:c.messages.map(m=>({...m,id:newId(),...(m.status==='pending'?{status:'cancelled' as const,error:'Imported unfinished turn. Retry manually.'}: {})}))}))]};
}
/** Drafts that the backend no longer accepts (for example one saved by an older build on the same address) are set aside here,
 *  never deleted, so a researcher can load current defaults and still download the old draft. */
export const SET_ASIDE_KEY='csat-prompt-stack:set-aside-drafts:v1';
export interface SetAsideDraft { setAsideAt:string; reason:string; draft:unknown }
export function readSetAside(storage:Pick<Storage,'getItem'>|undefined=undefined):SetAsideDraft[] {
 try {const data:unknown=JSON.parse((storage??window.localStorage).getItem(SET_ASIDE_KEY)??'[]');return Array.isArray(data)?data as SetAsideDraft[]:[];}
 catch {return [];}
}
export function setAsideDraft(draft:unknown,reason:string,storage:Pick<Storage,'getItem'|'setItem'>|undefined=undefined):string|null {
 try {const target=storage??window.localStorage;target.setItem(SET_ASIDE_KEY,JSON.stringify([...readSetAside(target),{setAsideAt:new Date().toISOString(),reason,draft}]));return null;}
 catch {return 'Browser storage is unavailable or full, so the old draft could not be set aside. Nothing was changed.';}
}
export function downloadJson(bundle:ExportBundle,name:string) {
 const url=URL.createObjectURL(new Blob([JSON.stringify(bundle,null,2)],{type:'application/json'}));
 const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
