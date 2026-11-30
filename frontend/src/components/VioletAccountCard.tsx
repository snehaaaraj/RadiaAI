import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import apiClient from '@/api/client';
import type { APIResponse } from '@/types/api';
import { getApiErrorMessage } from '@/utils/apiErrorMessage';

interface VioletAccountStatus {
  linking_enabled: boolean;
  linked: boolean;
  relink_required: boolean;
  linked_at: string | null;
}

const queryKey = ['violet', 'account'] as const;

export function VioletAccountCard() {
  const queryClient = useQueryClient();
  const account = useQuery({
    queryKey,
    queryFn: async () => (await apiClient.get<APIResponse<VioletAccountStatus>>('/violet/account')).data.data,
    retry: false,
  });
  const link = useMutation({
    gcTime: 0,
    mutationFn: async (apiKey: string) =>
      (await apiClient.put<APIResponse<VioletAccountStatus>>('/violet/account', { api_key: apiKey })).data.data,
    onSuccess: (status) => queryClient.setQueryData(queryKey, status),
  });
  const test = useMutation({
    gcTime: 0,
    mutationFn: async (apiKey: string) =>
      apiClient.post<APIResponse<boolean>>('/violet/account/test', { api_key: apiKey }),
  });
  const unlink = useMutation({
    mutationFn: async () =>
      (await apiClient.delete<APIResponse<VioletAccountStatus>>('/violet/account')).data.data,
    onSuccess: (status) => queryClient.setQueryData(queryKey, status),
  });
  const [editing, setEditing] = useState(false);
  const [apiKey, setApiKey] = useState('');
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const busy = link.isPending || test.isPending || unlink.isPending;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage(null);
    try {
      await link.mutateAsync(apiKey.trim());
      setApiKey('');
      setEditing(false);
    } catch (error) {
      setMessage({ ok: false, text: getApiErrorMessage(error) });
    } finally {
      link.reset();
    }
  };

  const testConnection = async () => {
    setMessage(null);
    try {
      await test.mutateAsync(apiKey.trim());
      setMessage({ ok: true, text: 'Connection verified. Save the key to link your account.' });
    } catch (error) {
      setMessage({ ok: false, text: getApiErrorMessage(error) });
    } finally {
      test.reset();
    }
  };

  if (account.isLoading) return <CircularProgress size={24} />;
  if (account.isError || !account.data) {
    return <Alert severity="warning">Could not load Violet account status: {getApiErrorMessage(account.error)}</Alert>;
  }
  if (!account.data.linking_enabled) {
    return <Alert severity="info">Personal Violet account linking is not enabled on this server.</Alert>;
  }
  if (account.data.linked && !editing) {
    return (
      <Stack spacing={1.5} alignItems="flex-start">
        <Typography>Your Violet API key is linked. The saved key is never displayed.</Typography>
        {unlink.isError && <Alert severity="error">{getApiErrorMessage(unlink.error)}</Alert>}
        <Stack direction="row" spacing={1}>
          <Button variant="outlined" disabled={busy} onClick={() => { setMessage(null); setEditing(true); }}>
            Replace key
          </Button>
          <Button color="error" disabled={busy} onClick={() => unlink.mutate()}>Unlink</Button>
        </Stack>
      </Stack>
    );
  }
  return (
    <Box component="form" onSubmit={submit}>
      <Stack spacing={2} alignItems="flex-start">
        {account.data.relink_required && <Alert severity="warning">Your saved key cannot be decrypted. Link it again.</Alert>}
        <Typography variant="body2" color="text.secondary">
          Enter your personal Violet API key. Radia verifies access and stores the key encrypted.
          Verification does not match the Violet account to your Microsoft identity.
        </Typography>
        <TextField
          label="Violet API key"
          type="password"
          size="small"
          value={apiKey}
          onChange={(event) => { setApiKey(event.target.value); setMessage(null); }}
          autoComplete="new-password"
          required
          fullWidth
          disabled={busy}
        />
        {message && <Alert severity={message.ok ? 'success' : 'error'}>{message.text}</Alert>}
        <Stack direction="row" spacing={1}>
          <Button variant="outlined" disabled={busy || !apiKey.trim()} onClick={testConnection}>
            {test.isPending ? 'Testing…' : 'Test connection'}
          </Button>
          <Button type="submit" variant="contained" disabled={busy || !apiKey.trim()}>
            {link.isPending ? 'Verifying…' : 'Link Violet account'}
          </Button>
          {account.data.linked && (
            <Button disabled={busy} onClick={() => { setApiKey(''); setMessage(null); setEditing(false); }}>
              Cancel
            </Button>
          )}
        </Stack>
      </Stack>
    </Box>
  );
}
