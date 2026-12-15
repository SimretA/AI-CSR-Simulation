import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import Chat from './Chat.component';
import { instructionText } from './MainInterface.component';
import { compilation, configuration } from '../test/fixtures';

type Line = { tag: string; kind?: string; text: string };

// The chat starts a new session whenever one of these props changes identity, so the tests pass the same objects on every render.
const SCENARIO = configuration().scenario;
const NO_MODULES = {};

/** The backend as the chat page uses it. Every chat reply is taken from replies, in order. */
function backend(replies: object[]) {
  const sent: { history: unknown[]; message: string }[] = [];
  const answer = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }));
  vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/api/defaults')) return answer({ configuration: configuration(), scenarios: [] });
    if (url.endsWith('/api/health')) return answer({ status: 'ok', configured: true, apiKeyPresent: true, requestedModel: 'test-model', providerVerified: false });
    if (url.endsWith('/api/compile')) return answer(compilation());
    if (url.endsWith('/api/chat')) {
      sent.push(JSON.parse(String(init?.body)));
      return answer({ text: 'CSR reply', actualModel: 'test-model', fingerprint: 'fp-test', modelLatencyMs: 12, sessionId: 's', requestId: 'r', failureReasoning: null, ...replies[sent.length - 1] });
    }
    throw new Error(`unexpected request: ${url}`);
  }));
  return sent;
}

describe('lookups in the chat page', () => {
  it('reports per reply which records the request held and which accepted action was recorded', async () => {
    Element.prototype.scrollIntoView = vi.fn();
    const sent = backend([
      { lookups: [], actions: [] },
      { lookups: ['Reservation', 'Replacement flight availability'], actions: [] },
      { lookups: ['Reservation', 'Replacement flight availability', 'Rebooking confirmation'], actions: ['Rebooking confirmation'] },
    ]);
    const lines: Line[] = [];
    render(<Chat scenario={SCENARIO} moduleSelections={NO_MODULES} onReasoning={(line: Line) => lines.push(line)} />);
    const box = await screen.findByPlaceholderText('Type your message…');
    const lookupLines = () => lines.filter((line) => line.tag === 'lookup').map((line) => line.text);
    for (const [index, message] of ['My flight was canceled.', 'UA-8821, Jordan Blake.', 'Yes, rebook me on UA 4510.'].entries()) {
      await userEvent.type(box, `${message}{Enter}`);
      await waitFor(() => expect(sent).toHaveLength(index + 1));
      await waitFor(() => expect(screen.getAllByText('CSR reply')).toHaveLength(index + 1));
    }
    expect(lookupLines()).toEqual([
      'no record returned yet · the customer has not written what the lookup needs',
      'records returned: Reservation, Replacement flight availability',
      'records returned: Reservation, Replacement flight availability, Rebooking confirmation',
      'accepted by the customer and recorded: Rebooking confirmation',
    ]);
    // The page sends the customer's messages only: what the CSR may see is decided by the backend.
    expect(sent.map((request) => request.message)).toEqual(['My flight was canceled.', 'UA-8821, Jordan Blake.', 'Yes, rebook me on UA 4510.']);
  });

  it('shows a refusal of the backend, such as a scenario without lookup rules, in place of a reply', async () => {
    Element.prototype.scrollIntoView = vi.fn();
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      const answer = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }));
      if (url.endsWith('/api/defaults')) return answer({ configuration: configuration(), scenarios: [] });
      if (url.endsWith('/api/health')) return answer({ status: 'ok', configured: true, apiKeyPresent: true, requestedModel: 'test-model', providerVerified: false });
      if (url.endsWith('/api/compile')) return answer(compilation());
      return answer({ detail: 'This scenario cannot be used for chat: it has no lookup rules. Nothing was sent to the model.' }, 409);
    }));
    render(<Chat scenario={SCENARIO} moduleSelections={NO_MODULES} />);
    const box = await screen.findByPlaceholderText('Type your message…');
    await userEvent.type(box, 'Hello{Enter}');
    expect(await screen.findByRole('alert')).toHaveTextContent('it has no lookup rules. Nothing was sent to the model.');
    expect(box).toHaveValue('Hello');  // the unanswered message is put back
  });
});

describe('failure text on the chat page', () => {
  it('leaves out the line that says when the instruction is sent', () => {
    expect(instructionText('Send: always\nRepeated or looped. Ask again.')).toBe('Repeated or looped. Ask again.');
    expect(instructionText('Send: after Reservation\r\nWrong information.')).toBe('Wrong information.');
    expect(instructionText('Wrong information. Send: always is not a first line here.')).toBe('Wrong information. Send: always is not a first line here.');
    expect(instructionText(null)).toBe('');
  });
});
