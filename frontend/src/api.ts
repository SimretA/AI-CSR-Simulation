import type { ChatRequest, ChatResponse, Compilation, Configuration, Defaults, ExportBundle, Health } from './types';
export class ApiError extends Error {
 constructor(message:string, public readonly status:number, public readonly backendResponded=false){super(message);this.name='ApiError';}
}
/** Same-origin by default. VITE_CSAT_API_BASE (build time) points a separately hosted frontend at the API origin. */
export const API_BASE=(import.meta.env.VITE_CSAT_API_BASE??'').replace(/\/+$/,'');
export async function request<T>(path:string,body?:unknown,signal?:AbortSignal):Promise<T> {
 const response=await fetch(API_BASE+'/api/'+path,{method:body===undefined?'GET':'POST',headers:body===undefined?undefined:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal});
 if(!response.ok) {
  let detail:unknown;try { detail=(await response.json() as {detail?:unknown}).detail; } catch { /* A non-JSON failure uses the safe fallback below. */ }
  throw new ApiError(typeof detail==='string'&&detail.length<2000?detail:response.status===422?'The configuration is invalid. Check required fields, option keys, and delay ranges.':response.status===413?'This request exceeds a limit. Export your work and start a new conversation.':'The local API could not complete this request. Check the backend and retry manually.',response.status, response.headers.get('content-type')?.includes('application/json')===true&&typeof detail==='string');
 }
 return await response.json() as T;
}
export const api={
 defaults:(signal?:AbortSignal)=>request<Defaults>('defaults',undefined,signal),
 health:(signal?:AbortSignal)=>request<Health>('health',undefined,signal),
 compile:(configuration:Configuration,signal?:AbortSignal)=>request<Compilation>('compile',configuration,signal),
 chat:(body:ChatRequest,signal:AbortSignal)=>request<ChatResponse>('chat',body,signal),
 validate:(bundle:unknown,signal?:AbortSignal)=>request<ExportBundle>('validate-import',bundle,signal),
};
export function errorText(error:unknown):string {
 if(error instanceof TypeError)return 'The local API is unreachable. Start the backend and try again.';
 return error instanceof Error?error.message:'The request failed. Try again manually.';
}
