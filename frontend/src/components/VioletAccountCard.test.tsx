import { afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

const api = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn(), delete: vi.fn() }));
vi.mock('@/api/client', () => ({ default: api }));
const { VioletAccountCard } = await import('./VioletAccountCard');

const unlinked = { linking_enabled: true, linked: false, relink_required: false, linked_at: null };
const linked = { ...unlinked, linked: true, linked_at: '2026-01-01' };
const envelope = (data: unknown) => ({ data: { data } });

function renderCard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  render(<VioletAccountCard />, { wrapper });
}

describe('VioletAccountCard', () => {
  afterEach(() => vi.clearAllMocks());

  it('tests without saving, then links without displaying the saved key', async () => {
    api.get.mockResolvedValue(envelope(unlinked));
    api.post.mockResolvedValue(envelope(true));
    api.put.mockResolvedValue(envelope(linked));
    renderCard();
    fireEvent.change(await screen.findByLabelText(/Violet API key/), { target: { value: ' my-key ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Test connection' }));
    expect(await screen.findByText(/Connection verified/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith('/violet/account/test', { api_key: 'my-key' });
    expect(api.put).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Link Violet account' }));
    await screen.findByText(/saved key is never displayed/);
    expect(api.put).toHaveBeenCalledWith('/violet/account', { api_key: 'my-key' });
    expect(screen.queryByLabelText(/Violet API key/)).not.toBeInTheDocument();
  });

  it('starts replacement with an empty key and supports unlinking', async () => {
    api.get.mockResolvedValue(envelope(linked));
    api.delete.mockResolvedValue(envelope(unlinked));
    renderCard();
    fireEvent.click(await screen.findByRole('button', { name: 'Replace key' }));
    expect(screen.getByLabelText(/Violet API key/)).toHaveValue('');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    fireEvent.click(screen.getByRole('button', { name: 'Unlink' }));
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith('/violet/account'));
    expect(await screen.findByRole('button', { name: 'Link Violet account' })).toBeInTheDocument();
  });

  it('reports a verification failure without linking', async () => {
    api.get.mockResolvedValue(envelope(unlinked));
    api.post.mockRejectedValue({
      success: false,
      error: { code: 'VALIDATION_ERROR', message: 'Could not verify the Violet key.' },
    });
    renderCard();
    fireEvent.change(await screen.findByLabelText(/Violet API key/), { target: { value: 'invalid' } });
    fireEvent.click(screen.getByRole('button', { name: 'Test connection' }));
    expect(await screen.findByText('Could not verify the Violet key.')).toBeInTheDocument();
    expect(api.put).not.toHaveBeenCalled();
  });
});
