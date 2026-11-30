import apiClient from './client';
import type { APIResponse, ChatMessage } from '@/types/api';

export interface ChatIdentity {
  tenant_id: string;
  user_id: string;
}

export interface ChatHistoryData {
  messages: ChatMessage[];
  revision: string | null;
}

export async function fetchChatHistory(identity: ChatIdentity): Promise<ChatHistoryData> {
  const { data } = await apiClient.get<APIResponse<ChatHistoryData>>('/chat/history', { params: identity });
  return data.data;
}

export async function appendChatHistory(
  identity: ChatIdentity, operationId: string, messages: ChatMessage[],
): Promise<ChatHistoryData> {
  const { data } = await apiClient.post<APIResponse<ChatHistoryData>>('/chat/history/append', {
    ...identity, operation_id: operationId, messages,
  });
  return data.data;
}

export async function clearChatHistory(
  identity: ChatIdentity, operationId: string, revision: string | null,
): Promise<ChatHistoryData> {
  const { data } = await apiClient.post<APIResponse<ChatHistoryData>>('/chat/history/clear', {
    ...identity, operation_id: operationId, revision,
  });
  return data.data;
}
