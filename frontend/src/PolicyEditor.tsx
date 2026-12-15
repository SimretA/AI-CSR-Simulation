import { useId, useState, type ReactNode } from 'react';
interface Props {value:string;defaultValue:string|null;onChange:(value:string)=>void;
 /** Position of the policy among the numbered areas of the configuration screen. */
 number?:number}
/** The unified CSR policy: one Markdown document that says what the CSR may or must do. It is not a behavioral module:
 *  there is no on/off switch and no condition, and the same text is compiled into every experimental condition. */
export function PolicyEditor({value,defaultValue,onChange,number=2}:Props) {
 const id=useId();
 const [undo,setUndo]=useState<string|null>(null);
 const sections=value.split('\n').filter(line=>/^#{1,6}\s/.test(line)).length;
 return <section className="stack-layer policy-editor" aria-labelledby={id+'-title'}>
  <div className="layer-heading"><h3 id={id+'-title'}><span className="layer-number" aria-hidden="true">{number}</span>CSR Policy</h3><span>What rules must the agent follow?</span></div>
  <p className="help" id={id+'-help'}>One Markdown document, identical in every condition.</p>
  <label className="sr-only" htmlFor={id}>CSR policy (Markdown)</label>
  <textarea id={id} className="policy-text" aria-describedby={id+'-help'} value={value} rows={10} onChange={event=>{setUndo(null);onChange(event.target.value);}}/>
  <div className="policy-actions">
   <span role="status">{value.trim()?sections+(sections===1?' section':' sections')+' · '+value.length.toLocaleString('en-US')+' characters · auto-saved':'Empty: the prompt will have no policy section'}</span>
   {undo!==null?<button type="button" className="text-button" onClick={()=>{onChange(undo);setUndo(null);}}>Undo reset</button>
    :defaultValue!==null&&<button type="button" className="text-button" disabled={value===defaultValue} onClick={()=>{setUndo(value);onChange(defaultValue);}}>Reset to default policy</button>}
  </div>
  <details className="editor-details policy-preview"><summary>Preview</summary><div className="policy-preview-body"><MarkdownPreview text={value}/><p className="help">Formatting preview only. The model receives the Markdown text exactly as written above.</p></div></details>
 </section>;
}
const inline=(text:string):ReactNode[]=>text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part,index)=>
 part.length>4&&part.startsWith('**')&&part.endsWith('**')?<strong key={index}>{part.slice(2,-2)}</strong>:
 part.length>2&&part.startsWith('`')&&part.endsWith('`')?<code key={index}>{part.slice(1,-1)}</code>:part);
/** Headings, lists and paragraphs only: enough to check a policy's structure without a Markdown dependency. Renders text nodes, never HTML. */
export function MarkdownPreview({text}:{text:string}) {
 const blocks:ReactNode[]=[];let paragraph:string[]=[];let list:{ordered:boolean;items:string[]}|null=null;
 const flush=()=>{
  if(paragraph.length)blocks.push(<p key={blocks.length}>{inline(paragraph.join(' '))}</p>);
  if(list){const items=list.items.map((item,index)=><li key={index}>{inline(item)}</li>);blocks.push(list.ordered?<ol key={blocks.length}>{items}</ol>:<ul key={blocks.length}>{items}</ul>);}
  paragraph=[];list=null;
 };
 for(const raw of text.split('\n')) {
  const line=raw.trim();
  const heading=/^(#{1,6})\s+(.+)$/.exec(line);const item=/^(?:[-*+]|(\d+)[.)])\s+(.+)$/.exec(line);
  if(heading){flush();const Tag=(['h4','h5','h6'] as const)[Math.min(heading[1].length,3)-1];blocks.push(<Tag key={blocks.length}>{inline(heading[2])}</Tag>);}
  else if(item){const ordered=item[1]!==undefined;if(paragraph.length||(list&&list.ordered!==ordered))flush();list??={ordered,items:[]};list.items.push(item[2]);}
  else if(!line)flush();
  else if(list&&/^\s/.test(raw))list.items[list.items.length-1]+=' '+line;
  else{if(list)flush();paragraph.push(line);}
 }
 flush();
 return <div className="markdown-preview">{blocks.length?blocks:<p className="help">Nothing to preview yet.</p>}</div>;
}
