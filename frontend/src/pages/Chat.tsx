import { useState } from 'react';
import Box from '@mui/material/Box';
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import Paper from '@mui/material/Paper';
import TextField from '@mui/material/TextField';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import Divider from '@mui/material/Divider';
import CircularProgress from '@mui/material/CircularProgress';
import Chip from '@mui/material/Chip';
import Link from '@mui/material/Link';
import Stack from '@mui/material/Stack';
import SendIcon from '@mui/icons-material/Send';
import BoltIcon from '@mui/icons-material/Bolt';
import HubIcon from '@mui/icons-material/Hub';
import { useChatStream } from '@/hooks/useChatStream';
import { useChatHistory } from '@/hooks/useChatHistory';
import { useAppContext } from '@/context/useAppContext';
import type { ChatSource, JamaWritePreview } from '@/types/api';
import { JamaWriteConfirmation } from '@/components/chat/JamaWriteConfirmation';
import { MessageText } from '@/components/chat/MessageText';
import { ChatConversation } from '@/components/chat/ChatConversation';
import { RadiaModeToggle } from '@/components/chat/RadiaModeToggle';
import { changeChatMode, deriveChatMode, planChatSend } from '@/utils/chatMode';

const HISTORY_TURNS_SENT_TO_API = 10;

interface ConversationTurn {
  role: 'user' | 'assistant';
  content: string;
}

interface McpTurnInfo {
  answer: string;
  usedMcp: boolean;
  sources: ChatSource[];
}

export default function Chat() {
  const { motionPreference } = useAppContext();
  const [input, setInput] = useState('');
  const [writePreview, setWritePreview] = useState<JamaWritePreview | null>(null);
  const { history, setHistory, isLoading, error, retryHistory } = useChatHistory();
  const [mcpInfoByIndex, setMcpInfoByIndex] = useState<Record<number, McpTurnInfo>>({});
  const { isStreaming, streamingText, sendMessage } = useChatStream();
  const isRadiaMode = deriveChatMode(history) === 'radiaai';

  const handleSend = () => {
    const text = input.trim();
    if (!text || isStreaming || isLoading || error) return;
    setWritePreview(null);

    const plan = planChatSend(history, text, HISTORY_TURNS_SENT_TO_API);
    const userTurn: ConversationTurn = { role: 'user', content: text };
    setInput('');

    if (plan.kind === 'local') {
      setHistory((prev) => [...prev, userTurn, { role: 'assistant', content: plan.notice }]);
      return;
    }

    setHistory((prev) => [...prev, userTurn]);

    sendMessage(
      {
        question: plan.question,
        conversation_history: plan.history,
        citation_style: 'none',
        mode: plan.mode,
      },
      {
        onDone: (data) => {
          setWritePreview(data.jama_write_preview ?? null);
          setHistory((prev) => {
            const next = [...prev, { role: 'assistant' as const, content: data.answer }];
            if (data.used_mcp) {
              const index = next.length - 1;
              setMcpInfoByIndex((info) => ({
                ...info,
                [index]: { answer: data.answer, usedMcp: true, sources: data.sources ?? [] },
              }));
            }
            return next;
          });
        },
        onError: (message) => {
          setHistory((prev) => [...prev, { role: 'assistant', content: `Error: ${message}` }]);
        },
      }
    );
  };

  return (
    <Box display="flex" flexDirection="column" flexGrow={1} minHeight={0}>
      <Box display="flex" alignItems="center" justifyContent="space-between" mb={2} flexShrink={0}>
        <Typography variant="h5" fontWeight={700}>
          Chat
        </Typography>
        <RadiaModeToggle
          checked={isRadiaMode}
          disabled={isStreaming || isLoading || !!error}
          onChange={(checked) => {
            setWritePreview(null);
            setHistory((prev) => changeChatMode(prev, checked ? 'radiaai' : 'standards'));
          }}
        />
      </Box>

      {error && (
        <Alert severity="error" action={<Button onClick={retryHistory}>Retry</Button>}>
          {error}
        </Alert>
      )}
      {/* Conversation area - the only part of this page that scrolls. */}
      <Paper
        variant="outlined"
        sx={{ display: 'flex', flexDirection: 'column', flexGrow: 1, minHeight: 0, overflow: 'hidden', mb: 2 }}
      >
        <ChatConversation reduceMotion={motionPreference === 'reduced'}>
          {history.length === 0 && (
            <Box
              display="flex"
              flexDirection="column"
              alignItems="center"
              justifyContent="center"
              height="100%"
              gap={1}
              color="text.secondary"
            >
              <BoltIcon fontSize="large" />
              <Typography>Ask a question about your documents</Typography>
              <Typography variant="body2">
                Turn on Radia AI to ask about live engineering data.
              </Typography>
            </Box>
          )}

          {history.map((turn, i) => (
            <Box
              key={i}
              mb={2}
              display="flex"
              flexDirection="column"
              alignItems={turn.role === 'user' ? 'flex-end' : 'flex-start'}
            >
              <Paper
                elevation={0}
                sx={{
                  p: 2,
                  maxWidth: '75%',
                  bgcolor: turn.role === 'user' ? 'primary.main' : 'background.paper',
                  color: turn.role === 'user' ? 'white' : 'text.primary',
                  border: turn.role === 'assistant' ? '1px solid' : 'none',
                  borderColor: 'divider',
                }}
              >
                <Typography variant="body1" sx={{ whiteSpace: 'pre-wrap' }}>
                  <MessageText content={turn.content} />
                </Typography>
              </Paper>
              {mcpInfoByIndex[i]?.usedMcp && mcpInfoByIndex[i].answer === turn.content && (
                <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" mt={0.5}>
                  <Chip
                    icon={<HubIcon />}
                    label="Engineering data"
                    size="small"
                    color="info"
                    variant="outlined"
                  />
                  {mcpInfoByIndex[i].sources.map((source) => (
                    <Link
                      key={source.url}
                      href={source.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      variant="caption"
                    >
                      {source.label}
                    </Link>
                  ))}
                </Stack>
              )}
            </Box>
          ))}

          {isRadiaMode && writePreview && (
            <JamaWriteConfirmation
              key={writePreview.confirmation_token}
              preview={writePreview}
              disabled={isStreaming || isLoading || !!error}
              onCancel={() => setWritePreview(null)}
              onError={(message) => {
                setHistory((prev) => [...prev, { role: 'assistant', content: message }]);
              }}
              onComplete={(data) => {
                setWritePreview(null);
                setHistory((prev) => [...prev, { role: 'assistant', content: data.answer }]);
              }}
            />
          )}

          {isStreaming && streamingText && (
            <Box mb={2} display="flex" flexDirection="column" alignItems="flex-start">
              <Paper
                elevation={0}
                sx={{ p: 2, maxWidth: '75%', border: '1px solid', borderColor: 'divider' }}
              >
                <Typography variant="body1" sx={{ whiteSpace: 'pre-wrap' }}>
                  <MessageText content={streamingText} />
                </Typography>
              </Paper>
            </Box>
          )}

          {isStreaming && !streamingText && (
            <Box display="flex" alignItems="center" gap={1} color="text.secondary">
              <CircularProgress size={16} />
              <Typography variant="body2">Thinking…</Typography>
            </Box>
          )}
        </ChatConversation>
      </Paper>

      <Divider sx={{ flexShrink: 0 }} />

      {/* Input area */}
      <Box display="flex" gap={1} pt={2} flexShrink={0}>
        <TextField
          fullWidth
          multiline
          maxRows={4}
          placeholder={
            isRadiaMode ? 'Ask about engineering data…' : 'Ask a question about your documents…'
          }
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          disabled={isStreaming || isLoading || !!error}
          size="small"
        />
        <IconButton
          color="primary"
          onClick={handleSend}
          disabled={isStreaming || isLoading || !!error || !input.trim()}
          sx={{ alignSelf: 'flex-end' }}
        >
          <SendIcon />
        </IconButton>
      </Box>
    </Box>
  );
}
