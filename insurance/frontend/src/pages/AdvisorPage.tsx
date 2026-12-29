import { ArrowLeftOutlined, ExclamationCircleOutlined, HistoryOutlined, SendOutlined } from '@ant-design/icons';
import { Button, Drawer, Input, Modal, Spin } from 'antd';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { attachInfoToLastAssistantMessage, normalizeAdditionalInfo } from '../additionalInfo';
import {
  ApiError,
  createChatThread,
  deleteChatThread,
  getChatHistory,
  getInsurancePlan,
  listChatThreads,
  renameChatThread,
  streamChat,
} from '../api';
import { Brand } from '../components/Brand';
import { ThreadRail } from '../components/ThreadRail';
import { ClauseSourceDrawer } from '../components/chat/ClauseSourceDrawer';
import { HandoffCard } from '../components/chat/HandoffCard';
import { MessageContent } from '../components/chat/MessageContent';
import { PlanInterruptCard } from '../components/chat/PlanInterruptCard';
import { GUARD_CHECK_SLOW_MS, ReplyStageIndicator } from '../components/chat/ReplyStageIndicator';
import type { ReplyStage } from '../components/chat/ReplyStageIndicator';
import { WelcomePanel } from '../components/chat/WelcomePanel';
import { collectPlanIds, mergePlanItemStatuses } from '../components/chat/planUtils';
import type { ApplyProductTarget, ProductPlanStatus } from '../components/chat/planUtils';
import type {
  AuthSession,
  ChatMessage,
  ChatThread,
  ClauseSource,
  PlanInterrupt,
  StreamHandoff,
  StreamProgress,
} from '../types';

interface AdvisorPageProps {
  session: AuthSession;
  /** 首页 hero 带过来的问题：进来后新建一条咨询并把问题预填到输入框 */
  initialQuestion?: string;
  onInitialQuestionHandled?: () => void;
  onBack: () => void;
  onSessionExpired: () => void;
  onApplyProduct: (target: ApplyProductTarget) => void;
}

interface SelectedSource {
  source: ClauseSource;
  answerContent: string;
}

function isUnauthorized(reason: unknown): boolean {
  return reason instanceof ApiError && reason.status === 401;
}

function normalizeHistoryMessages(messages: ChatMessage[]): ChatMessage[] {
  return messages.map((message) => ({
    role: message.role,
    content: message.content,
    additionalInfo: normalizeAdditionalInfo(message.additional_info),
  }));
}

const NARROW_MEDIA_QUERY = '(max-width: 760px)';

const COMPOSER_PLACEHOLDERS = {
  wide: '描述你的保险需求，例如：30岁，有医保，预算每年3000元，想配置医疗险和重疾险',
  // 390 宽度下 textarea 只有一行高，长文案会折成三行贴到发送键上
  narrow: '说说你的需求和预算…',
};

/** 窄屏（≤760）换短占位文案：用 matchMedia 跟随视口，不额外发请求 */
function useNarrowViewport(): boolean {
  const [narrow, setNarrow] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia(NARROW_MEDIA_QUERY).matches
      : false,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return undefined;
    const query = window.matchMedia(NARROW_MEDIA_QUERY);
    const update = () => setNarrow(query.matches);
    update();
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);
  return narrow;
}

export function AdvisorPage({
  session,
  initialQuestion = '',
  onInitialQuestionHandled,
  onBack,
  onSessionExpired,
  onApplyProduct,
}: AdvisorPageProps) {
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loadingThreads, setLoadingThreads] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingInterrupt, setPendingInterrupt] = useState<PlanInterrupt | null>(null);
  const [renamingThread, setRenamingThread] = useState<ChatThread | null>(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [rejectReasonOpen, setRejectReasonOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [selectedSource, setSelectedSource] = useState<SelectedSource | null>(null);
  const [planItemStatuses, setPlanItemStatuses] = useState<Record<string, ProductPlanStatus>>({});
  const [replyStage, setReplyStage] = useState<ReplyStage | null>(null);
  const [threadsOpen, setThreadsOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const narrowViewport = useNarrowViewport();
  const initialQuestionRef = useRef(initialQuestion.trim());
  const handledRef = useRef(onInitialQuestionHandled);
  handledRef.current = onInitialQuestionHandled;

  useEffect(() => {
    if (!replyStage || replyStage.kind !== 'guard_check' || replyStage.slow) return;
    const timer = window.setTimeout(() => {
      setReplyStage((current) =>
        current && current.kind === 'guard_check' ? { ...current, slow: true } : current,
      );
    }, GUARD_CHECK_SLOW_MS);
    return () => window.clearTimeout(timer);
  }, [replyStage]);

  const planIdsKey = useMemo(
    () => collectPlanIds(messages, pendingInterrupt).join('|'),
    [messages, pendingInterrupt],
  );

  const loadMessages = useCallback(
    async (threadId: string) => {
      setLoadingMessages(true);
      setError(null);
      setReplyStage(null);
      try {
        const history = await getChatHistory(threadId);
        setMessages(normalizeHistoryMessages(history.messages));
        setPendingInterrupt(history.interrupt);
      } catch (reason) {
        if (isUnauthorized(reason)) {
          onSessionExpired();
          return;
        }
        setError(reason instanceof Error ? reason.message : '会话历史加载失败');
      } finally {
        setLoadingMessages(false);
      }
    },
    [onSessionExpired],
  );

  const openThread = useCallback(
    async (threadId: string) => {
      setActiveThreadId(threadId);
      await loadMessages(threadId);
    },
    [loadMessages],
  );

  const createThread = useCallback(async () => {
    const thread = await createChatThread();
    setThreads((current) => [thread, ...current]);
    setActiveThreadId(thread.id);
    setMessages([]);
    setPendingInterrupt(null);
    return thread;
  }, []);

  async function startNewThread() {
    setError(null);
    try {
      await createThread();
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '新建会话失败');
    }
  }

  async function renameThread() {
    if (!renamingThread) return;
    const title = renameTitle.trim();
    if (!title) return;
    setError(null);
    try {
      const updated = await renameChatThread(renamingThread.id, title);
      setThreads((current) =>
        current.map((thread) => (thread.id === updated.id ? updated : thread)),
      );
      setRenamingThread(null);
      setRenameTitle('');
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '重命名会话失败');
    }
  }

  async function deleteThread(threadId: string) {
    setError(null);
    try {
      await deleteChatThread(threadId);
      const nextThreads = threads.filter((thread) => thread.id !== threadId);
      setThreads(nextThreads);
      if (activeThreadId === threadId) {
        const nextActive = nextThreads[0];
        setActiveThreadId(nextActive?.id ?? null);
        setMessages([]);
        setPendingInterrupt(null);
        if (nextActive) await loadMessages(nextActive.id);
      }
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '删除会话失败');
    }
  }

  useEffect(() => {
    let ignore = false;
    async function loadThreads() {
      setLoadingThreads(true);
      setError(null);
      try {
        const loaded = await listChatThreads();
        if (ignore) return;
        if (initialQuestionRef.current) {
          // 从首页带问题进来：新开一条咨询，把问题预填进输入框（不自动发送，用户可再改）
          const question = initialQuestionRef.current;
          initialQuestionRef.current = '';
          const thread = await createChatThread();
          if (ignore) return;
          setThreads([thread, ...loaded]);
          setActiveThreadId(thread.id);
          setMessages([]);
          setPendingInterrupt(null);
          setInput(question);
          handledRef.current?.();
          return;
        }
        if (loaded.length === 0) {
          const thread = await createChatThread();
          if (ignore) return;
          setThreads([thread]);
          setActiveThreadId(thread.id);
          setMessages([]);
          setPendingInterrupt(null);
          return;
        }
        setThreads(loaded);
        setActiveThreadId(loaded[0].id);
        await loadMessages(loaded[0].id);
      } catch (reason) {
        if (!ignore) {
          if (isUnauthorized(reason)) {
            onSessionExpired();
            return;
          }
          setError(reason instanceof Error ? reason.message : '会话加载失败');
        }
      } finally {
        if (!ignore) setLoadingThreads(false);
      }
    }
    void loadThreads();
    return () => {
      ignore = true;
    };
  }, [loadMessages, onSessionExpired]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, sending]);

  useEffect(() => {
    const planIds = planIdsKey ? planIdsKey.split('|') : [];
    if (planIds.length === 0) {
      setPlanItemStatuses({});
      return;
    }

    let ignore = false;
    async function refreshPlanItemStatuses() {
      try {
        const plans = await Promise.all(planIds.map((planId) => getInsurancePlan(planId)));
        if (!ignore) setPlanItemStatuses(mergePlanItemStatuses(plans));
      } catch (reason) {
        if (ignore) return;
        if (isUnauthorized(reason)) {
          onSessionExpired();
        }
      }
    }

    void refreshPlanItemStatuses();
    return () => {
      ignore = true;
    };
  }, [onSessionExpired, planIdsKey]);

  async function sendMessage() {
    const content = input.trim();
    if (!content || sending) return;
    setInput('');
    setSending(true);
    setError(null);
    setPendingInterrupt(null);
    setReplyStage({ kind: 'thinking' });
    try {
      const threadId = activeThreadId ?? (await createThread()).id;
      setMessages((current) => [...current, { role: 'user', content }, { role: 'assistant', content: '' }]);
      await streamChat(threadId, { message: content }, {
        onMessage: appendAssistantChunk,
        onAdditionalInfo: appendAdditionalInfo,
        onProgress: handleProgress,
        onHandoff: handleHandoff,
        onInterrupt: (interrupt) => {
          setReplyStage(null);
          setPendingInterrupt(interrupt);
          removeEmptyAssistantMessage();
        },
      });
      setThreads((current) =>
        current.map((thread) =>
          thread.id === threadId
            ? { ...thread, title: thread.title === '保险咨询' ? content.slice(0, 20) : thread.title }
            : thread,
        ),
      );
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '消息发送失败');
      setMessages((current) => current.filter((item) => item.content !== '' || Boolean(item.handoff)));
    } finally {
      setReplyStage(null);
      setSending(false);
    }
  }

  async function submitDecision(action: 'approve' | 'reject', reason?: string) {
    if (!activeThreadId || sending) return;
    const decision =
      action === 'approve'
        ? { action: 'approve' }
        : { action: 'reject', reject_reason: reason?.trim() || '用户未填写原因' };
    setPendingInterrupt(null);
    setSending(true);
    setError(null);
    setReplyStage({ kind: 'thinking' });
    setMessages((current) => [
      ...current,
      {
        role: 'user',
        content: action === 'approve' ? '确认保存保险方案' : '取消保存保险方案',
      },
      { role: 'assistant', content: '' },
    ]);
    try {
      await streamChat(activeThreadId, { decision }, {
        onMessage: appendAssistantChunk,
        onAdditionalInfo: appendAdditionalInfo,
        onProgress: handleProgress,
        onHandoff: handleHandoff,
        onInterrupt: (interrupt) => {
          setReplyStage(null);
          setPendingInterrupt(interrupt);
          removeEmptyAssistantMessage();
        },
      });
    } catch (reason) {
      if (isUnauthorized(reason)) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '操作提交失败');
      removeEmptyAssistantMessage();
    } finally {
      setReplyStage(null);
      setSending(false);
    }
  }

  function appendAssistantChunk(chunk: string) {
    setMessages((current) => {
      const next = [...current];
      const last = next[next.length - 1];
      if (last?.role === 'assistant') {
        next[next.length - 1] = { ...last, content: last.content + chunk };
      }
      return next;
    });
  }

  function appendAdditionalInfo(raw: unknown) {
    const info = normalizeAdditionalInfo(raw);
    setMessages((current) => attachInfoToLastAssistantMessage(current, info));
  }

  function handleProgress(progress: StreamProgress) {
    if (progress.stage === 'guard_check') {
      setReplyStage((current) =>
        current && current.kind === 'guard_check' ? current : { kind: 'guard_check', slow: false },
      );
      return;
    }
    if (progress.stage === 'tool_start') {
      setReplyStage({ kind: 'tool', tool: progress.tool ?? null });
    }
  }

  function handleHandoff(handoff: StreamHandoff) {
    // 输入护栏命中：被拦截的消息不落库，用转人工卡片替换当前助手占位
    setReplyStage(null);
    setPendingInterrupt(null);
    setMessages((current) => {
      const next = [...current];
      const last = next[next.length - 1];
      const card: ChatMessage = { role: 'assistant', content: '', handoff };
      if (last?.role === 'assistant' && last.content === '' && !last.handoff) {
        next[next.length - 1] = card;
      } else {
        next.push(card);
      }
      return next;
    });
  }

  function removeEmptyAssistantMessage() {
    setMessages((current) => {
      const last = current[current.length - 1];
      if (last?.role === 'assistant' && last.content === '') {
        return current.slice(0, -1);
      }
      return current;
    });
  }

  const activeThread = threads.find((thread) => thread.id === activeThreadId) ?? null;
  const displayName = session.user.displayName || session.user.username;

  return (
    <div className="advisor-page">
      <header className="topbar">
        <Brand
          subtitle="智能顾问"
          onNavigate={(event) => {
            event.preventDefault();
            onBack();
          }}
        />
        <button
          className="thread-trigger"
          type="button"
          aria-haspopup="dialog"
          aria-expanded={threadsOpen}
          aria-label="切换咨询会话"
          title="切换咨询会话"
          onClick={() => setThreadsOpen(true)}
        >
          <HistoryOutlined />
          <span>会话{threads.length ? ` · ${threads.length}` : ''}</span>
        </button>
        <div className="topbar__right">
          <span className="topbar__user" title={displayName}>
            {displayName}
          </span>
          <button className="topbar__back" type="button" onClick={onBack}>
            <ArrowLeftOutlined /> 返回保险产品
          </button>
        </div>
      </header>

        <main className="chat-panel">
          <div className="chat-column">
            <div className="chat-head">
              <strong title={activeThread?.title}>{activeThread?.title || '新咨询'}</strong>
              <span>条款可追溯 · 回复仅供参考</span>
            </div>

            {error ? (
              <div className="notice notice--error chat-alert">
                <ExclamationCircleOutlined />
                <div>
                  <p>{error}</p>
                </div>
              </div>
            ) : null}

            <div className="chat-scroll">
              {loadingMessages ? (
                <div className="chat-loading">
                  <Spin />
                </div>
              ) : messages.length === 0 ? (
                <WelcomePanel onPick={setInput} />
              ) : (
                messages.map((message, index) => (
                  <div className={`msg msg--${message.role}`} key={`${message.role}-${index}`}>
                    {message.handoff ? (
                      <HandoffCard handoff={message.handoff} />
                    ) : message.role === 'assistant' ? (
                      <>
                        <span className="msg__avatar" aria-hidden="true">
                          保
                        </span>
                        <div className="msg__body">
                          {message.content ? (
                            <MessageContent
                              message={message}
                              streaming={sending && index === messages.length - 1}
                              onApplyProduct={onApplyProduct}
                              planItemStatuses={planItemStatuses}
                              onSourceClick={(source, answerContent) =>
                                setSelectedSource({ source, answerContent })
                              }
                            />
                          ) : (
                            <ReplyStageIndicator stage={replyStage} />
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="bubble--user">{message.content}</div>
                    )}
                  </div>
                ))
              )}

              {pendingInterrupt ? (
                <PlanInterruptCard
                  interrupt={pendingInterrupt}
                  loading={sending}
                  onApprove={() => void submitDecision('approve')}
                  onReject={() => {
                    setRejectReason('');
                    setRejectReasonOpen(true);
                  }}
                  onApplyProduct={onApplyProduct}
                  planItemStatuses={planItemStatuses}
                />
              ) : null}
              <div ref={bottomRef} />
            </div>

            <div className="composer">
              <Input.TextArea
                className="composer__input"
                variant="borderless"
                value={input}
                autoSize={{ minRows: 1, maxRows: 5 }}
                placeholder={narrowViewport ? COMPOSER_PLACEHOLDERS.narrow : COMPOSER_PLACEHOLDERS.wide}
                disabled={sending}
                onChange={(event) => setInput(event.target.value)}
                onPressEnter={(event) => {
                  if (!event.shiftKey) {
                    event.preventDefault();
                    void sendMessage();
                  }
                }}
              />
              <Button
                className="composer__send"
                type="primary"
                shape="circle"
                icon={<SendOutlined />}
                loading={sending}
                aria-label="发送"
                title="发送"
                onClick={() => void sendMessage()}
              />
            </div>
            <div className="composer-hint">
              <span>Enter 发送 · Shift + Enter 换行</span>
              <span>回复由 AI 生成，仅供参考，以保险合同条款为准</span>
            </div>
          </div>
        </main>

      <Drawer
        rootClassName="app-drawer thread-drawer"
        title="咨询记录"
        placement="left"
        width={340}
        open={threadsOpen}
        onClose={() => setThreadsOpen(false)}
        destroyOnHidden
      >
        <ThreadRail
          threads={threads}
          activeThreadId={activeThreadId}
          loading={loadingThreads}
          onNew={() => {
            setThreadsOpen(false);
            void startNewThread();
          }}
          onOpen={(threadId) => {
            setThreadsOpen(false);
            void openThread(threadId);
          }}
          onRename={(thread) => {
            setRenamingThread(thread);
            setRenameTitle(thread.title);
          }}
          onDelete={(threadId) => void deleteThread(threadId)}
        />
      </Drawer>

      <Modal
        open={renamingThread !== null}
        title="重命名会话"
        okText="保存"
        cancelText="取消"
        onOk={() => void renameThread()}
        onCancel={() => {
          setRenamingThread(null);
          setRenameTitle('');
        }}
      >
        <Input
          value={renameTitle}
          maxLength={80}
          placeholder="请输入会话名称"
          onChange={(event) => setRenameTitle(event.target.value)}
          onPressEnter={() => void renameThread()}
        />
      </Modal>

      <Modal
        open={rejectReasonOpen}
        title="取消保存方案"
        okText="提交"
        cancelText="返回"
        okButtonProps={{ disabled: !rejectReason.trim() }}
        onOk={() => {
          setRejectReasonOpen(false);
          void submitDecision('reject', rejectReason);
        }}
        onCancel={() => setRejectReasonOpen(false)}
      >
        <Input.TextArea
          value={rejectReason}
          autoSize={{ minRows: 3, maxRows: 5 }}
          maxLength={200}
          showCount
          placeholder="请填写取消原因，例如：费用太高了，我想换一个预算更低的方案"
          onChange={(event) => setRejectReason(event.target.value)}
        />
      </Modal>

      <ClauseSourceDrawer
        source={selectedSource?.source ?? null}
        answerContent={selectedSource?.answerContent ?? ''}
        onClose={() => setSelectedSource(null)}
      />
    </div>
  );
}
