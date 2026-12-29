import {
  ArrowLeftOutlined,
  CheckCircleOutlined,
  CheckOutlined,
  ExclamationCircleOutlined,
  InfoCircleOutlined,
  PayCircleOutlined,
} from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';

import { ApiError, markPlanItemInsured } from '../api';
import { Brand } from '../components/Brand';
import type { AuthSession } from '../types';

interface ApplicationPageProps {
  session: AuthSession;
  onBack: () => void;
  onSessionExpired: () => void;
}

const APPLICATION_STEPS = [
  { title: '保费试算' },
  { title: '客户告知' },
  { title: '健康告知' },
  { title: '保单信息' },
  { title: '确认支付' },
];

export function ApplicationPage({ session, onBack, onSessionExpired }: ApplicationPageProps) {
  const params = new URLSearchParams(window.location.search);
  const productId = params.get('product_id');
  const planId = params.get('plan_id');
  const itemId = params.get('item_id');
  const [currentStep, setCurrentStep] = useState(0);
  const [paying, setPaying] = useState(false);
  const [paid, setPaid] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const displayName = session.user.displayName || session.user.username;

  async function pay() {
    if (!planId || !itemId || paying || paid) return;
    setPaying(true);
    setError(null);
    try {
      await markPlanItemInsured(planId, itemId);
      setPaid(true);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        onSessionExpired();
        return;
      }
      setError(reason instanceof Error ? reason.message : '支付失败，请稍后重试');
    } finally {
      setPaying(false);
    }
  }

  const isLastStep = currentStep === APPLICATION_STEPS.length - 1;

  return (
    <div className="apply-page">
      <header className="topbar">
        <Brand
          subtitle="投保流程"
          onNavigate={(event) => {
            event.preventDefault();
            onBack();
          }}
        />
        <div className="topbar__right">
          <span className="topbar__user" title={displayName}>
            {displayName}
          </span>
          <button className="topbar__back" type="button" onClick={onBack}>
            <ArrowLeftOutlined /> 返回顾问
          </button>
        </div>
      </header>

      <main className="apply-main">
        <section className="apply-card">
          <div className="apply-card__head">
            <span className="eyebrow">投保申请</span>
            <h1 className="apply-title">
              {productId ? `产品 ID：${productId}` : '未选择产品'}
            </h1>
            <p className="apply-sub">投保以页面流程为主，顾问负责解释条款、填写项和注意事项。</p>
          </div>

          <ol className="apply-steps" aria-label="投保步骤">
            {APPLICATION_STEPS.map((step, index) => {
              const done = paid || index < currentStep;
              const current = !paid && index === currentStep;
              const className = done
                ? 'apply-step is-done'
                : current
                  ? 'apply-step is-current'
                  : 'apply-step';
              return (
                <li className={className} key={step.title} aria-current={current ? 'step' : undefined}>
                  <span className="apply-step__dot">{done ? <CheckOutlined /> : index + 1}</span>
                  <span className="apply-step__label">{step.title}</span>
                </li>
              );
            })}
          </ol>

          {error ? (
            <div className="notice notice--error">
              <ExclamationCircleOutlined />
              <div>
                <p>{error}</p>
              </div>
            </div>
          ) : null}

          {paid ? (
            <div className="apply-success">
              <span className="apply-success__icon">
                <CheckCircleOutlined />
              </span>
              <h2>投保成功</h2>
              <p>保单状态已更新为投保成功，后续可以在理赔演示中查询到这份保单。</p>
            </div>
          ) : (
            <div className="apply-body">
              <h2>{APPLICATION_STEPS[currentStep].title}</h2>
              <p>演示版本暂不填写本步骤内容，点击按钮直接进入下一步。</p>
              {!planId || !itemId ? (
                <div className="notice notice--warning">
                  <InfoCircleOutlined />
                  <div>
                    <strong>缺少方案项信息</strong>
                    <p>
                      当前入口没有携带 plan_id 或 item_id，无法在支付后更新投保状态。请从保险方案产品卡片进入投保流程。
                    </p>
                  </div>
                </div>
              ) : null}
              <div className="apply-actions">
                {currentStep > 0 ? (
                  <Button onClick={() => setCurrentStep((step) => step - 1)}>上一步</Button>
                ) : null}
                {isLastStep ? (
                  <Button
                    type="primary"
                    icon={<PayCircleOutlined />}
                    loading={paying}
                    disabled={!planId || !itemId}
                    onClick={() => void pay()}
                  >
                    支付
                  </Button>
                ) : (
                  <Button type="primary" onClick={() => setCurrentStep((step) => step + 1)}>
                    下一步
                  </Button>
                )}
              </div>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
