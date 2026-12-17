import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';
import apiClient from '@/api/client';
import type { APIResponse } from '@/types/api';
import { getApiErrorMessage } from '@/utils/apiErrorMessage';
import { takeAtlassianCallback } from '@/auth/atlassianCallback';

interface AtlassianSite {
  id: string;
  name: string;
  url: string;
}

interface AtlassianAccountStatus {
  linking_enabled: boolean;
  linked: boolean;
  relink_required: boolean;
  linked_at: string | null;
  sites: AtlassianSite[];
  selected_site_id: string | null;
}

const queryKey = ['windrunner', 'atlassian', 'account'] as const;

export function AtlassianAccountCard() {
  const queryClient = useQueryClient();
  const [callbackMessage, setCallbackMessage] = useState<{ severity: 'success' | 'error'; text: string } | null>(null);
  const [callbackPending, setCallbackPending] = useState(false);
  const account = useQuery({
    queryKey,
    queryFn: async () =>
      (await apiClient.get<APIResponse<AtlassianAccountStatus>>('/windrunner/atlassian/account')).data.data,
    retry: false,
  });
  const connect = useMutation({
    mutationFn: async () =>
      (await apiClient.post<APIResponse<{ authorization_url: string }>>('/windrunner/atlassian/connect')).data.data,
    onSuccess: ({ authorization_url }) => window.location.assign(authorization_url),
  });
  const unlink = useMutation({
    mutationFn: async () =>
      (await apiClient.delete<APIResponse<AtlassianAccountStatus>>('/windrunner/atlassian/account')).data.data,
    onSuccess: (status) => queryClient.setQueryData(queryKey, status),
  });
  const selectSite = useMutation({
    mutationFn: async (cloud_id: string) =>
      (await apiClient.put<APIResponse<AtlassianAccountStatus>>(
        '/windrunner/atlassian/account/site',
        { cloud_id },
      )).data.data,
    onSuccess: (status) => queryClient.setQueryData(queryKey, status),
  });

  useEffect(() => {
    const callback = takeAtlassianCallback();
    if (!callback) return;
    setCallbackPending(true);
    void apiClient.post<APIResponse<{ connected: boolean; reason: string | null }>>(
      '/windrunner/atlassian/oauth/callback', callback,
    ).then(({ data }) => {
      setCallbackMessage(data.data.connected
        ? { severity: 'success', text: 'Your Jira account is connected.' }
        : { severity: 'error', text: 'Atlassian access was not granted. You can try connecting again.' });
      void queryClient.invalidateQueries({ queryKey });
    }).catch((error: unknown) => {
      setCallbackMessage({ severity: 'error', text: getApiErrorMessage(error) });
    }).finally(() => setCallbackPending(false));
  }, [queryClient]);

  const busy = callbackPending || connect.isPending || unlink.isPending || selectSite.isPending;
  if (account.isLoading) return <CircularProgress size={24} />;
  if (account.isError || !account.data) {
    return <Alert severity="warning">Could not load Jira account status: {getApiErrorMessage(account.error)}</Alert>;
  }
  if (!account.data.linking_enabled) {
    return <Alert severity="info">Per-user Jira account linking is not configured on this server.</Alert>;
  }

  return (
    <Stack spacing={1.5} alignItems="flex-start">
      {callbackMessage && <Alert severity={callbackMessage.severity}>{callbackMessage.text}</Alert>}
      {account.data.relink_required && (
        <Alert severity="warning">Your Jira link may require reconnection. If a refresh is running, wait briefly; otherwise reconnect.</Alert>
      )}
      {connect.isError && <Alert severity="error">{getApiErrorMessage(connect.error)}</Alert>}
      {unlink.isError && <Alert severity="error">{getApiErrorMessage(unlink.error)}</Alert>}
      {selectSite.isError && <Alert severity="error">{getApiErrorMessage(selectSite.error)}</Alert>}
      {account.data.linked ? (
        <>
          <Typography>
            Your Jira account is connected. WindRunner reads Jira issues using your Atlassian permissions.
          </Typography>
          {account.data.sites.length > 1 && (
            <Select
              size="small"
              value={account.data.selected_site_id ?? ''}
              displayEmpty
              disabled={busy}
              onChange={(event) => selectSite.mutate(event.target.value)}
              inputProps={{ 'aria-label': 'Jira site for WindRunner' }}
            >
              <MenuItem value="" disabled>Select a Jira site</MenuItem>
              {account.data.sites.map((site) => (
                <MenuItem key={site.id} value={site.id}>{site.name} ({site.url})</MenuItem>
              ))}
            </Select>
          )}
          {account.data.sites.length === 1 && (
            <Typography variant="body2" color="text.secondary">
              Jira site: {account.data.sites[0].name} ({account.data.sites[0].url})
            </Typography>
          )}
          <Button color="error" disabled={busy} onClick={() => unlink.mutate()}>Disconnect Jira</Button>
          <Button variant="outlined" disabled={busy} onClick={() => connect.mutate()}>Reconnect Jira</Button>
        </>
      ) : (
        <>
          <Typography variant="body2" color="text.secondary">
            Connect your own Atlassian account to refresh WindRunner Jira issue status. Only read-only Jira
            issue access is requested; your tokens are encrypted and never shared with other users.
          </Typography>
          <Button variant="outlined" disabled={busy} onClick={() => connect.mutate()}>
            {connect.isPending ? 'Connecting…' : 'Connect Jira account'}
          </Button>
        </>
      )}
    </Stack>
  );
}
