import {
  applyAuthPayload,
  clearAuth,
  getAccessToken,
  getSession,
  hasFreshAccessToken,
} from './auth';
import type { AuthPayload } from './auth';
import type {
  AuthSession,
  ChatHistory,
  ChatThread,
  InsuranceCategory,
  PlanInterrupt,
  Product,
  StreamHandoff,
  StreamProgress,
} from './types';

export const API_BASE = '/api/v1';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** 业务错误码，例如 INVALID_CREDENTIALS / USER_EXISTS / RATE_LIMITED */
    readonly code?: string,
    /** 429 限流时距离可重试的秒数（来自 Retry-After 响应头） */
    readonly retryAfterSeconds?: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function toApiError(response: Response, fallback: string): Promise<ApiError> {
  const error = await response.json().catch(() => null);
  const retryAfterHeader = response.headers.get('Retry-After');
  const retryAfter = retryAfterHeader === null ? NaN : Number(retryAfterHeader);
  return new ApiError(
    error?.message ?? error?.detail ?? fallback,
    response.status,
    typeof error?.code === 'string' ? error.code : undefined,
    Number.isFinite(retryAfter) && retryAfter > 0 ? Math.ceil(retryAfter) : undefined,
  );
}

async function publicRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  });
  if (!response.ok) {
    throw await toApiError(response, '请求失败，请稍后重试');
  }
  return response.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// 登录态：access token 只在内存中，refresh token 在 httpOnly cookie 中
// ---------------------------------------------------------------------------

let refreshPromise: Promise<AuthSession | null> | null = null;

/** 用 refresh cookie 换新的 access token（并发调用共享同一个请求） */
export function refreshSession(): Promise<AuthSession | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const response = await fetch(`${API_BASE}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
        });
        if (!response.ok) {
          clearAuth();
          return null;
        }
        const payload = (await response.json()) as AuthPayload;
        return applyAuthPayload(payload);
      } catch {
        clearAuth();
        return null;
      }
    })().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

/** 启动时静默恢复登录态：access token 只在内存里，刷新页面后必须靠 refresh cookie 重新换 */
export async function restoreSession(): Promise<AuthSession | null> {
  if (hasFreshAccessToken() && getSession()) {
    return getSession();
  }
  return refreshSession();
}

export async function registerAccount(input: {
  username: string;
  email: string;
  password: string;
}): Promise<AuthSession> {
  const payload = await publicRequest<AuthPayload>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(input),
  });
  return applyAuthPayload(payload);
}

export async function loginAccount(input: {
  username: string;
  password: string;
}): Promise<AuthSession> {
  const payload = await publicRequest<AuthPayload>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(input),
  });
  return applyAuthPayload(payload);
}

export async function logoutAccount(): Promise<void> {
  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
    });
  } catch {
    // 网络异常时也清掉本地登录态，避免界面卡在已登录状态
  } finally {
    clearAuth();
  }
}

/** 带 Bearer token 的业务请求；access token 缺失/临近过期/401 时自动 refresh 一次 */
async function authorizedFetch(path: string, init?: RequestInit): Promise<Response> {
  if (!hasFreshAccessToken()) {
    const restored = await refreshSession();
    if (!restored) {
      throw new ApiError('登录已过期，请重新登录', 401, 'INVALID_ACCESS_TOKEN');
    }
  }
  const send = () =>
    fetch(`${API_BASE}${path}`, {
      ...init,
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${getAccessToken() ?? ''}`,
        ...init?.headers,
      },
    });

  let response = await send();
  if (response.status === 401) {
    const restored = await refreshSession();
    if (restored) {
      response = await send();
    }
  }
  return response;
}

async function authorizedRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await authorizedFetch(path, init);
  if (!response.ok) {
    throw await toApiError(response, '请求失败，请稍后重试');
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

// ---------------------------------------------------------------------------
// 业务接口
// ---------------------------------------------------------------------------

export function listProducts(
  category: InsuranceCategory | 'all',
  signal?: AbortSignal,
): Promise<Product[]> {
  const params = new URLSearchParams();
  if (category !== 'all') {
    params.set('category', category);
  }
  const query = params.toString();
  return publicRequest<Product[]>(`/products${query ? `?${query}` : ''}`, { signal });
}

export function markPlanItemInsured(planId: string, itemId: string): Promise<unknown> {
  return authorizedRequest<unknown>(
    `/insurance-plans/${encodeURIComponent(planId)}/items/${encodeURIComponent(itemId)}/insured`,
    { method: 'PATCH' },
  );
}

export function getInsurancePlan(planId: string): Promise<unknown> {
  return authorizedRequest<unknown>(`/insurance-plans/${encodeURIComponent(planId)}`);
}

export function listChatThreads(): Promise<ChatThread[]> {
  return authorizedRequest<ChatThread[]>('/chat-threads');
}

export function createChatThread(title = '保险咨询'): Promise<ChatThread> {
  return authorizedRequest<ChatThread>('/chat-threads', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
}

export function getChatHistory(threadId: string): Promise<ChatHistory> {
  return authorizedRequest<ChatHistory>(`/chat-threads/${threadId}/messages`);
}

export function renameChatThread(threadId: string, title: string): Promise<ChatThread> {
  return authorizedRequest<ChatThread>(`/chat-threads/${threadId}`, {
    method: 'PATCH',
    body: JSON.stringify({ title }),
  });
}

export async function deleteChatThread(threadId: string): Promise<void> {
  await authorizedRequest<void>(`/chat-threads/${threadId}`, {
    method: 'DELETE',
  });
}

export async function streamChat(
  threadId: string,
  input: { message?: string; decision?: Record<string, unknown> },
  handlers: StreamChatHandlers,
): Promise<void> {
  const response = await authorizedFetch('/chat', {
    method: 'POST',
    body: JSON.stringify({ thread_id: threadId, ...input }),
  });
  if (!response.ok || !response.body) {
    throw await toApiError(response, '消息发送失败，请稍后重试');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? '';
    parts.forEach((eventText) => handleSseEvent(eventText, handlers));
  }
  if (buffer.trim()) {
    handleSseEvent(buffer, handlers);
  }
}

interface StreamChatHandlers {
  onMessage: (chunk: string) => void;
  onAdditionalInfo?: (info: unknown) => void;
  onInterrupt?: (interrupt: PlanInterrupt) => void;
  /** 工具进度（tool_start）与出口审核状态（guard_check） */
  onProgress?: (progress: StreamProgress) => void;
  /** 输入护栏命中，转人工 */
  onHandoff?: (handoff: StreamHandoff) => void;
}

function handleSseEvent(eventText: string, handlers: StreamChatHandlers) {
  const lines = eventText.split(/\r?\n/);
  const event = lines.find((line) => line.startsWith('event:'))?.slice(6).trim();
  const data = lines
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n');
  if (!data) return;
  if (event === 'message') {
    handlers.onMessage(parseSseMessage(data));
    return;
  }
  if (event === 'interrupt') {
    const interrupt = parseInterrupt(data);
    if (interrupt) handlers.onInterrupt?.(interrupt);
    return;
  }
  if (event === 'additional_info') {
    handlers.onAdditionalInfo?.(parseJsonLike(data) ?? data);
    return;
  }
  if (event === 'progress') {
    const progress = parseJsonLike(data);
    if (progress && typeof progress === 'object') {
      handlers.onProgress?.(progress as StreamProgress);
    }
    return;
  }
  if (event === 'handoff') {
    const handoff = parseJsonLike(data);
    if (handoff && typeof handoff === 'object') {
      handlers.onHandoff?.(handoff as StreamHandoff);
    }
  }
}

function parseSseMessage(data: string): string {
  try {
    const value = JSON.parse(data) as unknown;
    return typeof value === 'string' ? value : JSON.stringify(value);
  } catch {
    return data;
  }
}

function parseInterrupt(data: string): PlanInterrupt | null {
  const parsed = parseJsonLike(data);
  const value = Array.isArray(parsed) ? parsed[0] : parsed;
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<PlanInterrupt>;
  if (!('plan' in candidate) || typeof candidate.confirm_info !== 'string') return null;
  return {
    plan: candidate.plan,
    confirm_info: candidate.confirm_info,
    action: Array.isArray(candidate.action)
      ? candidate.action.filter((item): item is 'approve' | 'reject' =>
          item === 'approve' || item === 'reject',
        )
      : ['approve', 'reject'],
  };
}

function parseJsonLike(data: string): unknown {
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}
