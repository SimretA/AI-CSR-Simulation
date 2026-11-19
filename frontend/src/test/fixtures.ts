import type { Configuration, Compilation } from '../types';
export function configuration(): Configuration {
 return { schemaVersion: 1, id: 'config', name: 'Test configuration', revision: 1, basePrompt: 'Serve the customer truthfully.', policyText: '## General Rules\n\n- Confirm before changing a reservation.', scenario: { id: 'scenario', name: 'Fictional test', customerBrief: 'Need help', facts: 'Only guidance is available.', policies: 'No transactions.', requiredInformation: 'Order number', permittedAssistance: 'Explain steps', researcherChecklist: 'No false claims' }, modules: [] };
}
export function compilation(delay = 0): Compilation { return { prompt: 'Frozen prompt', sections: [{ id: 'base', label: 'Base prompt', text: 'Frozen prompt' }], runtime: { targetDelayMs: delay }, fingerprint: 'fp-test', warnings: [] }; }
export function deferred<T>() { let resolve!: (value: T) => void; let reject!: (reason: Error) => void; const promise = new Promise<T>((a,b) => { resolve=a; reject=b; }); return {promise,resolve,reject}; }
