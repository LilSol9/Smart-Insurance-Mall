import { SafetyCertificateOutlined } from '@ant-design/icons';
import { useEffect, useState } from 'react';

import { logoutAccount, restoreSession } from './api';
import { clearAuth } from './auth';
import { ApplicationPage } from './pages/ApplicationPage';
import { AdvisorPage } from './pages/AdvisorPage';
import { HomePage } from './pages/HomePage';
import type { AuthSession } from './types';

function navigate(path: string) {
  window.history.pushState({}, '', path);
  window.dispatchEvent(new PopStateEvent('popstate'));
}

function applyPath(target: { productId: string; planId: string; itemId: string }) {
  const params = new URLSearchParams({
    product_id: target.productId,
    plan_id: target.planId,
    item_id: target.itemId,
  });
  return `/apply?${params.toString()}`;
}

export default function App() {
  const [path, setPath] = useState(window.location.pathname);
  // access token 只存在内存里，刷新页面后先静默 refresh 恢复会话，再决定是否渲染登录框
  const [booting, setBooting] = useState(true);
  const [session, setSession] = useState<AuthSession | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  // 首页 hero 里填的问题：登录后进入顾问页预填到输入框
  const [pendingQuestion, setPendingQuestion] = useState('');

  useEffect(() => {
    const updatePath = () => setPath(window.location.pathname);
    window.addEventListener('popstate', updatePath);
    return () => window.removeEventListener('popstate', updatePath);
  }, []);

  useEffect(() => {
    let cancelled = false;
    restoreSession()
      .then((restored) => {
        if (cancelled) return;
        setSession(restored);
      })
      .catch(() => {
        if (!cancelled) setSession(null);
      })
      .finally(() => {
        if (!cancelled) setBooting(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function authenticated(nextSession: AuthSession) {
    setSession(nextSession);
    setAuthNotice(null);
  }

  async function logout() {
    await logoutAccount();
    setSession(null);
    if (path === '/advisor' || path === '/apply') navigate('/');
  }

  function sessionExpired() {
    clearAuth();
    setSession(null);
    setAuthNotice('登录已过期，请重新登录');
    navigate('/');
  }

  if (booting) {
    return (
      <div className="boot-screen" aria-label="正在恢复登录状态">
        <div className="boot-screen__mark">
          <SafetyCertificateOutlined />
        </div>
        <strong>保险商城</strong>
        <div className="boot-screen__bar">
          <span />
        </div>
      </div>
    );
  }

  if (path === '/advisor' && session) {
    return (
      <AdvisorPage
        session={session}
        initialQuestion={pendingQuestion}
        onInitialQuestionHandled={() => setPendingQuestion('')}
        onBack={() => navigate('/')}
        onSessionExpired={sessionExpired}
        onApplyProduct={(target) => navigate(applyPath(target))}
      />
    );
  }

  if (path === '/apply' && session) {
    return (
      <ApplicationPage
        session={session}
        onBack={() => navigate('/advisor')}
        onSessionExpired={sessionExpired}
      />
    );
  }

  return (
    <HomePage
      session={session}
      initialAuthOpen={path === '/advisor' || path === '/apply' || authNotice !== null}
      authNotice={authNotice}
      onAuthNoticeDismiss={() => setAuthNotice(null)}
      onAuthenticated={authenticated}
      onLogout={() => void logout()}
      onConsult={(question) => {
        setPendingQuestion(question ?? '');
        navigate('/advisor');
      }}
    />
  );
}
