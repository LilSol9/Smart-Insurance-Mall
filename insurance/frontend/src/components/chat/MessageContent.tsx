import { FilePdfOutlined, ShoppingCartOutlined } from '@ant-design/icons';
import { Button } from 'antd';
import { useState } from 'react';

import { formatCategoryLabel } from '../../categoryLabels';
import type {
  AdditionalInfo,
  AdditionalPolicy,
  AdditionalProduct,
  ChatMessage,
  ClauseSource,
} from '../../types';
import { MarkdownMessage } from '../MarkdownMessage';
import { sourceReferenceLabel } from './ClauseSourceDrawer';
import {
  PRODUCT_STATUS_LABELS,
  escapeRegExp,
  formatMoney,
  formatPolicyStatus,
  hasOwn,
  policyPeriod,
  productIdOf,
  productPlanStatus,
  textOf,
} from './planUtils';
import type { ApplyProductTarget, ProductPlanStatus } from './planUtils';

interface MessageContentProps {
  message: ChatMessage;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
  onSourceClick: (source: ClauseSource, answerContent: string) => void;
  /** 这条回复还在流式接收中：正文可能已经到了，但 additional_info（引用来源）还没到 */
  streaming?: boolean;
}

export function MessageContent({
  message,
  onApplyProduct,
  planItemStatuses,
  onSourceClick,
  streaming = false,
}: MessageContentProps) {
  const sources = extractClauseSources(message.additionalInfo);
  const sourceRefs = buildSourceRefs(message.content, sources);
  const sourceById = new Map(sources.map((source) => [source.source_id, source]));
  // 正文里已经出现 [ref-xxx] 但引用数据还没到：先占位，避免"先看到裸标记、再突然冒出一排卡片"的跳动
  const pendingRefs = sources.length ? [] : extractPendingRefs(message.content);
  const showSourceSkeleton = streaming && pendingRefs.length > 0;
  // 引用数据未到时，把 [ref-xxx] 也交给 MarkdownMessage 识别成"待加载"小占位（先不显示裸标记）
  const inlineSourceRefs = [
    ...sourceRefs.map((item) => ({ sourceId: item.source.source_id, number: item.number })),
    ...(showSourceSkeleton
      ? pendingRefs.map((sourceId, index) => ({ sourceId, number: index + 1, pending: true }))
      : []),
  ];
  return (
    <>
      <MarkdownMessage
        content={message.content}
        sourceRefs={inlineSourceRefs}
        onSourceClick={(sourceId) => {
          const source = sourceById.get(sourceId);
          if (source) onSourceClick(source, message.content);
        }}
      />
      {sourceRefs.length ? (
        <div className="source-list">
          <strong className="source-list__label">引用来源</strong>
          {sourceRefs.map((item) => (
            <button
              key={item.source.source_id}
              className="source-card"
              type="button"
              onClick={() => onSourceClick(item.source, message.content)}
            >
              <span className="source-card__no">[{item.number}]</span>
              <FilePdfOutlined className="source-card__icon" />
              <span className="source-card__text">{sourceReferenceLabel(item.source)}</span>
            </button>
          ))}
        </div>
      ) : showSourceSkeleton ? (
        <div className="source-list source-list--loading" aria-label="引用来源加载中" aria-busy="true">
          <strong className="source-list__label">引用来源</strong>
          {pendingRefs.map((sourceId) => (
            <div className="source-card source-card--skeleton" key={sourceId} aria-hidden="true">
              <span className="source-skeleton__no" />
              <span className="source-skeleton__icon" />
              <span className="source-skeleton__text" />
            </div>
          ))}
        </div>
      ) : null}
      <ProductInfoPanel
        info={message.additionalInfo}
        onApplyProduct={onApplyProduct}
        planItemStatuses={planItemStatuses}
      />
      <PolicyInfoPanel info={message.additionalInfo} />
    </>
  );
}

function extractClauseSources(info: AdditionalInfo[] | undefined): ClauseSource[] {
  return (info ?? [])
    .filter((item): item is Extract<AdditionalInfo, { type: 'clause_sources' }> =>
      item.type === 'clause_sources',
    )
    .flatMap((item) => item.sources);
}

function buildSourceRefs(content: string, sources: ClauseSource[]) {
  return sources
    .map((source) => {
      const index = findSourceIndex(content, source.source_id);
      return index >= 0 ? { source, index } : null;
    })
    .filter((item): item is { source: ClauseSource; index: number } => item !== null)
    .sort((left, right) => left.index - right.index)
    .map((item, index) => ({ ...item, number: index + 1 }));
}

function findSourceIndex(content: string, sourceId: string): number {
  return content.indexOf(sourceId);
}

/** 正文里出现的 [ref-xxx] 标记（按出现顺序去重）；引用数据未到时用它决定占位卡片数量 */
function extractPendingRefs(content: string): string[] {
  const seen: string[] = [];
  for (const match of content.matchAll(/ref-[A-Za-z0-9_-]+/g)) {
    if (!seen.includes(match[0])) seen.push(match[0]);
  }
  return seen;
}

function ProductInfoPanel({
  info,
  onApplyProduct,
  planItemStatuses,
}: {
  info: AdditionalInfo[] | undefined;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
}) {
  const groups = (info ?? []).filter((item): item is Extract<AdditionalInfo, { type: 'products' }> =>
    item.type === 'products',
  );
  if (groups.length === 0) return null;
  return (
    <div className="additional-products">
      {groups.map((group, groupIndex) => (
        <section key={`${group.title}-${groupIndex}`}>
          <h4>{group.title}</h4>
          <div className="additional-product-grid">
            {group.products.map((product, index) => (
              <ProductInfoCard
                product={product}
                key={textOf(product.product_id ?? product.id ?? index)}
                onApplyProduct={onApplyProduct}
                planItemStatuses={planItemStatuses}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function ProductInfoCard({
  product,
  onApplyProduct,
  planItemStatuses,
}: {
  product: AdditionalProduct;
  onApplyProduct: (target: ApplyProductTarget) => void;
  planItemStatuses: Record<string, ProductPlanStatus>;
}) {
  const name = textOf(product.name ?? product.product_name ?? '保险产品');
  const premium = product.annual_premium_budget ?? product.min_premium;
  const reason = product.recommendation_reason ?? product.reason;
  const status = productPlanStatus(product.status);
  const productId = productIdOf(product);
  const planId = textOf(product.plan_id).trim() || null;
  const itemId = textOf(product.id).trim() || null;
  const showApplyStatus = hasOwn(product, 'status') && hasOwn(product, 'plan_id') && status !== null;
  const displayStatus = showApplyStatus
    ? itemId
      ? planItemStatuses[itemId] ?? status
      : status
    : null;
  return (
    <article className="additional-product-card">
      <ProductInfoImage imageUrl={product.image_url} name={name} category={product.category} />
      <div className="additional-product-card__body">
        <div className="additional-product-card__title">
          <strong>{name}</strong>
          {product.category ? <span>{formatCategoryLabel(product.category)}</span> : null}
        </div>
        {product.description ? <p>{textOf(product.description)}</p> : null}
        {reason ? <p className="additional-product-card__reason">{textOf(reason)}</p> : null}
        {Array.isArray(product.highlights) && product.highlights.length ? (
          <ul>
            {product.highlights.slice(0, 3).map((highlight) => (
              <li key={highlight}>{highlight}</li>
            ))}
          </ul>
        ) : null}
        {premium ? <small>预算参考：¥{textOf(premium)} / 年</small> : null}
        {displayStatus ? (
          <ProductStatusAction
            productId={productId}
            planId={planId}
            itemId={itemId}
            status={displayStatus}
            onApplyProduct={onApplyProduct}
          />
        ) : null}
      </div>
    </article>
  );
}

function ProductInfoImage({
  imageUrl,
  name,
  category,
}: {
  imageUrl?: string | null;
  name: string;
  category?: string;
}) {
  const [imageFailed, setImageFailed] = useState(false);
  const fallback = category ? formatCategoryLabel(category) : name.slice(0, 4);
  return (
    <div className="additional-product-card__image">
      {imageUrl && !imageFailed ? (
        <img
          src={imageUrl}
          alt={name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setImageFailed(true)}
        />
      ) : (
        <span>{fallback}</span>
      )}
    </div>
  );
}

function PolicyInfoPanel({ info }: { info: AdditionalInfo[] | undefined }) {
  const groups = (info ?? []).filter((item): item is Extract<AdditionalInfo, { type: 'policies' }> =>
    item.type === 'policies',
  );
  if (groups.length === 0) return null;
  return (
    <div className="additional-policies">
      {groups.map((group, groupIndex) => (
        <section key={`${group.title}-${groupIndex}`}>
          <h4>{group.title}</h4>
          <div className="policy-card-grid">
            {group.policies.map((policy, index) => (
              <PolicyInfoCard
                policy={policy}
                key={textOf(policy.id ?? policy.policy_number ?? index)}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function PolicyInfoCard({ policy }: { policy: AdditionalPolicy }) {
  const productName = textOf(
    policy.product?.name ?? policy.policy_snapshot?.product_name ?? '保险产品',
  );
  const category = textOf(policy.product?.category ?? policy.policy_snapshot?.category);
  const coverageAmount =
    policy.coverage_amount ??
    policy.coverage_snapshot?.coverage_amount ??
    policy.coverage_snapshot?.annual_limit;
  return (
    <article className="policy-card">
      <div className="policy-card__top">
        <div>
          <strong>{productName}</strong>
          {policy.policy_number ? <span>{textOf(policy.policy_number)}</span> : null}
        </div>
        <em className={`policy-status policy-status--${textOf(policy.status || 'active')}`}>
          {formatPolicyStatus(policy.status)}
        </em>
      </div>
      <dl>
        {category ? <PolicyField label="险种" value={formatCategoryLabel(category)} /> : null}
        <PolicyField label="被保人" value={textOf(policy.insured_name || '未提供')} />
        {policy.insured_phone ? (
          <PolicyField label="联系电话" value={textOf(policy.insured_phone)} />
        ) : null}
        <PolicyField label="保障期间" value={policyPeriod(policy)} />
        {coverageAmount ? (
          <PolicyField label="保额/限额" value={`¥${formatMoney(coverageAmount)}`} />
        ) : null}
        {policy.premium_amount ? (
          <PolicyField label="保费" value={`¥${formatMoney(policy.premium_amount)} / 年`} />
        ) : null}
      </dl>
    </article>
  );
}

function PolicyField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function ProductStatusAction({
  productId,
  planId,
  itemId,
  status,
  onApplyProduct,
}: {
  productId: string | null;
  planId: string | null;
  itemId: string | null;
  status: ProductPlanStatus;
  onApplyProduct: (target: ApplyProductTarget) => void;
}) {
  const canApply = status !== 'insured' && productId !== null && planId !== null && itemId !== null;
  return (
    <div className="product-status-row">
      <span className={`product-status product-status--${status}`}>
        {PRODUCT_STATUS_LABELS[status]}
      </span>
      {status === 'insured' ? (
        <span className="product-status-note">已完成投保</span>
      ) : (
        <Button
          size="small"
          type={status === 'uninsured' ? 'primary' : 'default'}
          icon={<ShoppingCartOutlined />}
          disabled={!canApply}
          onClick={() => {
            if (productId && planId && itemId) onApplyProduct({ productId, planId, itemId });
          }}
        >
          {status === 'uninsured' ? '去投保' : '继续投保'}
        </Button>
      )}
    </div>
  );
}
