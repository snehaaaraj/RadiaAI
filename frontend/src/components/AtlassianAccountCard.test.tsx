import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { captureAtlassianCallback } from '@/auth/atlassianCallback';

const api = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn(), delete: vi.fn() }));
vi.mock('@/api/client', () => ({ default: api }));
const { AtlassianAccountCard } = await import('./AtlassianAccountCard');

const envelope = (data: unknown) => ({ data: { data } });
const linked = {
  linking_enabled: true,
  linked: true,
  relink_required: false,
  linked_at: '2026-01-01',
  sites: [
    { id: 'site-one', name: 'Engineering', url: 'https://engineering.atlassian.net' },
    { id: 'site-two', name: 'Operations', url: 'https://operations.atlassian.net' },
  ],
  selected_site_id: null,
};
const unlinked = {
  linking_enabled: true,
  linked: false,
  relink_required: false,
  linked_at: null,
  sites: [],
  selected_site_id: null,
};

function renderCard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  render(<AtlassianAccountCard />, { wrapper });
}

describe('AtlassianAccountCard', () => {
  afterEach(() => {
    vi.clearAllMocks();
    window.history.replaceState(null, '', '/');
  });

  it('removes callback secrets from the URL and sends them in an authenticated request once', async () => {
    window.history.replaceState(null, '', '/settings/atlassian-callback?state=state-value&code=secret-code');
    captureAtlassianCallback();
    expect(window.location.href).not.toContain('secret-code');
    expect(window.location.pathname).toBe('/settings');
    api.get.mockResolvedValue(envelope(unlinked));
    api.post.mockResolvedValue(envelope({ connected: true, reason: null }));
    renderCard();
    expect(await screen.findByText('Your Jira account is connected.')).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledTimes(1);
    expect(api.post).toHaveBeenCalledWith(
      '/windrunner/atlassian/oauth/callback',
      { state: 'state-value', code: 'secret-code' },
    );
  });

  it('submits a denial through the same authenticated state validation', async () => {
    window.history.replaceState(null, '', '/settings/atlassian-callback?state=state-value&error=access_denied');
    captureAtlassianCallback();
    api.get.mockResolvedValue(envelope(unlinked));
    api.post.mockResolvedValue(envelope({ connected: false, reason: 'access_denied' }));
    renderCard();
    expect(await screen.findByText(/Atlassian access was not granted/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith(
      '/windrunner/atlassian/oauth/callback',
      { state: 'state-value', error: 'access_denied' },
    );
  });

  it('lets the user select a granted Jira site and disconnect the account', async () => {
    api.get.mockResolvedValue(envelope(linked));
    api.put.mockResolvedValue(envelope({ ...linked, selected_site_id: 'site-one' }));
    api.delete.mockResolvedValue(envelope(unlinked));
    renderCard();

    const sitePicker = await screen.findByRole('combobox', { name: 'Jira site for WindRunner' });
    fireEvent.mouseDown(sitePicker);
    fireEvent.click(await screen.findByRole('option', { name: /Engineering/ }));
    await waitFor(() => expect(api.put).toHaveBeenCalledWith(
      '/windrunner/atlassian/account/site',
      { cloud_id: 'site-one' },
    ));

    fireEvent.click(screen.getByRole('button', { name: 'Disconnect Jira' }));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith('/windrunner/atlassian/account'));
    expect(await screen.findByRole('button', { name: 'Connect Jira account' })).toBeInTheDocument();
  });

  it('shows a configuration message when personal linking is disabled', async () => {
    api.get.mockResolvedValue(envelope({ ...unlinked, linking_enabled: false }));
    renderCard();
    expect(await screen.findByText(/not configured on this server/i)).toBeInTheDocument();
  });
});
