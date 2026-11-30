import { useCallback, useEffect, useRef, useSyncExternalStore, type SetStateAction } from 'react';
import {
  appendChatHistory, clearChatHistory, fetchChatHistory,
  type ChatHistoryData, type ChatIdentity,
} from '@/api/chatHistory';
import { useCurrentUser } from '@/hooks/useCurrentUser';
import type { ChatMessage } from '@/types/api';

type Operation =
  | { kind: 'append'; id: string; messages: ChatMessage[] }
  | { kind: 'clear'; id: string; revision: string | null };

interface Snapshot {
  history: ChatMessage[];
  isLoading: boolean;
  isSaving: boolean;
  error: string | null;
}

interface Store {
  identity: ChatIdentity;
  server: ChatHistoryData;
  pending: Operation[];
  snapshot: Snapshot;
  listeners: Set<() => void>;
  busy: boolean;
  refreshing: boolean;
  generation: number;
}

const EMPTY: Snapshot = { history: [], isLoading: true, isSaving: false, error: null };
const stores = new Map<string, Store>();

function publish(store: Store, changes: Partial<Snapshot> = {}) {
  const history = store.pending.reduce(
    (messages, operation) => operation.kind === 'clear' ? [] : [...messages, ...operation.messages],
    store.server.messages,
  );
  store.snapshot = { ...store.snapshot, history, isSaving: store.pending.length > 0, ...changes };
  store.listeners.forEach((listener) => listener());
}

function errorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'error' in error) {
    const detail = error.error;
    if (typeof detail === 'object' && detail !== null && 'message' in detail &&
        typeof detail.message === 'string') return detail.message;
  }
  return error instanceof Error ? error.message : 'Unable to synchronize chat history.';
}

function isConflict(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'error' in error &&
    typeof error.error === 'object' && error.error !== null && 'code' in error.error &&
    error.error.code === 'CHAT_HISTORY_CONFLICT';
}

async function refresh(store: Store, preserveError = false) {
  if (store.refreshing || store.busy || store.pending.length) return;
  store.refreshing = true;
  const generation = store.generation;
  try {
    const data = await fetchChatHistory(store.identity);
    if (generation === store.generation && !store.pending.length) {
      store.server = data;
      publish(store, { isLoading: false, ...(preserveError ? {} : { error: null }) });
    }
  } catch (error) {
    if (generation === store.generation) publish(store, { isLoading: false, error: errorMessage(error) });
  } finally {
    store.refreshing = false;
  }
}

async function flush(store: Store) {
  if (store.busy || store.snapshot.error) return;
  store.busy = true;
  try {
    while (store.pending.length) {
      const operation = store.pending[0];
      try {
        const data = operation.kind === 'append'
          ? await appendChatHistory(store.identity, operation.id, operation.messages)
          : await clearChatHistory(store.identity, operation.id, operation.revision);
        store.server = data;
        store.pending.shift();
        publish(store);
      } catch (error) {
        if (operation.kind === 'clear' && isConflict(error)) {
          store.pending.shift();
          publish(store, { error: 'The conversation changed elsewhere. Refresh it before clearing again.' });
        } else {
          publish(store, {
            error: `Chat changes are not synchronized and may be lost on reload: ${errorMessage(error)}`,
          });
        }
        break;
      }
    }
  } finally {
    store.busy = false;
  }
}

function getStore(identity: ChatIdentity): Store {
  const key = JSON.stringify([identity.tenant_id, identity.user_id]);
  let store = stores.get(key);
  if (!store) {
    store = {
      identity, server: { messages: [], revision: null }, pending: [],
      snapshot: EMPTY, listeners: new Set(), busy: false, refreshing: false, generation: 0,
    };
    stores.set(key, store);
  }
  return store;
}

/** Clears the in-memory store; intended for tests. */
export function resetChatHistoryCache() {
  stores.clear();
}

export function useChatHistory() {
  const { data: user } = useCurrentUser();
  const store = user ? getStore({ tenant_id: user.tenant_id, user_id: user.user_id }) : null;
  const activeStore = useRef(store);
  useEffect(() => { activeStore.current = store; }, [store]);

  const subscribe = useCallback((listener: () => void) => {
    if (!store) return () => {};
    store.listeners.add(listener);
    void refresh(store);
    const timer = window.setInterval(() => {
      if (!store.snapshot.error) void refresh(store);
    }, 10_000);
    const onFocus = () => { if (!store.snapshot.error) void refresh(store); };
    window.addEventListener('focus', onFocus);
    return () => {
      store.listeners.delete(listener);
      window.clearInterval(timer);
      window.removeEventListener('focus', onFocus);
    };
  }, [store]);
  const snapshot = useSyncExternalStore(
    subscribe, () => store?.snapshot ?? EMPTY, () => EMPTY,
  );

  const setHistory = useCallback((update: SetStateAction<ChatMessage[]>) => {
    if (!store || activeStore.current !== store || store.snapshot.isLoading) return;
    const previous = store.snapshot.history;
    const next = typeof update === 'function' ? update(previous) : update;
    if (next === previous) return;
    let operation: Operation;
    if (next.length === 0) {
      if (!previous.length || store.pending.length) return;
      operation = { kind: 'clear', id: crypto.randomUUID(), revision: store.server.revision };
    } else {
      const isAppend = next.length >= previous.length && previous.every(
        (message, index) => message.role === next[index].role && message.content === next[index].content,
      );
      if (!isAppend) throw new Error('Chat history updates must append messages or clear the conversation.');
      const messages = next.slice(previous.length);
      if (!messages.length) return;
      operation = { kind: 'append', id: crypto.randomUUID(), messages };
    }
    store.generation++;
    store.pending.push(operation);
    publish(store);
    void flush(store);
  }, [store]);

  const clearHistory = useCallback(() => setHistory([]), [setHistory]);
  const retryHistory = useCallback(() => {
    if (!store) return;
    publish(store, { error: null });
    if (store.pending.length) void flush(store);
    else void refresh(store);
  }, [store]);

  return { ...snapshot, setHistory, clearHistory, retryHistory };
}
