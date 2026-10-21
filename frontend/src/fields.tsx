import { useId } from 'react';
import type { ReactNode } from 'react';
export function Field({label,value,onChange,rows=3,hint,required=false}:{label:string;value:string;onChange:(value:string)=>void;rows?:number;hint?:string;required?:boolean}) {
 const id=useId();return <label className="field" htmlFor={id}><span>{label}</span><textarea id={id} value={value} onChange={e=>onChange(e.target.value)} rows={rows} required={required}/>{hint&&<small>{hint}</small>}</label>;
}
export function TextField({label,value,onChange,hint}:{label:string;value:string;onChange:(value:string)=>void;hint?:string}) {
 const id=useId();return <label className="field" htmlFor={id}><span>{label}</span><input id={id} value={value} onChange={e=>onChange(e.target.value)}/>{hint&&<small>{hint}</small>}</label>;
}
export function Notice({children,kind='info'}:{children:ReactNode;kind?:'info'|'warning'|'error'}) {return <div className={'notice '+kind} role={kind==='error'?'alert':'status'}>{children}</div>;}
