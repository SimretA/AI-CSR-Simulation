import '@testing-library/jest-dom/vitest';
import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';
afterEach(cleanup);
// jsdom lacks the browser's native modal implementation.
HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};
HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');};
// jsdom has no PointerEvent; a MouseEvent subclass keeps clientX/button available to pointer handlers.
if(typeof window.PointerEvent==='undefined') {
 class PointerEventPolyfill extends MouseEvent { pointerId:number; constructor(type:string,init:PointerEventInit={}){super(type,init);this.pointerId=init.pointerId??0;} }
 Object.defineProperty(window,'PointerEvent',{value:PointerEventPolyfill,configurable:true,writable:true});
}
