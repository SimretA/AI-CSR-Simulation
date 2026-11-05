import type { Conversation } from './types';
import { newId } from './configuration';
/** Researcher observation records: browser-local, separate from conversations, exported as CSV or JSON. */
export const OBSERVATIONS_KEY='csat-prompt-stack:observations:v1';
export type ManipulationSuccess='Yes'|'Partial'|'No'|'Unclear';
export interface Observation {
 id:string; testId:string; recordedAt:string; conversationId:string|null; fingerprint:string|null;
 model:string; scenario:string; emotionalLanguage:string; competenceLanguage:string; moduleOrder:string;
 expectedBehavior:string; observedBehavior:string; manipulationSuccess:ManipulationSuccess; unexpectedBehavior:string; notes:string;
}
export const COLUMNS:(keyof Observation)[]=['testId','recordedAt','model','scenario','emotionalLanguage','competenceLanguage','moduleOrder','expectedBehavior','observedBehavior','manipulationSuccess','unexpectedBehavior','notes','conversationId','fingerprint','id'];
const condition=(conversation:Conversation,moduleId:string)=>{
 const module=conversation.configuration.modules.find(m=>m.id===moduleId);
 if(!module)return 'Not present';
 if(!module.enabled)return 'Disabled';
 return module.options.find(o=>o.key===module.selectedOption)?.label??module.selectedOption;
};
export function prefill(conversation:Conversation,sequence:number):Observation {
 const lastReply=[...conversation.messages].reverse().find(m=>m.role==='assistant'&&m.actualModel);
 return {
  id:newId(), testId:'T'+String(sequence).padStart(3,'0')+'-'+conversation.id.slice(0,8), recordedAt:new Date().toISOString(),
  conversationId:conversation.id, fingerprint:conversation.compilation.fingerprint,
  model:lastReply?.actualModel??conversation.requestedModel??'Not configured',
  scenario:conversation.configuration.scenario.name,
  emotionalLanguage:condition(conversation,'emotional-language'), competenceLanguage:condition(conversation,'problem-solving-competence'),
  moduleOrder:conversation.compilation.sections.map(s=>s.label).join(' > '),
  expectedBehavior:'', observedBehavior:'', manipulationSuccess:'Unclear', unexpectedBehavior:'', notes:'',
 };
}
export function readObservations(storage:Pick<Storage,'getItem'>|undefined=undefined):Observation[] {
 try {const raw=(storage??window.localStorage).getItem(OBSERVATIONS_KEY);if(!raw)return [];const data:unknown=JSON.parse(raw);return Array.isArray(data)?data.filter(isObservation):[];}
 catch {return [];}
}
export function writeObservations(observations:Observation[],storage:Pick<Storage,'setItem'>|undefined=undefined):string|null {
 try {(storage??window.localStorage).setItem(OBSERVATIONS_KEY,JSON.stringify(observations));return null;}
 catch {return 'Browser storage is unavailable or full. Export your observations before closing this page.';}
}
function isObservation(value:unknown):value is Observation {
 return typeof value==='object'&&value!==null&&COLUMNS.every(key=>key==='conversationId'||key==='fingerprint'?true:typeof (value as Record<string,unknown>)[key]==='string');
}
const cell=(value:unknown)=>{const text=value==null?'':String(value);return /[",\r\n]/.test(text)?'"'+text.replace(/"/g,'""')+'"':text;};
export function toCsv(observations:Observation[]):string {
 return [COLUMNS.join(','),...observations.map(o=>COLUMNS.map(key=>cell(o[key])).join(','))].join('\r\n')+'\r\n';
}
export function downloadText(text:string,name:string,type:string) {
 const url=URL.createObjectURL(new Blob([text],{type}));
 const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
