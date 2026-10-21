import { useEffect, useId, useRef, type ReactNode } from 'react';

export function Dialog({ title, onClose, children, compact=false }: { title: string; onClose: () => void; children: ReactNode; compact?: boolean }) {
 const ref = useRef<HTMLDialogElement>(null);
 const titleId = useId();
 useEffect(() => {
  const dialog = ref.current!;
  const trigger = document.activeElement as HTMLElement | null;
  dialog.showModal();
  return () => { dialog.close(); trigger?.focus(); };
 }, []);
 return <dialog ref={ref} className={'inspector-dialog'+(compact?' compact-dialog':'')} aria-labelledby={titleId}
  onKeyDown={event => {
   if(event.key!=='Tab')return;
   const controls=[...event.currentTarget.querySelectorAll<HTMLElement>('button, a[href], input, select, textarea, summary, [tabindex]')]
    .filter(element=>element.tabIndex>=0&&!element.matches(':disabled')&&element.getClientRects().length>0);
   const first=controls[0],last=controls.at(-1);
   if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
   else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}
  }}
  onCancel={event => { event.preventDefault(); onClose(); }}
  onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
  <div className="dialog-content">
   <header className="dialog-header"><h2 id={titleId}>{title}</h2><button className="button secondary small" autoFocus onClick={onClose} aria-label={'Close '+title}>Close</button></header>
   {children}
  </div>
 </dialog>;
}
