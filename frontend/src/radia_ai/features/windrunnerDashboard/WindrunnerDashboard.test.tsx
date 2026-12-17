import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import WindrunnerDashboard from './WindrunnerDashboard';

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock('@/api/client', () => ({ default: api }));
vi.mock('@/components/layout/TopBar', () => ({ TopBar: () => null }));
vi.mock('@/context/NavigationGuardContext', () => ({ NavigationGuardProvider: ({ children }: { children: React.ReactNode }) => children }));

describe('WindRunner dashboard', () => {
  beforeEach(() => {
    api.get.mockReset();
    api.post.mockReset();
    api.get.mockImplementation((url: string) => {
      if (url.endsWith('index.html')) return Promise.resolve({ data: '<html><head></head><body></body></html>' });
      if (url.includes('/img/')) return Promise.resolve({ data: new Blob(['image'], { type: 'image/png' }) });
      return Promise.resolve({ data: '{"image":"img/idef311.png","text":"</script>"}' });
    });
  });

  it('loads authenticated assets into a sandbox and escapes snapshot data', async () => {
    render(<WindrunnerDashboard />);
    const frame = await screen.findByTitle('WindRunner Systems Engineering dashboard');
    expect(frame).toHaveAttribute('sandbox', 'allow-scripts allow-popups allow-popups-to-escape-sandbox');
    expect(frame.getAttribute('srcdoc')).toContain('\\u003c/script>');
    expect(frame.getAttribute('srcdoc')).toContain('data:image/png;base64,');
    expect(api.get).toHaveBeenCalledTimes(18);
  });

  it('limits live requests to Violet and does not use a shared Jira account', async () => {
    api.post.mockResolvedValue({ data: { data: { isError: false, content: [], structuredContent: { entities: [] } } } });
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
      data: { type: 'windrunner-request', id: 2, server: 'Atlassian', tool: 'searchJiraIssuesUsingJql', input: {} },
    }));
    await waitFor(() => expect(port.postMessage).toHaveBeenCalledWith(expect.objectContaining({ id: 2, error: expect.stringContaining('OAuth') })));
    expect(api.post).toHaveBeenCalledTimes(1);
  });
});
