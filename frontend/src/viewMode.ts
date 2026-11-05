export type ViewMode='researcher'|'participant';
export interface Route { mode:ViewMode; token:string|null }
/** /participant/<token> opens the participant chat for a researcher-created session; /participant alone shows link guidance.
 *  Everything else is the researcher workspace. */
export function routeFor(location:{pathname:string;search:string}):Route {
 const path=location.pathname.replace(/\/+$/,'');
 const match=/\/participant(?:\/([A-Za-z0-9_-]+))?$/.exec(path);
 if(match)return {mode:'participant',token:match[1]??null};
 if(new URLSearchParams(location.search).get('view')==='participant')return {mode:'participant',token:null};
 return {mode:'researcher',token:null};
}
export const viewModeFor=(location:{pathname:string;search:string}):ViewMode=>routeFor(location).mode;
