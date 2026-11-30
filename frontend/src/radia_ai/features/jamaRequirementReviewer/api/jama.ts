import apiClient from '@/api/client';
import type {
  APIResponse,
  JamaAccountLinkRequest,
  JamaAccountStatus,
  JamaProjectList,
  JamaRequirement,
  JamaRequirementSearchResult,
} from '@/types/api';

export async function fetchJamaAccount(): Promise<JamaAccountStatus> {
  const { data } = await apiClient.get<APIResponse<JamaAccountStatus>>('/jama/account');
  return data.data;
}

export async function linkJamaAccount(body: JamaAccountLinkRequest): Promise<JamaAccountStatus> {
  const { data } = await apiClient.put<APIResponse<JamaAccountStatus>>('/jama/account', body);
  return data.data;
}

export async function testJamaConnection(body: JamaAccountLinkRequest): Promise<boolean> {
  const { data } = await apiClient.post<APIResponse<boolean>>('/jama/account/test', body);
  return data.data;
}

export async function unlinkJamaAccount(): Promise<JamaAccountStatus> {
  const { data } = await apiClient.delete<APIResponse<JamaAccountStatus>>('/jama/account');
  return data.data;
}

export async function fetchJamaProjects(): Promise<JamaProjectList> {
  const { data } = await apiClient.get<APIResponse<JamaProjectList>>('/jama/projects');
  return data.data;
}

export interface JamaRequirementSearchParams {
  projectId?: number;
  contains?: string;
  itemTypeId?: number;
  startAt?: number;
  maxResults?: number;
}

export async function searchJamaRequirements(
  params: JamaRequirementSearchParams
): Promise<JamaRequirementSearchResult> {
  const { data } = await apiClient.get<APIResponse<JamaRequirementSearchResult>>(
    '/jama/requirements',
    {
      params: {
        project_id: params.projectId,
        contains: params.contains,
        item_type_id: params.itemTypeId,
        start_at: params.startAt,
        max_results: params.maxResults,
      },
    }
  );
  return data.data;
}

export async function fetchJamaRequirement(itemId: number): Promise<JamaRequirement> {
  const { data } = await apiClient.get<APIResponse<JamaRequirement>>(
    `/jama/requirements/${itemId}`
  );
  return data.data;
}
