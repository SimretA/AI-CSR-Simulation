import type { Configuration, Module } from './types';
export const clone = <T,>(value:T):T => JSON.parse(JSON.stringify(value)) as T;
export const newId = ():string => crypto.randomUUID();
export function createModule(order:number,kind:'prompt'|'runtime'='prompt'):Module {
 return { id:newId(),name:kind==='runtime'?'Custom response delay':'Custom module',definition:'Describe the behavior this module controls.',scope:'Only the documented behavior.',exclusions:'Preserve facts, permitted actions, and basic courtesy.',applicability:'When relevant to the customer service task.',kind,enabled:false,order,selectedOption:'high',revision:1,
 options:kind==='prompt'?[{key:'high',label:'High',promptText:'Write the instructions for this condition.'},{key:'low',label:'Low',promptText:'Write the instructions for this condition.'}]:[{key:'high',label:'High',runtime:{targetDelayMs:2000}},{key:'low',label:'Low',runtime:{targetDelayMs:8000}}],
 evidence:{sources:[],originalDefinition:'Not established.',originalMeasurement:'Not established.',adaptation:'Researcher-authored prototype instructions.',limitations:'Provisional manipulation; generated behavior is not validated.',examplesAuthorCreated:true,localVerification:'not-applicable',behavioralValidation:'not-validated'} };
}
export function reviseConfiguration(value:Configuration,patch:Partial<Configuration>):Configuration {return {...value,...patch,revision:value.revision+1};}
export function reorderModules(modules:Module[],id:string,direction:-1|1):Module[] {
 const ordered=[...modules].sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id)); const index=ordered.findIndex(m=>m.id===id); const target=index+direction;
 if(index<0||target<0||target>=ordered.length)return modules;
 [ordered[index],ordered[target]]=[ordered[target],ordered[index]];
 return ordered.map((module,order)=>({...module,order,revision:module.revision+1}));
}
