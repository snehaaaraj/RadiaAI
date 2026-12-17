import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import WindrunnerDashboard, { queryJira, queryViolet } from './WindrunnerDashboard';

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock('@/api/client', () => ({ default: api }));
vi.mock('@/components/layout/TopBar', () => ({ TopBar: () => null }));
vi.mock('@/context/NavigationGuardContext', () => ({ NavigationGuardProvider: ({ children }: { children: React.ReactNode }) => children }));
vi.mock('@/hooks/useCurrentUser', () => ({ useCurrentUser: () => ({ data: { tenant_id: 'tenant', user_id: 'user' } }) }));

describe('WindRunner dashboard', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.post.mockReset();
    window.localStorage.clear();
    api.get.mockImplementation((url: string) => {
      if (url.endsWith('index.html')) return Promise.resolve({ data: "<html><head></head><body><script>\nconst store = {};\nhistory.replaceState(null, '', '#test');\n</script></body></html>" });
      if (url.includes('/img/')) return Promise.resolve({ data: new Blob(['image'], { type: 'image/png' }) });
      if (url.endsWith('jira.json')) return Promise.resolve({ data: '{"threads":[{"key":"ABC-1","states":[{"key":"ABC-2"}]}]}' });
      return Promise.resolve({ data: '{"image":"img/idef311.png","text":"</script>"}' });
    });
  });

  it('loads authenticated assets into a sandbox and escapes snapshot data', async () => {
    render(<WindrunnerDashboard />);
    const frame = await screen.findByTitle('WindRunner Systems Engineering dashboard');
    expect(frame).toHaveAttribute('sandbox', 'allow-scripts allow-popups allow-popups-to-escape-sandbox');
    expect(frame.getAttribute('srcdoc')).toContain('\\u003c/script>');
    expect(frame.getAttribute('srcdoc')).toContain('data:image/png;base64,');
    expect(frame.getAttribute('srcdoc')).toContain("windrunnerReplaceState( '#test')");
    expect(api.get).toHaveBeenCalledTimes(18);
  });

  it('uses the linked Jira account and only the snapshot issue keys for Jira refresh', async () => {
    api.post.mockImplementation((url: string) => Promise.resolve({ data: { data: url.includes('mcp-gateway')
      ? { isError: false, content: [], structuredContent: { entities: [] } }
      : { issues: [{ key: 'ABC-2' }], is_last: true, next_page_token: null } } }));
    render(<WindrunnerDashboard />);
    const frame = await screen.findByTitle<HTMLIFrameElement>('WindRunner Systems Engineering dashboard');
    const target = frame.contentWindow!;
    const nonce = frame.getAttribute('srcdoc')!.match(/nonce: "([^"]+)"/)![1];
    const port = { onmessage: null as ((event: MessageEvent) => void) | null, start: vi.fn(), close: vi.fn(), postMessage: vi.fn() };
    fireEvent(window, new MessageEvent('message', {
      source: target, data: { type: 'windrunner-connect', nonce }, ports: [port as unknown as MessagePort],
    }));
    port.onmessage!(new MessageEvent('message', {
      data: { type: 'windrunner-request', id: 1, server: 'Violetgov MCP', tool: 'exploreEntities',
        input: { keyword: 'FN.3.1.1', filterModel: { application: { values: ['Jama'] } } } },
    }));
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/mcp-gateway/tools/call', expect.objectContaining({
      name: 'violet_explore_entities', arguments: expect.objectContaining({ keyword: 'FN.3.1.1' }),
    })));
    await waitFor(() => expect(port.postMessage).toHaveBeenCalledWith(expect.objectContaining({ id: 1, payload: { entities: [] } })));
    port.onmessage!(new MessageEvent('message', {
      data: { type: 'windrunner-request', id: 2, server: 'Atlassian', tool: 'searchJiraIssuesUsingJql', input: { jql: 'arbitrary query ignored' } },
    }));
    await waitFor(() => expect(port.postMessage).toHaveBeenCalledWith(expect.objectContaining({ id: 2, payload: { issues: [{ key: 'ABC-2' }] } })));
    expect(api.post).toHaveBeenCalledWith('/windrunner/atlassian/issues', { issue_keys: ['ABC-1', 'ABC-2'] });
    port.onmessage!(new MessageEvent('message', { data: { type: 'windrunner-preference', key: 'sys', value: 'EPS' } }));
    expect(JSON.parse(window.localStorage.getItem('windrunner.preferences.tenant.user')!)).toEqual({ sys: 'EPS' });
  });

  it('paginates Violet responses without accepting malformed results', async () => {
    api.post
      .mockResolvedValueOnce({ data: { data: { isError: false, structuredContent: { entities: Array.from({ length: 20 }, (_, id) => ({ id })) } } } })
      .mockResolvedValueOnce({ data: { data: { isError: false, structuredContent: { entities: [{ id: 20 }] } } } });
    const result = await queryViolet({ keyword: 'FN.3.1.1', limit: 200 });
    expect(result.entities).toHaveLength(21);
    expect(api.post).toHaveBeenLastCalledWith('/mcp-gateway/tools/call', expect.objectContaining({
      arguments: expect.objectContaining({ page: 2, limit: 20 }),
    }));
    api.post.mockResolvedValueOnce({ data: { data: { isError: false, structuredContent: {} } } });
    await expect(queryViolet({ limit: 200 })).rejects.toThrow('invalid result');
  });

  it('fetches all Jira pages and rejects repeated pagination tokens', async () => {
    api.post
      .mockResolvedValueOnce({ data: { data: { issues: [{ key: 'ABC-1' }], is_last: false, next_page_token: 'next' } } })
      .mockResolvedValueOnce({ data: { data: { issues: [{ key: 'ABC-2' }], is_last: true, next_page_token: null } } });
    await expect(queryJira(['ABC-1'])).resolves.toEqual({ issues: [{ key: 'ABC-1' }, { key: 'ABC-2' }] });
    expect(api.post).toHaveBeenLastCalledWith('/windrunner/atlassian/issues', { issue_keys: ['ABC-1'], next_page_token: 'next' });
    api.post.mockResolvedValue({ data: { data: { issues: [], is_last: false, next_page_token: 'same' } } });
    await expect(queryJira(['ABC-1'])).rejects.toThrow('invalid pagination');
  });
});
