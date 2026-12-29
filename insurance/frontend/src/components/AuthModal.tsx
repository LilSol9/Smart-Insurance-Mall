import { LockOutlined, MailOutlined, SafetyCertificateOutlined, UserOutlined } from '@ant-design/icons';
import { Form, Input, Modal, Segmented } from 'antd';
import { useEffect, useState } from 'react';

import { ApiError, loginAccount, registerAccount } from '../api';
import type { AuthSession } from '../types';

interface AuthModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: (session: AuthSession) => void;
  /** 由会话过期触发的登录提示（例如「登录已过期，请重新登录」） */
  notice?: string | null;
}

type AuthMode = 'login' | 'register';

interface AuthFormValues {
  username: string;
  email?: string;
  password: string;
  confirm?: string;
}

// 关闭弹窗后再次打开，保留上次填写的用户名
let rememberedUsername = '';

export function AuthModal({ open, onCancel, onSuccess, notice }: AuthModalProps) {
  const [form] = Form.useForm<AuthFormValues>();
  const [mode, setMode] = useState<AuthMode>('login');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [lockSeconds, setLockSeconds] = useState(0);
  const locked = lockSeconds > 0;

  useEffect(() => {
    if (!open) return;
    // 重新打开时清掉上一次的错误，只保留用户名
    setFormError(null);
    form.resetFields();
    form.setFieldsValue({ username: rememberedUsername });
  }, [open, form]);

  useEffect(() => {
    if (lockSeconds <= 0) return;
    const timer = window.setInterval(() => {
      setLockSeconds((seconds) => (seconds <= 1 ? 0 : seconds - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [lockSeconds > 0]); // eslint-disable-line react-hooks/exhaustive-deps

  function switchMode(next: AuthMode) {
    if (submitting || next === mode) return;
    const username = String(form.getFieldValue('username') ?? rememberedUsername);
    setMode(next);
    setFormError(null);
    form.resetFields();
    form.setFieldsValue({ username });
  }

  function applyError(reason: unknown, currentMode: AuthMode) {
    if (!(reason instanceof ApiError)) {
      setFormError('网络异常，请稍后重试');
      return;
    }
    if (reason.status === 429 || reason.code === 'RATE_LIMITED') {
      // 限流是独立状态：按钮倒计时，不清空用户名，不复用"密码错误"样式
      setLockSeconds(reason.retryAfterSeconds ?? 60);
      setFormError(null);
      return;
    }
    if (reason.code === 'USER_EXISTS') {
      form.setFields([{ name: 'username', errors: ['这个用户名已被注册'] }]);
      form.getFieldInstance('username')?.focus?.();
      return;
    }
    if (reason.code === 'INVALID_CREDENTIALS' && currentMode === 'login') {
      form.setFields([{ name: 'password', errors: ['用户名或密码不正确'] }]);
      form.setFieldsValue({ password: '' });
      form.getFieldInstance('password')?.focus?.();
      return;
    }
    setFormError(reason.message || '提交失败，请稍后重试');
  }

  async function submit(values: AuthFormValues) {
    if (submitting || locked) return;
    setSubmitting(true);
    setFormError(null);
    const username = values.username.trim();
    rememberedUsername = username;
    try {
      const session =
        mode === 'login'
          ? await loginAccount({ username, password: values.password })
          : await registerAccount({
              username,
              email: (values.email ?? '').trim(),
              password: values.password,
            });
      if (mode === 'login') form.setFieldsValue({ password: '' });
      onSuccess(session);
    } catch (reason) {
      applyError(reason, mode);
    } finally {
      setSubmitting(false);
    }
  }

  const submitLabel = locked
    ? `请 ${lockSeconds} 秒后再试`
    : submitting
      ? '提交中…'
      : mode === 'login'
        ? '登录'
        : '注册并登录';

  return (
    <Modal
      open={open}
      title={null}
      footer={null}
      width={420}
      onCancel={onCancel}
      maskClosable={!submitting}
      destroyOnHidden
      centered
      className="auth-modal"
    >
      <div className="auth-modal__header">
        <div className="auth-modal__brand">
          <span className="brand__mark">
            <SafetyCertificateOutlined />
          </span>
          <span>ANXINBAO</span>
        </div>
        <h2>欢迎来到保险商城</h2>
        <p>登录后可使用智能顾问服务</p>
      </div>

      {notice && !locked ? <div className="auth-modal__notice">{notice}</div> : null}

      <Segmented<AuthMode>
        block
        value={mode}
        disabled={submitting}
        options={[
          { label: '登录', value: 'login' },
          { label: '注册', value: 'register' },
        ]}
        onChange={switchMode}
      />

      <Form<AuthFormValues>
        form={form}
        layout="vertical"
        initialValues={{ username: rememberedUsername }}
        onFinish={submit}
        requiredMark={false}
        disabled={submitting}
        onValuesChange={(changed) => {
          if (typeof changed.username === 'string') rememberedUsername = changed.username;
        }}
      >
        <Form.Item
          label="用户名"
          name="username"
          rules={[
            { required: true, message: mode === 'login' ? '请输入用户名或邮箱' : '请输入用户名' },
            { max: 80, message: '用户名不能超过 80 个字符' },
          ]}
        >
          <Input
            prefix={<UserOutlined />}
            size="large"
            autoComplete="username"
            autoFocus
          />
        </Form.Item>

        {mode === 'register' ? (
          <Form.Item
            label="邮箱"
            name="email"
            rules={[
              { required: true, message: '请输入邮箱' },
              { pattern: /^[^@\s]+@[^@\s]+$/, message: '邮箱格式不正确' },
            ]}
          >
            <Input prefix={<MailOutlined />} size="large" autoComplete="email" />
          </Form.Item>
        ) : null}

        <Form.Item
          label="密码"
          name="password"
          rules={[
            { required: true, message: '请输入密码' },
            ...(mode === 'register'
              ? [
                  { min: 6, message: '密码至少需要 6 位' },
                  { max: 128, message: '密码不能超过 128 位' },
                ]
              : []),
          ]}
        >
          <Input.Password
            prefix={<LockOutlined />}
            size="large"
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          />
        </Form.Item>

        {mode === 'register' ? (
          <Form.Item
            label="确认密码"
            name="confirm"
            dependencies={['password']}
            rules={[
              { required: true, message: '请再次输入密码' },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue('password') === value) return Promise.resolve();
                  return Promise.reject(new Error('两次输入的密码不一致'));
                },
              }),
            ]}
          >
            <Input.Password
              prefix={<LockOutlined />}
              size="large"
              autoComplete="new-password"
            />
          </Form.Item>
        ) : null}

        {formError ? <div className="auth-modal__error">{formError}</div> : null}

        <button className="auth-submit" type="submit" disabled={submitting || locked}>
          {submitLabel}
        </button>

        {locked ? (
          <div className="auth-modal__lock-hint">尝试次数过多，请稍后再试</div>
        ) : null}
      </Form>
    </Modal>
  );
}
