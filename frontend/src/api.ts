import type { ChatRequest, ChatResponse, Compilation, Configuration, Defaults, ExportBundle, Health, ParticipantChatResponse, ParticipantSessionDetail, ParticipantSessionSummary, ParticipantView, SessionInfo } from './types';
export class ApiError extends Error {
 constructor(message:string, public readonly status:number, public readonly backendResponded=false){super(message);this.name='ApiError';}
}
/** Same-origin by default. VITE_CSAT_API_BASE (build time) points a separately hosted frontend at the API origin. */
export const API_BASE=(import.meta.env.VITE_CSAT_API_BASE??'').replace(/\/+$/,'');
type Method='GET'|'POST'|'DELETE';
export async function request<T>(path:string,body?:unknown,signal?:AbortSignal,method?:Method):Promise<T> {
 const verb:Method=method??(body===undefined?'GET':'POST');
 // credentials:'include' keeps the HttpOnly researcher session cookie attached, also for a separately hosted API origin.
 const response=await fetch(API_BASE+'/api/'+path,{method:verb,credentials:'include',headers:body===undefined?undefined:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal});
 if(!response.ok) {
  let detail:unknown;try { detail=(await response.json() as {detail?:unknown}).detail; } catch { /* A non-JSON failure uses the safe fallback below. */ }
  throw new ApiError(typeof detail==='string'&&detail.length<2000?detail:response.status===401?'Researcher sign-in required. Reload the page to sign in again.':response.status===422?'The configuration is invalid. Check required fields, option keys, and delay ranges.':response.status===413?'This request exceeds a limit. Export your work and start a new conversation.':response.status===429?'Too many requests right now. Wait a moment and try again.':'The local API could not complete this request. Check the backend and retry manually.',response.status, response.headers.get('content-type')?.includes('application/json')===true&&typeof detail==='string');
 }
 return await response.json() as T;
}
export const api={
 defaults:(signal?:AbortSignal)=>request<Defaults>('defaults',undefined,signal),
 health:(signal?:AbortSignal)=>request<Health>('health',undefined,signal),
 compile:(configuration:Configuration,signal?:AbortSignal)=>request<Compilation>('compile',configuration,signal),
 chat:(body:ChatRequest,signal:AbortSignal)=>request<ChatResponse>('chat',body,signal),
 validate:(bundle:unknown,signal?:AbortSignal)=>request<ExportBundle>('validate-import',bundle,signal),
 session:(signal?:AbortSignal)=>request<SessionInfo>('auth/session',undefined,signal),
 login:(password:string,signal?:AbortSignal)=>request<SessionInfo>('auth/login',{password},signal),
 logout:(signal?:AbortSignal)=>request<SessionInfo>('auth/logout',{},signal),
 participantSessions:(signal?:AbortSignal)=>request<ParticipantSessionSummary[]>('participant-sessions',undefined,signal),
 createParticipantSession:(body:{configuration:Configuration;label:string;maxMessages?:number},signal?:AbortSignal)=>request<ParticipantSessionSummary>('participant-sessions',body,signal),
 participantSessionDetail:(id:string,signal?:AbortSignal)=>request<ParticipantSessionDetail>('participant-sessions/'+encodeURIComponent(id),undefined,signal),
 revokeParticipantSession:(id:string,signal?:AbortSignal)=>request<ParticipantSessionSummary>('participant-sessions/'+encodeURIComponent(id),undefined,signal,'DELETE'),
 participantView:(token:string,signal?:AbortSignal)=>request<ParticipantView>('participant/'+encodeURIComponent(token),undefined,signal),
 participantChat:(token:string,message:string,signal?:AbortSignal)=>request<ParticipantChatResponse>('participant/'+encodeURIComponent(token)+'/chat',{message},signal),
};
export function errorText(error:unknown):string {
 if(error instanceof TypeError)return 'The local API is unreachable. Start the backend and try again.';
 return error instanceof Error?error.message:'The request failed. Try again manually.';
}
