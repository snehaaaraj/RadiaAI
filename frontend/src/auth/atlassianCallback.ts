interface AtlassianCallback {
  state: string;
  code?: string;
  error?: string;
}

let pending: AtlassianCallback | null = null;

/** Strip the OAuth response before MSAL, routing, or app requests can see it. */
export function captureAtlassianCallback(): void {
  const url = new URL(window.location.href);
  if (url.pathname !== '/settings/atlassian-callback') return;
  const state = url.searchParams.get('state') ?? '';
  const code = url.searchParams.get('code');
  const error = url.searchParams.get('error');
  pending = { state, ...(error ? { error } : { code: code ?? '' }) };
  window.history.replaceState(window.history.state, '', url.pathname.replace(/\/atlassian-callback$/, ''));
}

export function takeAtlassianCallback(): AtlassianCallback | null {
  const callback = pending;
  pending = null;
  return callback;
}
