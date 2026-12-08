import type { Configuration, Module } from './types';
export const clone = <T,>(value:T):T => JSON.parse(JSON.stringify(value)) as T;
export const newId = ():string => crypto.randomUUID();
export function createModule(order:number,kind:'prompt'|'runtime'='prompt'):Module {
 return { id:newId(),name:kind==='runtime'?'Custom response delay':'Custom module',definition:'Describe the behavior this module controls.',scope:'Only the documented behavior.',exclusions:'Preserve facts, permitted actions, and basic courtesy.',applicability:'When relevant to the customer service task.',kind,enabled:false,order,selectedOption:'high',revision:1,
 options:kind==='prompt'?[{key:'high',label:'High',promptText:'Write the instructions for this condition.'},{key:'low',label:'Low',promptText:'Write the instructions for this condition.'}]:[{key:'high',label:'High',runtime:{targetDelayMs:2000}},{key:'low',label:'Low',runtime:{targetDelayMs:8000}}],
 evidence:{sources:[],originalDefinition:'Not established.',originalMeasurement:'Not established.',adaptation:'Researcher-authored prototype instructions.',limitations:'Provisional manipulation; generated behavior is not validated.',examplesAuthorCreated:true,localVerification:'not-applicable',behavioralValidation:'not-validated'} };
}
export function reviseConfiguration(value:Configuration,patch:Partial<Configuration>):Configuration {return {...value,...patch,revision:value.revision+1};}
/** Swaps a module with its neighbor in prompt order. Every module has a card, so the neighbor on the screen is the neighbor in the prompt. */
export function reorderModules(modules:Module[],id:string,direction:-1|1):Module[] {
 const ordered=[...modules].sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id)); const index=ordered.findIndex(m=>m.id===id); const target=index+direction;
 if(index<0||target<0||target>=ordered.length)return modules;
 [ordered[index],ordered[target]]=[ordered[target],ordered[index]];
 return ordered.map((module,order)=>({...module,order,revision:module.revision+1}));
}
/** A researcher-made module: any module that is not one of the built-in modules of the defaults. */
export const isCustomModule=(module:Module,defaults:Configuration):boolean=>!defaults.modules.some(item=>item.id===module.id);
/** A new custom module for the end of the prompt order, named so that it can be told apart from the ones already there. */
export function addedModule(modules:Module[]):Module {
 const names=new Set(modules.map(module=>module.name));let name='Custom module';
 for(let number=2;names.has(name);number++)name='Custom module '+number;
 return {...createModule(Math.max(-1,...modules.map(module=>module.order))+1),name};
}
/** Scenario fields from before the case record. The screen does not show them; text left in one is still compiled after the case record. */
export const EARLIER_SCENARIO_FIELDS:{key:'policies'|'requiredInformation'|'permittedAssistance';label:string}[]=[
 {key:'policies',label:'Scenario-specific rules'},
 {key:'requiredInformation',label:'Information the customer may need to supply'},
 {key:'permittedAssistance',label:'Available actions and alternatives'}
];
/** The parts of a built-in module that reach the prompt but cannot be edited on the screen. */
const fixedPart=(module:Module):string=>JSON.stringify([module.name,module.definition,module.scope,module.exclusions,module.applicability,module.kind,module.options.map(option=>[option.key,option.label])]);
/** Settings that affect the CSR prompt (or the module list) but have no control on the configuration screen. A draft made from the
 *  current defaults has none. Older drafts and saved configurations may: this list is what keeps them from acting as unseen variables. */
export function hiddenSettings(value:Configuration,defaults:Configuration):string[] {
 const found:string[]=[];
 if(value.basePrompt!==defaults.basePrompt)found.push('The base prompt differs from the standard one.');
 for(const field of EARLIER_SCENARIO_FIELDS)if(value.scenario[field.key].trim())found.push('The earlier scenario field "'+field.label+'" holds text.');
 for(const module of [...value.modules].sort((a,b)=>a.order-b.order||a.id.localeCompare(b.id))) {
  if(!module.enabled)continue;
  // A custom module has no fixed part: its card edits every text it sends. A built-in module does.
  const builtin=defaults.modules.find(item=>item.id===module.id);
  if(builtin&&fixedPart(module)!==fixedPart(builtin))found.push('"'+builtin.name+'" has a name, definition or set of conditions that differs from the standard module.');
 }
 for(const builtin of defaults.modules)if(!value.modules.some(module=>module.id===builtin.id))found.push('The standard module "'+builtin.name+'" is missing.');
 return found;
}
/** The same configuration with every hidden setting brought back to the standard, so that what the screen shows is all there is.
 *  Nothing is deleted: earlier scenario text moves into the case record under headings, edited condition instructions are kept,
 *  and custom modules are left as they are (their cards show everything they send). Callers keep a copy of the original first. */
export function standardize(value:Configuration,defaults:Configuration):Configuration {
 const scenario=value.scenario;
 const earlier=EARLIER_SCENARIO_FIELDS.filter(field=>scenario[field.key].trim());
 const facts=earlier.length?[scenario.facts.trimEnd(),...earlier.map(field=>'## '+field.label+'\n\n'+scenario[field.key].trim())].filter(Boolean).join('\n\n'):scenario.facts;
 const modules=value.modules.map(module=>{
  const builtin=defaults.modules.find(item=>item.id===module.id);
  if(!builtin||fixedPart(module)===fixedPart(builtin))return module;
  const options=clone(builtin.options).map(option=>{const mine=module.kind===builtin.kind?module.options.find(item=>item.key===option.key):undefined;
   return mine?{...option,...(builtin.kind==='prompt'&&mine.promptText?.trim()?{promptText:mine.promptText}:{}),...(builtin.kind==='runtime'&&mine.runtime?{runtime:mine.runtime}:{})}:option;});
  return {...clone(builtin),options,enabled:module.enabled,order:module.order,revision:module.revision+1,selectedOption:options.some(option=>option.key===module.selectedOption)?module.selectedOption:builtin.selectedOption};
 });
 let order=Math.max(-1,...modules.map(module=>module.order));
 for(const builtin of defaults.modules)if(!modules.some(module=>module.id===builtin.id))modules.push({...clone(builtin),enabled:false,order:++order});
 return {...value,basePrompt:defaults.basePrompt,scenario:{...scenario,facts,policies:'',requiredInformation:'',permittedAssistance:''},modules,revision:value.revision+1};
}
/** True when the configuration already carries the single CSR policy document. */
export const hasUnifiedPolicy=(value:Configuration):boolean=>typeof value.policyText==='string';
/** Brings a configuration saved in the earlier policy format (scenario rules plus an optional topic-by-topic layer) to the single
 *  policy document. The rules that were in effect are carried over under Markdown headings, never replaced by defaults.
 *  Returns the same object when nothing needs converting. Saved configurations and conversation snapshots are not rewritten. */
export function unifyPolicy(value:Configuration):Configuration {
 if(hasUnifiedPolicy(value))return value;
 const {csrPolicy,...scenario}=value.scenario;
 const parts=[
  ...(scenario.policies.trim()?['## Scenario rules\n\n'+scenario.policies.trim()]:[]),
  ...(csrPolicy?.enabled?csrPolicy.entries.filter(entry=>entry.text.trim()).map(entry=>'## '+entry.title+'\n\n'+entry.text.trim()):[]),
 ];
 return {...value,scenario:{...scenario,policies:''},policyText:parts.join('\n\n')};
}
/** How a configuration carries its CSR policy: a short label for records and a sentence for session details. */
export function policyStatus(value:Configuration):{label:string;detail:string} {
 if(typeof value.policyText==='string')return value.policyText.trim()?{label:'Unified policy',detail:'one shared policy document, included in the prompt'}:{label:'Empty policy',detail:'empty, so the prompt has no policy section'};
 const legacy=value.scenario.csrPolicy;
 if(!legacy)return {label:'Not present',detail:'earlier format, scenario rules only'};
 return legacy.enabled?{label:'On',detail:'earlier topic-by-topic format, included in the prompt'}:{label:'Off',detail:'earlier topic-by-topic format, stored but switched off'};
}
