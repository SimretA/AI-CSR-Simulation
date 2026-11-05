import { useCallback, useEffect, useRef, useState, type RefObject } from 'react';
/** Draggable divider between the prompt editor and the conversation area. Width is browser-local. */
export const SPLIT_KEY='csat-prompt-stack:stack-width';
export const MIN_STACK_WIDTH=260;
export const MIN_CHAT_WIDTH=440;
export const DEFAULT_STACK_WIDTH=360;
export const KEYBOARD_STEP=24;
export function clampStackWidth(width:number,containerWidth:number):number {
 const max=containerWidth>0?Math.max(MIN_STACK_WIDTH,containerWidth-MIN_CHAT_WIDTH):Number.POSITIVE_INFINITY;
 return Math.min(Math.max(Math.round(width),MIN_STACK_WIDTH),max);
}
export function readStackWidth(storage:Pick<Storage,'getItem'>|undefined=undefined):number {
 try {const value=Number((storage??window.localStorage).getItem(SPLIT_KEY));return Number.isFinite(value)&&value>=MIN_STACK_WIDTH?Math.round(value):DEFAULT_STACK_WIDTH;}
 catch {return DEFAULT_STACK_WIDTH;}
}
export function useStackWidth():[number,(width:number)=>void] {
 const [width,setWidth]=useState(readStackWidth);
 const update=useCallback((next:number)=>{setWidth(next);try{window.localStorage.setItem(SPLIT_KEY,String(next));}catch{/* Resizing still works for this page when storage is unavailable. */}},[]);
 return [width,update];
}
interface Props {width:number;onChange:(width:number)=>void;container:RefObject<HTMLElement|null>}
export function SplitDivider({width,onChange,container}:Props) {
 const drag=useRef<{pointerId:number;startX:number;startWidth:number}|null>(null);
 const [dragging,setDragging]=useState(false);
 const containerWidth=()=>container.current?.clientWidth??0;
 const apply=(next:number)=>onChange(clampStackWidth(next,containerWidth()));
 useEffect(()=>{
  if(!dragging)return;
  document.body.classList.add('resizing-panels');
  return()=>document.body.classList.remove('resizing-panels');
 },[dragging]);
 const max=containerWidth()>0?Math.max(MIN_STACK_WIDTH,containerWidth()-MIN_CHAT_WIDTH):undefined;
 return <div className={'split-divider '+(dragging?'dragging':'')} role="separator" aria-orientation="vertical" aria-label="Resize prompt editor" aria-valuenow={width} aria-valuemin={MIN_STACK_WIDTH} aria-valuemax={max} tabIndex={0} title="Drag to resize. Arrow keys adjust; double-click resets."
  onPointerDown={event=>{
   if(event.button>0)return; // Primary button only; environments without PointerEvent report undefined.
   event.preventDefault();
   drag.current={pointerId:event.pointerId,startX:event.clientX,startWidth:width};
   if(typeof event.currentTarget.setPointerCapture==='function')event.currentTarget.setPointerCapture(event.pointerId);
   setDragging(true);
  }}
  onPointerMove={event=>{const current=drag.current;if(!current||current.pointerId!==event.pointerId||!Number.isFinite(event.clientX))return;apply(current.startWidth+(event.clientX-current.startX));}}
  onPointerUp={event=>{if(drag.current?.pointerId!==event.pointerId)return;drag.current=null;setDragging(false);if(typeof event.currentTarget.releasePointerCapture==='function')event.currentTarget.releasePointerCapture(event.pointerId);}}
  onPointerCancel={()=>{drag.current=null;setDragging(false);}}
  onDoubleClick={()=>apply(DEFAULT_STACK_WIDTH)}
  onKeyDown={event=>{
   const handlers:Record<string,()=>void>={ArrowLeft:()=>apply(width-KEYBOARD_STEP),ArrowRight:()=>apply(width+KEYBOARD_STEP),Home:()=>apply(MIN_STACK_WIDTH),End:()=>apply(Number.MAX_SAFE_INTEGER)};
   const handler=handlers[event.key];if(!handler)return;event.preventDefault();handler();
  }}><span className="split-grip" aria-hidden="true"/></div>;
}
