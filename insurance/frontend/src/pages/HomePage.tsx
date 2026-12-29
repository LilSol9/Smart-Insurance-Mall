import {
  CustomerServiceOutlined,
  ExclamationCircleOutlined,
  LoginOutlined,
  LogoutOutlined,
  RightOutlined,
  SendOutlined,
} from '@ant-design/icons';
import { useEffect, useState } from 'react';

import { listProducts } from '../api';
import { AuthModal } from '../components/AuthModal';
import { Brand } from '../components/Brand';
import { ProductDrawer } from '../components/ProductDrawer';
import { ProductRow } from '../components/ProductRow';
import type { AuthSession, InsuranceCategory, Product } from '../types';

type CategoryFilter = InsuranceCategory | 'all';

const CATEGORY_OPTIONS: Array<{ label: string; value: CategoryFilter }> = [
  { label: '全部', value: 'all' },
  { label: '重疾险', value: 'critical_illness' },
  { label: '医疗险', value: 'medical' },
  { label: '寿险', value: 'life' },
  { label: '意外险', value: 'accident' },
];

const QUICK_QUESTIONS = [
  '30岁，有医保，预算每年3000元，想配置医疗险和重疾险',
  '想给刚出生的宝宝买重疾险，预算每年2000元左右',
  '帮我查一下我现在的保单和保障情况',
];

const SERVICE_STEPS = [
  { no: '01', title: '说出你的需求', desc: '年龄、职业、预算，一句话告诉顾问，不必先懂保险术语。' },
  { no: '02', title: '顾问梳理方案', desc: '按预算逐条对比保障责任与免责，条款原文引用可查。' },
  { no: '03', title: '在线完成投保', desc: '选定方案后进入投保流程，保单状态随时可以查询。' },
];

interface HomePageProps {
  session: AuthSession | null;
  initialAuthOpen?: boolean;
  /** 会话过期等场景下，登录框顶部的提示文案 */
  authNotice?: string | null;
  onAuthNoticeDismiss?: () => void;
  onAuthenticated: (session: AuthSession) => void;
  onLogout: () => void;
  /** question：首页 hero 里填的问题，登录后带到顾问页预填 */
  onConsult: (question?: string) => void;
}

export function HomePage({
  session,
  initialAuthOpen = false,
  authNotice = null,
  onAuthNoticeDismiss,
  onAuthenticated,
  onLogout,
  onConsult,
}: HomePageProps) {
  const [category, setCategory] = useState<CategoryFilter>('all');
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authOpen, setAuthOpen] = useState(initialAuthOpen);
  const [consultAfterLogin, setConsultAfterLogin] = useState(initialAuthOpen);
  const [question, setQuestion] = useState('');
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [counts, setCounts] = useState<Record<string, number>>({});

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    listProducts(category, controller.signal)
      .then(setProducts)
      .catch((reason) => {
        if (reason instanceof DOMException && reason.name === 'AbortError') return;
        setError(reason instanceof Error ? reason.message : '产品加载失败');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [category, reloadKey]);

  // 目录栏分类计数：单独拉一次全量，按 category 汇总
  useEffect(() => {
    const controller = new AbortController();
    listProducts('all', controller.signal)
      .then((all) => {
        const next: Record<string, number> = { all: all.length };
        all.forEach((item) => {
          next[item.category] = (next[item.category] ?? 0) + 1;
        });
        setCounts(next);
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [reloadKey]);

  function openAuth(continueToAdvisor = false) {
    setConsultAfterLogin(continueToAdvisor);
    setAuthOpen(true);
  }

  useEffect(() => {
    if (initialAuthOpen) setAuthOpen(true);
  }, [initialAuthOpen]);

  /** 问顾问：已登录直接进顾问页并预填问题，未登录先弹登录框，登录成功后继续 */
  function consult(preset?: string) {
    const text = (preset ?? question).trim();
    if (session) {
      onConsult(text);
      return;
    }
    openAuth(true);
  }

  function authenticated(nextSession: AuthSession) {
    onAuthenticated(nextSession);
    setAuthOpen(false);
    if (consultAfterLogin) onConsult(question.trim());
    setConsultAfterLogin(false);
  }

  function consultProduct() {
    setSelectedProduct(null);
    consult();
  }

  const totalCount = counts.all ?? (category === 'all' && !loading ? products.length : null);

  return (
    <div className="home-shell">
      <aside className="dir-rail">
        <Brand
          subtitle="保险优选 · 条款目录"
          onNavigate={(event) => {
            event.preventDefault();
            setCategory('all');
          }}
        />

        <nav className="dir-rail__nav" aria-label="按保险类型筛选">
          <span className="dir-rail__label">产品目录</span>
          {CATEGORY_OPTIONS.map((option) => {
            const active = option.value === category;
            const count = counts[option.value];
            return (
              <button
                key={option.value}
                type="button"
                className={active ? 'dir-item is-active' : 'dir-item'}
                aria-pressed={active}
                onClick={() => setCategory(option.value)}
              >
                <span className="dir-item__name">{option.label}</span>
                <span className="dir-item__count">{count === undefined ? '·' : count}</span>
              </button>
            );
          })}
        </nav>

        <div className="dir-rail__foot">
          <button className="rail-consult" type="button" onClick={() => consult()}>
            <CustomerServiceOutlined />
            <span>
              <strong>让顾问帮我选</strong>
              <small>按预算和需求出方案</small>
            </span>
          </button>
        </div>
      </aside>

      <main className="home-main">
        <div className="home-topbar">
          <span className="home-topbar__count">
            在售 <b>{totalCount ?? '—'}</b> 款 · 逐条比条款
          </span>
          <div className="home-top__actions">
            {session ? (
              <>
                <span className="user-chip" title={session.user.displayName || session.user.username}>
                  {session.user.displayName || session.user.username}
                </span>
                <button className="top-link" type="button" onClick={onLogout}>
                  <LogoutOutlined /> 退出
                </button>
              </>
            ) : (
              <button className="top-link top-link--gold" type="button" onClick={() => openAuth()}>
                <LoginOutlined /> 登录
              </button>
            )}
          </div>
        </div>

        <section className="home-hero" aria-label="向智能顾问提问">
          <div className="home-hero__copy">
            <span className="eyebrow">顾问优先 · 条款可追溯</span>
            <h1>
              先问一句，<br />
              再选保险。
            </h1>
            <p>
              告诉顾问你的年龄、职业和预算，几十秒梳理出适合的保障组合；每一条结论都能追溯到条款原文。
            </p>
          </div>

          <form
            className="ask-box"
            aria-label="向顾问提问"
            onSubmit={(event) => {
              event.preventDefault();
              consult();
            }}
          >
            <label className="ask-box__label" htmlFor="ask-input">
              向智能顾问提问
            </label>
            <div className="ask-box__row" data-testid="hero-ask">
              <input
                id="ask-input"
                className="ask-box__input"
                data-testid="hero-ask-input"
                value={question}
                maxLength={200}
                aria-label="描述你的保险需求"
                placeholder="例如：30岁，有医保，预算3000元"
                onChange={(event) => setQuestion(event.target.value)}
              />
              <button className="ask-box__submit" data-testid="hero-ask-submit" type="submit">
                问顾问 <SendOutlined />
              </button>
            </div>
            <div className="ask-box__chips">
              {QUICK_QUESTIONS.map((text, index) => (
                <button
                  key={text}
                  type="button"
                  title={text}
                  onClick={() => setQuestion(text)}
                >
                  {index === 0 ? '30岁 · 预算3000怎么配' : index === 1 ? '给宝宝买重疾险' : '查一下我的保单'}
                  <RightOutlined />
                </button>
              ))}
            </div>
          </form>
        </section>

        <section className="product-list" id="products" aria-label="保险产品列表">
          {error ? (
            <div className="notice notice--error" style={{ marginTop: 16 }}>
              <ExclamationCircleOutlined />
              <div>
                <strong>产品加载失败</strong>
                <p>{error}</p>
                <p>
                  <button
                    className="top-link"
                    type="button"
                    style={{ marginTop: 8 }}
                    onClick={() => setReloadKey((value) => value + 1)}
                  >
                    重新加载
                  </button>
                </p>
              </div>
            </div>
          ) : null}

          {loading ? (
            <div aria-label="产品加载中">
              {Array.from({ length: 4 }, (_, index) => (
                <div className="product-skeleton-row" key={index}>
                  <span className="product-skeleton-row__thumb" />
                  <div className="product-skeleton-row__lines">
                    <span className="product-skeleton-row__block" style={{ width: '52%' }} />
                    <span className="product-skeleton-row__block" style={{ width: '34%' }} />
                  </div>
                  <span className="product-skeleton-row__block" style={{ width: 96 }} />
                </div>
              ))}
            </div>
          ) : products.length ? (
            <div>
              {products.map((product, index) => (
                <ProductRow key={product.id} product={product} index={index} onView={setSelectedProduct} />
              ))}
            </div>
          ) : !error ? (
            <div className="empty-state">
              <ExclamationCircleOutlined />
              <span>该类型暂时没有可展示的产品</span>
            </div>
          ) : null}
        </section>

        <section className="service-band" id="service" aria-label="三步服务">
          {SERVICE_STEPS.map((step) => (
            <div className="service-step" key={step.no}>
              <span className="service-step__no">{step.no}</span>
              <div>
                <h3>{step.title}</h3>
                <p>{step.desc}</p>
              </div>
            </div>
          ))}
        </section>

        <footer className="site-footer">
          保险产品信息仅供参考，具体保障责任以保险合同和实际投保页面为准。
        </footer>
      </main>

      <ProductDrawer
        product={selectedProduct}
        onClose={() => setSelectedProduct(null)}
        onConsult={consultProduct}
      />

      <AuthModal
        open={authOpen}
        notice={authNotice}
        onCancel={() => {
          setAuthOpen(false);
          setConsultAfterLogin(false);
          onAuthNoticeDismiss?.();
        }}
        onSuccess={authenticated}
      />
    </div>
  );
}
