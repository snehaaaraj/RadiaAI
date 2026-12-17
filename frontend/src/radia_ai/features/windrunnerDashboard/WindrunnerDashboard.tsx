import { useEffect, useRef, useState } from 'react';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import LinearProgress from '@mui/material/LinearProgress';
import { TopBar } from '@/components/layout/TopBar';
import { NavigationGuardProvider } from '@/context/NavigationGuardContext';
import apiClient from '@/api/client';
import type { APIResponse } from '@/types/api';
import { HEADER_HEIGHT } from '@/utils/constants';
import { getApiErrorMessage } from '@/utils/apiErrorMessage';
import { useCurrentUser } from '@/hooks/useCurrentUser';

const JSON_FILES = ['data.json', 'catalog.json', 'se.json', 'ops.json', 'wtb.json', 'jira.json', 'jkeys.json', 'sysmat.json'];
const IMAGES = ['bad311.png', 'bad312.png', 'bad791.png', 'dec31.png', 'dec79.png', 'idef311.png', 'idef312.png', 'idef791.png', 'radia-logo-white.png'];
const PREFIX = '/windrunner/snapshot/';
const PREFERENCE_KEYS = new Set(['open', 'sys', 'asys', 'fnf', 'fgap', 'n2', 'n2sel', 'critv', 'alv', 'smMode']);

type ToolResult = {
  content: { type: string; text?: string }[];
  isError: boolean;
  structuredContent?: Record<string, unknown>;
};

type JiraPage = {
  issues: unknown[];
  next_page_token: string | null;
  is_last: boolean;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function snapshotJiraKeys(text: string): string[] {
  const data: unknown = JSON.parse(text);
  if (!isRecord(data) || !Array.isArray(data.threads)) throw new Error('Invalid Jira snapshot.');
  const keys: string[] = [];
  for (const thread of data.threads) {
    if (!isRecord(thread) || typeof thread.key !== 'string' || !Array.isArray(thread.states)) {
      throw new Error('Invalid Jira snapshot.');
    }
    keys.push(thread.key);
    for (const state of thread.states) {
      if (!isRecord(state) || typeof state.key !== 'string') throw new Error('Invalid Jira snapshot.');
      keys.push(state.key);
    }
  }
  const unique = [...new Set(keys)];
  if (unique.length === 0 || unique.length > 100 || unique.some((key) => !/^[A-Z][A-Z0-9_]{0,49}-[1-9][0-9]{0,9}$/.test(key))) {
    throw new Error('Invalid Jira snapshot issue keys.');
  }
  return unique;
}

function blobAsDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => typeof reader.result === 'string' ? resolve(reader.result) : reject(new Error('Invalid image.'));
    reader.onerror = () => reject(new Error('Could not read dashboard image.'));
    reader.readAsDataURL(blob);
  });
}

async function loadDashboard(nonce: string, preferences: Record<string, unknown>): Promise<{ html: string; jiraKeys: string[] }> {
  const [htmlResponse, ...responses] = await Promise.all([
    apiClient.get<string>(`${PREFIX}index.html`, { responseType: 'text' }),
    ...JSON_FILES.map((name) => apiClient.get<string>(`${PREFIX}${name}`, {
      responseType: 'text',
      transformResponse: [(data: string) => data],
    })),
    ...IMAGES.map((name) => apiClient.get<Blob>(`${PREFIX}img/${name}`, { responseType: 'blob' })),
  ]);
  const files: Record<string, string> = {};
  JSON_FILES.forEach((name, index) => { files[name] = responses[index].data as string; });
  let html = htmlResponse.data;
  for (let i = 0; i < IMAGES.length; i++) {
    const url = await blobAsDataUrl(responses[JSON_FILES.length + i].data as Blob);
    html = html.replaceAll(`img/${IMAGES[i]}`, url);
    for (const name of JSON_FILES) files[name] = files[name].replaceAll(`img/${IMAGES[i]}`, url);
  }
  return { html: buildDashboardDocument(html, files, nonce, preferences), jiraKeys: snapshotJiraKeys(files['jira.json']) };
}

export function buildDashboardDocument(html: string, files: Record<string, string>, nonce: string, preferences: Record<string, unknown>): string {
  if (!/^const store = .+;$/m.test(html) || !html.includes("history.replaceState(null, '',")) {
    throw new Error('The dashboard snapshot is incompatible with this integration.');
  }
  html = html.replace(/^const store = .+;$/m, 'const store = windrunnerStore;')
    .replaceAll("history.replaceState(null, '',", 'windrunnerReplaceState(');
  // The snapshot is data, not script: escape it before embedding it into srcdoc.
  const encoded = JSON.stringify(files).replaceAll('<', '\\u003c');
  const encodedPreferences = JSON.stringify(preferences).replaceAll('<', '\\u003c');
  const bridge = `<script>
    const snapshotFiles = ${encoded};
    const savedPreferences = ${encodedPreferences};
    window.fetch = async (name) => Object.hasOwn(snapshotFiles, name)
      ? new Response(snapshotFiles[name], {status: 200, headers: {'Content-Type': 'application/json'}})
      : new Response('Not found', {status: 404});
    let requestId = 0;
    const pending = new Map();
    const channel = new MessageChannel();
    const windrunnerStore = {
      get: (key, fallback) => Object.hasOwn(savedPreferences, key) ? savedPreferences[key] : fallback,
      set: (key, value) => {
        savedPreferences[key] = value;
        channel.port1.postMessage({type: 'windrunner-preference', key, value});
      }
    };
    const windrunnerReplaceState = (hash) => history.replaceState(null, '', 'about:srcdoc' + hash);
    addEventListener('click', (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const link = event.target.closest('a[href^="#"]');
      if (!link || link.getAttribute('target')) return;
      event.preventDefault();
      location.hash = link.getAttribute('href');
    });
    channel.port1.onmessage = (event) => {
      if (!event.data || event.data.type !== 'windrunner-response') return;
      const request = pending.get(event.data.id);
      if (!request) return;
      pending.delete(event.data.id);
      if (event.data.error) request.reject(new Error(event.data.error));
      else request.resolve({payload: event.data.payload});
    };
    parent.postMessage({type: 'windrunner-connect', nonce: ${JSON.stringify(nonce)}}, '*', [channel.port2]);
    const claude = {use: async () => ({callTool: (server, tool, input) => new Promise((resolve, reject) => {
      const id = ++requestId;
      pending.set(id, {resolve, reject});
      channel.port1.postMessage({type: 'windrunner-request', id, server, tool, input});
    })})};
  </script>`;
  return html.replace('<head>', `<head>${bridge}`)
    .replace(/<link[^>]+fonts\.googleapis\.com[^>]*>/g, '')
    .replace(/<link[^>]+fonts\.gstatic\.com[^>]*>/g, '')
    .replace('Refresh the AMMP thread statuses from Jira and the ACF statuses from Violet through your claude.ai connectors',
      'Refresh Jira and Violet statuses using your connected accounts.')
    .replace('Relationships, folder contents and requirement text need Jama REST, which a page cannot reach; those refresh when the snapshot is rebuilt in a Claude session.',
      'Relationships, folder contents and requirement text remain from the dated snapshot.')
    .replace("'Live check failed' + (code ? ' (' + code + ')' : '') + '. The snapshot is still shown.'",
      "'Live check failed: ' + (e && e.message ? e.message : 'unknown error') + '. The snapshot is still shown.'");
}

type BridgeRequest = {
  type: 'windrunner-request';
  id: number;
  server: string;
  tool: string;
  input: { keyword?: string; filterModel?: Record<string, unknown>; limit?: number };
};

function violetArguments(request: BridgeRequest): Record<string, unknown> {
  const model = request.input?.filterModel;
  const application = model?.application as { values?: unknown } | undefined;
  const values = application?.values;
  const functionField = model?.['Genesys-Function-number-8a676ae6-2e9c-4f15-a037-b38d623adc1c'] as { filter?: unknown } | undefined;
  const itemType = model?.['Jama-Item-itemType'] as { filter?: unknown } | undefined;
  const keyword = request.input?.keyword;
  const isFunction = (value: unknown): value is string => typeof value === 'string' && /^FN\.\d+(?:\.\d+)+$/.test(value);
  if (Array.isArray(values) && values.length === 1 && values[0] === 'Jama' && isFunction(keyword)) {
    return { keyword, filter_model: { application: { filterType: 'set', values: ['Jama'] } }, limit: 200 };
  }
  if (Array.isArray(values) && values.length === 1 && values[0] === 'Genesys' && isFunction(functionField?.filter)) {
    return { filter_model: { application: { filterType: 'set', values: ['Genesys'] }, 'Genesys-Function-number-8a676ae6-2e9c-4f15-a037-b38d623adc1c': { filterType: 'text', type: 'equals', filter: functionField.filter } }, limit: 2 };
  }
  if (Array.isArray(values) && values.length === 1 && values[0] === 'Jama' && itemType?.filter === 'Aircraft Function Definition (ACF)') {
    return { filter_model: { application: { filterType: 'set', values: ['Jama'] }, 'Jama-Item-itemType': { filterType: 'text', type: 'equals', filter: itemType.filter } }, limit: 300 };
  }
  throw new Error('Unsupported dashboard refresh request.');
}

export async function queryViolet(arguments_: Record<string, unknown>): Promise<{ entities: unknown[] }> {
  const maximum = arguments_.limit;
  if (typeof maximum !== 'number') throw new Error('Invalid Violet result limit.');
  const pageSize = Math.min(maximum, 20);
  const entities: unknown[] = [];
  for (let page = 1; ; page++) {
    const response = await apiClient.post<APIResponse<ToolResult>>('/mcp-gateway/tools/call', {
      name: 'violet_explore_entities', arguments: { ...arguments_, limit: pageSize, page },
    });
    const result = response.data.data;
    if (result.isError) throw new Error(result.content.find((part) => part.text)?.text || 'Violet refresh failed.');
    const payload: unknown = result.structuredContent ?? JSON.parse(result.content.find((part) => part.text)?.text || 'null');
    if (!payload || typeof payload !== 'object' || !('entities' in payload) || !Array.isArray(payload.entities)) {
      throw new Error('Violet returned an invalid result.');
    }
    if (entities.length + payload.entities.length > maximum) {
      throw new Error(`Violet returned more than ${maximum} items. Refine the query before refreshing.`);
    }
    entities.push(...payload.entities);
    if (payload.entities.length < pageSize || maximum === 2) return { entities };
  }
}

export async function queryJira(issueKeys: string[]): Promise<{ issues: unknown[] }> {
  const issues: unknown[] = [];
  const seenTokens = new Set<string>();
  let nextPageToken: string | null = null;
  for (let page = 0; page < 100; page++) {
    const response = await apiClient.post<APIResponse<JiraPage>>('/windrunner/atlassian/issues', {
      issue_keys: issueKeys,
      ...(nextPageToken ? { next_page_token: nextPageToken } : {}),
    });
    const result: JiraPage = response.data.data;
    if (!result || !Array.isArray(result.issues) || typeof result.is_last !== 'boolean') {
      throw new Error('Jira returned an invalid result.');
    }
    issues.push(...result.issues);
    if (result.is_last) return { issues };
    if (typeof result.next_page_token !== 'string' || !result.next_page_token || seenTokens.has(result.next_page_token)) {
      throw new Error('Jira returned invalid pagination information.');
    }
    seenTokens.add(result.next_page_token);
    nextPageToken = result.next_page_token;
  }
  throw new Error('Jira returned too many pages to refresh the dashboard.');
}

export default function WindrunnerDashboard() {
  const iframe = useRef<HTMLIFrameElement>(null);
  const nonce = useRef(crypto.randomUUID());
  const jiraKeys = useRef<string[]>([]);
  const { data: user } = useCurrentUser();
  const [html, setHtml] = useState<string>();
  const [error, setError] = useState<string>();
  const [storageError, setStorageError] = useState<string>();
  const preferenceKey = user ? `windrunner.preferences.${user.tenant_id}.${user.user_id}` : undefined;

  useEffect(() => {
    if (!preferenceKey) return;
    let active = true;
    let preferences: Record<string, unknown> = {};
    try {
      const saved = window.localStorage.getItem(preferenceKey);
      if (saved) {
        const parsed: unknown = JSON.parse(saved);
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('Invalid preferences.');
        preferences = Object.fromEntries(Object.entries(parsed).filter(([key]) => PREFERENCE_KEYS.has(key)));
      }
    } catch {
      setStorageError('Dashboard preferences could not be loaded. Changes may not be saved.');
    }
    loadDashboard(nonce.current, preferences).then((result) => {
      if (active) { jiraKeys.current = result.jiraKeys; setHtml(result.html); }
    })
      .catch((err: unknown) => { if (active) setError(getApiErrorMessage(err, 'Could not load the dashboard snapshot.')); });
    return () => { active = false; };
  }, [preferenceKey]);

  useEffect(() => {
    if (!preferenceKey) return;
    let port: MessagePort | undefined;
    const onRequest = async (event: MessageEvent<BridgeRequest | { type: 'windrunner-preference'; key: string; value: unknown }>) => {
      if (!port) return;
      if (event.data?.type === 'windrunner-preference') {
        if (!PREFERENCE_KEYS.has(event.data.key)) return;
        try {
          const saved = window.localStorage.getItem(preferenceKey);
          const preferences: unknown = saved ? JSON.parse(saved) : {};
          if (!preferences || typeof preferences !== 'object' || Array.isArray(preferences)) throw new Error('Invalid preferences.');
          const updated = JSON.stringify({ ...preferences, [event.data.key]: event.data.value });
          if (updated.length > 32_000) throw new Error('Preferences too large.');
          window.localStorage.setItem(preferenceKey, updated);
          setStorageError(undefined);
        } catch {
          setStorageError('Dashboard preferences could not be saved.');
        }
        return;
      }
      if (event.data?.type !== 'windrunner-request' || !Number.isSafeInteger(event.data.id)) return;
      const target = port;
      try {
        let payload: { issues: unknown[] } | { entities: unknown[] };
        if (event.data.server === 'Atlassian' && event.data.tool === 'searchJiraIssuesUsingJql') {
          payload = await queryJira(jiraKeys.current);
        } else if (event.data.server === 'Violetgov MCP' && event.data.tool === 'exploreEntities') {
          payload = await queryViolet(violetArguments(event.data));
        } else {
          throw new Error('Unsupported dashboard refresh request.');
        }
        target.postMessage({ type: 'windrunner-response', id: event.data.id, payload });
      } catch (err) {
        target.postMessage({ type: 'windrunner-response', id: event.data.id, error: getApiErrorMessage(err, 'Refresh failed.') });
      }
    };
    const onConnect = (event: MessageEvent<{ type: string; nonce: string }>) => {
      if (port || !iframe.current?.contentWindow || event.source !== iframe.current.contentWindow ||
          event.data?.type !== 'windrunner-connect' || event.data.nonce !== nonce.current || !event.ports[0]) return;
      port = event.ports[0];
      port.onmessage = onRequest;
      port.start();
    };
    window.addEventListener('message', onConnect);
    return () => { window.removeEventListener('message', onConnect); port?.close(); };
  }, [preferenceKey]);

  return (
    <NavigationGuardProvider>
      <TopBar mode="landing" />
      <Box sx={{ pt: `${HEADER_HEIGHT}px`, height: '100vh', display: 'flex', flexDirection: 'column' }}>
        {error && <Alert severity="error">{error}</Alert>}
        {storageError && <Alert severity="warning">{storageError}</Alert>}
        {!html && !error && <LinearProgress aria-label="Loading WindRunner dashboard" />}
        {html && <Box component="iframe" ref={iframe} title="WindRunner Systems Engineering dashboard"
          sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" srcDoc={html}
          sx={{ border: 0, width: '100%', flex: 1 }} />}
      </Box>
    </NavigationGuardProvider>
  );
}
