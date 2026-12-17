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

const JSON_FILES = ['data.json', 'catalog.json', 'se.json', 'ops.json', 'wtb.json', 'jira.json', 'jkeys.json', 'sysmat.json'];
const IMAGES = ['bad311.png', 'bad312.png', 'bad791.png', 'dec31.png', 'dec79.png', 'idef311.png', 'idef312.png', 'idef791.png', 'radia-logo-white.png'];
const PREFIX = '/windrunner/snapshot/';

type ToolResult = {
  content: { type: string; text?: string }[];
  isError: boolean;
  structuredContent?: Record<string, unknown>;
};

function blobAsDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => typeof reader.result === 'string' ? resolve(reader.result) : reject(new Error('Invalid image.'));
    reader.onerror = () => reject(new Error('Could not read dashboard image.'));
    reader.readAsDataURL(blob);
  });
}

async function loadDashboard(nonce: string): Promise<string> {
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
  // The snapshot is data, not script: escape it before embedding it into srcdoc.
  const encoded = JSON.stringify(files).replaceAll('<', '\\u003c');
  const bridge = `<script>
    const snapshotFiles = ${encoded};
    window.fetch = async (name) => Object.hasOwn(snapshotFiles, name)
      ? new Response(snapshotFiles[name], {status: 200, headers: {'Content-Type': 'application/json'}})
      : new Response('Not found', {status: 404});
    let requestId = 0;
    const pending = new Map();
    const channel = new MessageChannel();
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
      'Refresh ACF statuses from Violet. Jira refresh requires per-user Atlassian OAuth.')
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

export default function WindrunnerDashboard() {
  const iframe = useRef<HTMLIFrameElement>(null);
  const nonce = useRef(crypto.randomUUID());
  const [html, setHtml] = useState<string>();
  const [error, setError] = useState<string>();

  useEffect(() => {
    let active = true;
    loadDashboard(nonce.current).then((result) => { if (active) setHtml(result); })
      .catch((err: unknown) => { if (active) setError(getApiErrorMessage(err, 'Could not load the dashboard snapshot.')); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let port: MessagePort | undefined;
    const onRequest = async (event: MessageEvent<BridgeRequest>) => {
      if (!port || event.data?.type !== 'windrunner-request' || !Number.isSafeInteger(event.data.id)) return;
      const target = port;
      try {
        if (event.data.server === 'Atlassian') throw new Error('Jira refresh requires per-user Atlassian OAuth, which is not yet available.');
        if (event.data.server !== 'Violetgov MCP' || event.data.tool !== 'exploreEntities') throw new Error('Unsupported dashboard refresh request.');
        const response = await apiClient.post<APIResponse<ToolResult>>('/mcp-gateway/tools/call', {
          name: 'violet_explore_entities', arguments: violetArguments(event.data),
        });
        const result = response.data.data;
        if (result.isError) throw new Error(result.content.find((part) => part.text)?.text || 'Violet refresh failed.');
        const payload = result.structuredContent ?? JSON.parse(result.content.find((part) => part.text)?.text || '{}');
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
  }, []);

  return (
    <NavigationGuardProvider>
      <TopBar mode="landing" />
      <Box sx={{ pt: `${HEADER_HEIGHT}px`, height: '100vh', display: 'flex', flexDirection: 'column' }}>
        {error && <Alert severity="error">{error}</Alert>}
        {!html && !error && <LinearProgress aria-label="Loading WindRunner dashboard" />}
        {html && <Box component="iframe" ref={iframe} title="WindRunner Systems Engineering dashboard"
          sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" srcDoc={html}
          sx={{ border: 0, width: '100%', flex: 1 }} />}
      </Box>
    </NavigationGuardProvider>
  );
}
