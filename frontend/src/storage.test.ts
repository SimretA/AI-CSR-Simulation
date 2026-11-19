import { describe, expect, it, vi } from 'vitest';
import { mergeImport, persist, readSaved, STORAGE_KEY } from './storage';
import { createConversation } from './chat';
import { createModule } from './configuration';
import { configuration, compilation } from './test/fixtures';
describe('validated additive import and local persistence', () => {
 it('validates before merging and gives imported records fresh IDs without changing frozen configuration IDs', async () => {
  const config=configuration(); const session=createConversation(config,compilation(),null);
  const bundle={schemaVersion:1 as const,configurations:[config],conversations:[session]};
  const validate=vi.fn(async value=>value);
  const merged=await mergeImport(bundle,bundle,validate);
  expect(validate).toHaveBeenCalledWith(bundle);
  expect(merged.configurations).toHaveLength(2); expect(merged.conversations).toHaveLength(2);
  expect(merged.configurations[1].id).not.toBe(config.id);
  expect(merged.conversations[1].id).not.toBe(session.id);
  expect(merged.conversations[1].configuration.id).toBe(config.id);
  expect(merged.conversations[0]).toBe(session);
 });
 it('does not merge rejected imports', async () => {
  const original={schemaVersion:1 as const,configurations:[configuration()],conversations:[]};
  await expect(mergeImport(original,{schemaVersion:99},async()=>{throw new Error('Unsupported schema version');})).rejects.toThrow(/Unsupported/);
  expect(original.configurations).toHaveLength(1);
 });
 it('reports quota failure while leaving in-memory edits intact', () => {
  const state={schemaVersion:1 as const,draft:configuration(),configurations:[],conversations:[],activeId:null};
  const storage={setItem:vi.fn(()=>{throw new DOMException('Quota exceeded','QuotaExceededError');})};
  expect(persist(state,storage)).toMatch(/export/i);
  expect(state.draft.basePrompt).toBe('Serve the customer truthfully.');
 });
 it('reports corrupt storage without losing access to defaults', () => {
  const result=readSaved({getItem:()=>'{corrupt'});
  expect(result.state).toBeNull(); expect(result.warning).toMatch(/read/i);
 });
 it('uses a versioned project-specific key and recovers interrupted turns as cancelled', () => {
  const session=createConversation(configuration(),compilation(),null);
  session.messages=[{id:'turn',role:'user',content:'Help',status:'pending'}];
  const raw={schemaVersion:1,draft:configuration(),configurations:[],conversations:[session],activeId:session.id};
  const getItem=vi.fn(()=>JSON.stringify(raw)); const saved=readSaved({getItem});
  expect(getItem).toHaveBeenCalledWith(STORAGE_KEY);
  expect(saved.state?.conversations[0].messages[0].status).toBe('cancelled');
 });

 it('rejects a structurally corrupt saved draft instead of crashing the editors',()=>{
  const result=readSaved({getItem:()=>JSON.stringify({schemaVersion:1,draft:{},configurations:[],conversations:[],activeId:null})});
  expect(result.state).toBeNull();expect(result.warning).toMatch(/read/i);
 });
 it('normalizes unfinished imported messages and leaves existing history untouched',async()=>{
  const session=createConversation(configuration(),compilation(),null);
  session.messages=[{id:'pending',role:'user',content:'Help',status:'pending'}];
  const existing={schemaVersion:1 as const,configurations:[],conversations:[]};
  const merged=await mergeImport(existing,{schemaVersion:1,configurations:[],conversations:[session]},async input=>input as typeof existing);
  expect(merged.conversations[0].messages[0].status).toBe('cancelled');
  expect(merged.conversations[0].messages[0].id).not.toBe('pending');
  expect(session.messages[0].status).toBe('pending');
 });


 it('round-trips backend-valid nullable source and option metadata through import and storage',async()=>{
  const config=configuration();
  const module=createModule(0);
  module.evidence.sources=[{title:'Supplied source',location:'Verification pending',verification:'supplied-unverified',authors:null,year:null,url:null,doi:null,excerpt:null}];
  module.options[1]={...module.options[1],promptText:null,runtime:null};
  config.modules=[module];
  const bundle={schemaVersion:1 as const,configurations:[config],conversations:[]};
  const merged=await mergeImport({schemaVersion:1,configurations:[],conversations:[]},bundle,async()=>bundle);
  let json='';
  const storage={setItem:(_key:string,value:string)=>{json=value;},getItem:()=>json};
  expect(persist({...merged,draft:merged.configurations[0],activeId:null},storage)).toBeNull();
  const restored=readSaved(storage);
  expect(restored.warning).toBeNull();
  expect(restored.state?.draft.modules[0].evidence.sources[0]).toMatchObject({authors:null,year:null,url:null,doi:null,excerpt:null});
  expect(restored.state?.draft.modules[0].options[1]).toMatchObject({promptText:null,runtime:null});
 });

});

describe('saved drafts and the unified policy text',()=>{
 const read=(draft:unknown)=>readSaved({getItem:()=>JSON.stringify({schemaVersion:1,draft,configurations:[],conversations:[],activeId:null})});
 it('reads drafts with the policy document and drafts saved before it existed, and rejects a malformed one',()=>{
  expect(read(configuration()).state?.draft.policyText).toBe(configuration().policyText);
  const {policyText:_unused,...earlier}=configuration();
  expect(read(earlier).state?.draft).toEqual(earlier);
  expect(read({...configuration(),policyText:['not text']}).state).toBeNull();
 });
});
