import type { AuthSession, UserSummary } from './types';

/**
 * 登录态只保存在内存中：
 * - access token 有效期 30 分钟，请求通过 Authorization: Bearer 携带；
 * - refresh token 由服务端写入 httpOnly cookie，前端读不到也不需要读；
 * - 刷新页面时 access token 会丢失，由 App 启动时调用 POST /auth/refresh 静默恢复。
 */

export interface AuthUserPayload {
  id: number;
  username: string;
  email: string;
  display_name?: string | null;
  displayName?: string | null;
}

export interface AuthPayload {
  access_token: string;
  token_type?: string;
  user: AuthUserPayload;
}

let accessToken: string | null = null;
let accessTokenExpiresAt = 0;
let session: AuthSession | null = null;

/** 提前 60 秒视为即将过期：发请求前先刷新，避免 SSE 中途 401 */
export const TOKEN_REFRESH_LEEWAY_MS = 60 * 1000;

function readJwtExpiry(token: string): number {
  try {
    const segment = token.split('.')[1];
    if (!segment) throw new Error('malformed token');
    const base64 = segment.replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
    const payload = JSON.parse(atob(padded)) as { exp?: number };
    if (typeof payload.exp === 'number') return payload.exp * 1000;
  } catch {
    // 解析失败时退回到一个保守的默认值
  }
  return Date.now() + 29 * 60 * 1000;
}

function toSession(user: AuthUserPayload): AuthSession {
  const summary: UserSummary = {
    id: user.id,
    username: user.username,
    email: user.email,
    displayName: user.display_name ?? user.displayName ?? null,
  };
  return { user: summary };
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function hasFreshAccessToken(): boolean {
  return Boolean(accessToken) && Date.now() + TOKEN_REFRESH_LEEWAY_MS < accessTokenExpiresAt;
}

export function getSession(): AuthSession | null {
  return session;
}

export function applyAuthPayload(payload: AuthPayload): AuthSession {
  accessToken = payload.access_token;
  accessTokenExpiresAt = readJwtExpiry(payload.access_token);
  session = toSession(payload.user);
  return session;
}

export function clearAuth(): void {
  accessToken = null;
  accessTokenExpiresAt = 0;
  session = null;
}
