import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ChatController, createConversation } from './chat';
import { configuration, compilation, deferred } from './test/fixtures';
import type { ChatResponse, ChatRequest } from './types';

describe('conversation integrity and buffered timing', () => {
 beforeEach(() => vi.useFakeTimers());
 afterEach(() => vi.useRealTimers());
 function setup(delay = 2000) {
  const response = deferred<ChatResponse>();
  const chat = vi.fn((_body: ChatRequest, _signal: AbortSignal) => response.promise);
  const controller = new ChatController({ chat, beforeDisplay: async()=>{}, now: () => performance.now(), visibility: () => 'visible' });
  const session = createConversation(configuration(), compilation(delay), 'requested-model');
  controller.add(session);
  const resolve = () => { const body = chat.mock.calls[0][0]; response.resolve({text:'A full reply',actualModel:'actual-model',modelLatencyMs:123,fingerprint:body.fingerprint,sessionId:body.sessionId,requestId:body.requestId}); };
  return { controller, response, chat, session, resolve };
 }
 it('freezes full configuration, compilation and model independently from the draft', () => {
  const draft=configuration(); const compiled=compilation(); const session=createConversation(draft,compiled,'model');
  draft.basePrompt='Changed'; draft.scenario.facts='Changed'; compiled.prompt='Changed';
  expect(session.configuration.basePrompt).toBe('Serve the customer truthfully.');
  expect(session.configuration.scenario.facts).toBe('Only guidance is available.');
  expect(session.compilation.prompt).toBe('Frozen prompt'); expect(session.requestedModel).toBe('model');
 });
 it('requests immediately, buffers the entire reply until the target and records timing', async () => {
  const { controller, chat, resolve }=setup(); const pending=controller.send('Help');
  expect(chat).toHaveBeenCalledOnce(); resolve(); await vi.advanceTimersByTimeAsync(1999);
  expect(controller.getSnapshot().conversations[0].messages).toHaveLength(1);
  expect(controller.getSnapshot().waiting).toBe(true);
  await vi.advanceTimersByTimeAsync(1); await pending;
  const messages=controller.getSnapshot().conversations[0].messages;
  expect(messages).toHaveLength(2); expect(messages[1].content).toBe('A full reply');
  expect(messages[1].timing?.actualVisibleLatencyMs).toBe(2000);
  expect(messages[1].timing?.modelLatencyMs).toBe(123);
  expect(messages[1].actualModel).toBe('actual-model');
 });
 it('displays at arrival when generation is slower than target', async () => {
  const { controller, resolve }=setup(); const pending=controller.send('Help');
  await vi.advanceTimersByTimeAsync(3000); resolve(); await pending;
  expect(controller.getSnapshot().conversations[0].messages[1].timing?.actualVisibleLatencyMs).toBe(3000);
 });
 it('displays errors immediately and retries the same user turn without duplication', async () => {
  const {controller,response,chat}=setup(8000); const first=controller.send('Help');
  response.reject(new Error('Provider unavailable. Retry manually.')); await first;
  expect(controller.getSnapshot().waiting).toBe(false);
  expect(controller.getSnapshot().conversations[0].messages[0].status).toBe('failed');
  await expect(controller.send('Another turn')).rejects.toThrow(/retry/i);
  chat.mockImplementationOnce(async body=>({text:'Recovered',actualModel:null,modelLatencyMs:10,fingerprint:body.fingerprint,sessionId:body.sessionId,requestId:body.requestId}));
  const retry=controller.retry(); await vi.advanceTimersByTimeAsync(8000); await retry;
  expect(controller.getSnapshot().conversations[0].messages.map(m=>m.role)).toEqual(['user','assistant']);
  expect(chat.mock.calls[1][0].history).toEqual([]);
  expect(chat.mock.calls[1][0].message).toBe('Help');
 });
 it('cancels on switch and ignores a late reply even if the provider ignores abort', async () => {
  const {controller,session,resolve}=setup(); const pending=controller.send('Help');
  const other=createConversation(configuration(),compilation(),'model'); controller.add(other);
  resolve(); await vi.advanceTimersByTimeAsync(5000); await pending;
  expect(controller.getSnapshot().activeId).toBe(other.id);
  expect(controller.getSnapshot().conversations.find(c=>c.id===session.id)?.messages[0].status).toBe('cancelled');
  expect(controller.getSnapshot().conversations.find(c=>c.id===other.id)?.messages).toEqual([]);
 });
 it('aborts a buffered reply on cancellation and prevents duplicate sends', async () => {
  const {controller,chat,resolve}=setup(); const pending=controller.send('Help'); resolve();
  await vi.advanceTimersByTimeAsync(1);
  await expect(controller.send('Duplicate')).rejects.toThrow(/progress/i);
  controller.cancel(); await pending; await vi.advanceTimersByTimeAsync(3000);
  expect(chat).toHaveBeenCalledOnce();
  expect(controller.getSnapshot().conversations[0].messages).toHaveLength(1);
  expect(controller.getSnapshot().conversations[0].messages[0].status).toBe('cancelled');
 });
 it('rejects mismatched response identity and records background visibility', async () => {
  let visibility='visible'; let listener=()=>{};
  const chat=vi.fn(async (body:ChatRequest)=>({text:'Reply',actualModel:null,modelLatencyMs:1,fingerprint:body.fingerprint,sessionId:body.sessionId,requestId:body.requestId}));
  const controller=new ChatController({chat,beforeDisplay:async()=>{},now:()=>performance.now(),visibility:()=>visibility,listenVisibility:cb=>{listener=cb;return()=>{};}});
  controller.add(createConversation(configuration(),compilation(2000),null));
  const pending=controller.send('Help'); visibility='hidden'; listener();
  await vi.advanceTimersByTimeAsync(2500); await pending;
  expect(controller.getSnapshot().conversations[0].messages[1].timing).toMatchObject({backgrounded:true,visibilityAtSubmit:'visible',visibilityAtDisplay:'hidden'});
  chat.mockImplementationOnce(async body=>({text:'Wrong',actualModel:null,modelLatencyMs:1,fingerprint:'wrong',sessionId:body.sessionId,requestId:body.requestId}));
  await controller.send('Next');
  expect(controller.getSnapshot().conversations[0].messages.at(-1)?.status).toBe('failed');
 });
 it('disposal aborts generation and isolates the eventual response', async () => {
  const {controller,chat,resolve}=setup(); const pending=controller.send('Help'); controller.dispose();
  expect(chat.mock.calls[0][1].aborted).toBe(true); resolve(); await pending;
  expect(controller.getSnapshot().conversations[0].messages).toHaveLength(1);
 });

 it('releases visibility listeners immediately when cancellation aborts a provider that never settles',async()=>{
  const removed=vi.fn();
  const controller=new ChatController({chat:()=>new Promise(()=>{}),listenVisibility:()=>removed});
  controller.add(createConversation(configuration(),compilation(),null));
  const pending=controller.send('Help');controller.cancel();await vi.advanceTimersByTimeAsync(0);
  expect(removed).toHaveBeenCalledOnce();await pending;
 });
 it('waits for the display handoff and includes it in monotonic visible latency',async()=>{
  const frame=deferred<void>();
  const controller=new ChatController({chat:async body=>({text:'Reply',actualModel:null,modelLatencyMs:1,fingerprint:body.fingerprint,sessionId:body.sessionId,requestId:body.requestId}),now:()=>performance.now(),beforeDisplay:()=>frame.promise});
  controller.add(createConversation(configuration(),compilation(0),null));
  const pending=controller.send('Help');await vi.advanceTimersByTimeAsync(10);
  expect(controller.getSnapshot().conversations[0].messages).toHaveLength(1);
  frame.resolve();await pending;
  expect(controller.getSnapshot().conversations[0].messages[1].timing?.actualVisibleLatencyMs).toBe(10);
 });

});
