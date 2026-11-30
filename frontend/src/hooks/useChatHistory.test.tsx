import { act, renderHook, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { ChatMessage, CurrentUser } from '@/types/api';
import { resetChatHistoryCache, useChatHistory } from './useChatHistory';

const mocks = vi.hoisted(() => ({
  user: undefined as CurrentUser | undefined,
  fetch: vi.fn(),
  append: vi.fn(),
  clear: vi.fn(),
}));
vi.mock('@/hooks/useCurrentUser', () => ({ useCurrentUser: () => ({ data: mocks.user }) }));
vi.mock('@/api/chatHistory', () => ({
  fetchChatHistory: mocks.fetch,
  appendChatHistory: mocks.append,
  clearChatHistory: mocks.clear,
}));

const alice: CurrentUser = {
  tenant_id: 'tenant-1', user_id: 'alice', display_name: 'Alice', email: 'alice@example.test',
  roles: ['Radia.User'], auth_method: 'entra', can_manage_documents: false, is_admin: false,
};
const question: ChatMessage = { role: 'user', content: 'Private question' };
const answer: ChatMessage = { role: 'assistant', content: 'Private answer' };
let remote: Record<string, { messages: ChatMessage[]; revision: string | null }>;
let operations: Set<string>;

beforeEach(() => {
  localStorage.clear();
  resetChatHistoryCache();
  mocks.user = alice;
  remote = {};
  operations = new Set();
  const key = (identity: { tenant_id: string; user_id: string }) =>
    JSON.stringify([identity.tenant_id, identity.user_id]);
  mocks.fetch.mockReset().mockImplementation(async (identity) =>
    remote[key(identity)] ?? { messages: [], revision: null });
  mocks.append.mockReset().mockImplementation(async (identity, id, messages: ChatMessage[]) => {
    const name = key(identity);
    const previous = remote[name] ?? { messages: [], revision: null };
    if (!operations.has(id)) {
      operations.add(id);
      remote[name] = { messages: [...previous.messages, ...messages], revision: id };
    }
    return remote[name];
  });
  mocks.clear.mockReset().mockImplementation(async (identity, id, revision) => {
    const name = key(identity);
    const previous = remote[name] ?? { messages: [], revision: null };
    if (revision !== previous.revision) {
      throw { error: { code: 'CHAT_HISTORY_CONFLICT', message: 'Conflict' } };
    }
    operations.add(id);
    remote[name] = { messages: [], revision: id };
    return remote[name];
  });
});

describe('shared chat history', () => {
  it('loads remote history, preserves old local history, and shares page and widget state', async () => {
    localStorage.setItem('radia-chat-history:tenant-1:alice', JSON.stringify([answer]));
    remote[JSON.stringify(['tenant-1', 'alice'])] = { messages: [question], revision: 'r1' };
    const page = renderHook(() => useChatHistory());
    const widget = renderHook(() => useChatHistory());
    await waitFor(() => expect(page.result.current.history).toEqual([question]));
    act(() => widget.result.current.setHistory((prev) => [...prev, answer]));
    await waitFor(() => expect(page.result.current.history).toEqual([question, answer]));
    await waitFor(() => expect(page.result.current.isSaving).toBe(false));
    expect(localStorage.getItem('radia-chat-history:tenant-1:alice')).toBe(JSON.stringify([answer]));
    page.unmount();
    widget.unmount();
    resetChatHistoryCache();
    const newSession = renderHook(() => useChatHistory());
    await waitFor(() => expect(newSession.result.current.history).toEqual([question, answer]));
  });

  it('isolates users and tenants and ignores a late setter after an account switch', async () => {
    const hook = renderHook(() => useChatHistory());
    await waitFor(() => expect(hook.result.current.isLoading).toBe(false));
    act(() => hook.result.current.setHistory([question]));
    await waitFor(() => expect(hook.result.current.isSaving).toBe(false));
    const aliceSetter = hook.result.current.setHistory;
    mocks.user = { ...alice, tenant_id: 'tenant-2' };
    hook.rerender();
    await waitFor(() => expect(hook.result.current.isLoading).toBe(false));
    expect(hook.result.current.history).toEqual([]);
    act(() => aliceSetter((prev) => [...prev, answer]));
    expect(hook.result.current.history).toEqual([]);
    mocks.user = { ...alice, user_id: 'bob', is_admin: true };
    hook.rerender();
    await waitFor(() => expect(hook.result.current.isLoading).toBe(false));
    expect(hook.result.current.history).toEqual([]);
  });

  it('retains failed changes and retries the same operation without duplicating a lost response', async () => {
    const append = mocks.append.getMockImplementation();
    mocks.append.mockImplementationOnce(async (...args) => {
      await append?.(...args);
      throw new Error('Connection lost');
    });
    const hook = renderHook(() => useChatHistory());
    await waitFor(() => expect(hook.result.current.isLoading).toBe(false));
    act(() => hook.result.current.setHistory([question]));
    await waitFor(() => expect(hook.result.current.error).toContain('Connection lost'));
    expect(hook.result.current.history).toEqual([question]);
    act(() => hook.result.current.retryHistory());
    await waitFor(() => expect(hook.result.current.isSaving).toBe(false));
    expect(mocks.append.mock.calls[0][1]).toBe(mocks.append.mock.calls[1][1]);
    expect(hook.result.current.history).toEqual([question]);
  });

  it('does not clear messages added elsewhere after the last read', async () => {
    remote[JSON.stringify(['tenant-1', 'alice'])] = { messages: [question], revision: 'r1' };
    const hook = renderHook(() => useChatHistory());
    await waitFor(() => expect(hook.result.current.history).toEqual([question]));
    remote[JSON.stringify(['tenant-1', 'alice'])] = { messages: [question, answer], revision: 'r2' };
    act(() => hook.result.current.clearHistory());
    await waitFor(() => expect(hook.result.current.error).toContain('changed elsewhere'));
    act(() => hook.result.current.retryHistory());
    await waitFor(() => expect(hook.result.current.history).toEqual([question, answer]));
  });

  it('does not replace a newer local update with an older in-flight refresh', async () => {
    remote[JSON.stringify(['tenant-1', 'alice'])] = { messages: [question], revision: 'r1' };
    const hook = renderHook(() => useChatHistory());
    await waitFor(() => expect(hook.result.current.history).toEqual([question]));
    let resolveRefresh: (value: { messages: ChatMessage[]; revision: string | null }) => void = () => {};
    mocks.fetch.mockImplementationOnce(() => new Promise((resolve) => { resolveRefresh = resolve; }));
    act(() => window.dispatchEvent(new Event('focus')));
    act(() => hook.result.current.setHistory((prev) => [...prev, answer]));
    await waitFor(() => expect(hook.result.current.isSaving).toBe(false));
    await act(async () => { resolveRefresh({ messages: [question], revision: 'r1' }); });
    expect(hook.result.current.history).toEqual([question, answer]);
  });

  it('reports load failures instead of showing an empty successful conversation', async () => {
    mocks.fetch.mockRejectedValueOnce(new Error('Storage unavailable'));
    const hook = renderHook(() => useChatHistory());
    await waitFor(() => expect(hook.result.current.error).toContain('Storage unavailable'));
    act(() => hook.result.current.retryHistory());
    await waitFor(() => expect(hook.result.current.error).toBeNull());
  });
});
