/* The demo's scripts were written for a page, where `window` is the global. A
   Worker has no window, so give it one before those scripts are evaluated. This
   module must be imported first: ES modules evaluate in import order. */
globalThis.window = globalThis;
