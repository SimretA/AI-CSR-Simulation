import type { ViewMode } from './App';
/** /participant (or ?view=participant) opens the participant-facing chat; everything else is the researcher workspace. */
export function viewModeFor(location:{pathname:string;search:string}):ViewMode {
 const path=location.pathname.replace(/\/+$/,'');
 return path.endsWith('/participant')||new URLSearchParams(location.search).get('view')==='participant'?'participant':'researcher';
}
