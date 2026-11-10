import { useState } from 'react';
import { api, errorText } from './api';
import { Notice } from './fields';
/** Researcher sign-in. The password is sent once to the backend, which sets an HttpOnly session cookie; nothing is stored in the browser. */
export function LoginScreen({onSignedIn}:{onSignedIn:()=>void}) {
 const [password,setPassword]=useState('');const [busy,setBusy]=useState(false);const [error,setError]=useState<string|null>(null);
 const submit=async()=>{
  if(busy||!password)return;setBusy(true);setError(null);
  try {const info=await api.login(password);if(info.role==='researcher'){setPassword('');onSignedIn();}else setError('Sign-in did not succeed.');}
  catch(failure){setError(errorText(failure));}
  finally{setBusy(false);}
 };
 return <main className="loading-screen login-screen" id="main">
  <h2>Researcher sign-in</h2>
  <p>This workspace can send paid model requests, so it is protected. Enter the research-team password shared by the project owner.</p>
  <form onSubmit={event=>{event.preventDefault();void submit();}}>
   <label className="field" htmlFor="researcher-password"><span>Research-team password</span><input id="researcher-password" type="password" autoComplete="current-password" value={password} onChange={event=>setPassword(event.target.value)} autoFocus/></label>
   {error&&<Notice kind="error">{error}</Notice>}
   <button className="button primary" type="submit" disabled={busy||!password}>{busy?'Signing in…':'Sign in'}</button>
  </form>
  <p className="help">Participants do not sign in here; they use the link a researcher gives them.</p>
 </main>;
}
