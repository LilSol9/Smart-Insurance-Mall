import { CheckCircleFilled, RightOutlined, TeamOutlined } from '@ant-design/icons';
import { useState } from 'react';

import { CATEGORY_LABELS } from '../categoryLabels';
import { formatPremium } from '../format';
import type { Product } from '../types';

interface ProductRowProps {
  product: Product;
  index: number;
  onView: (product: Product) => void;
}

/** 首页横向产品长卡：左图 280 · 中信息 · 右价格 224 */
export function ProductRow({ product, index, onView }: ProductRowProps) {
  const [imageFailed, setImageFailed] = useState(false);
  const categoryLabel = CATEGORY_LABELS[product.category] ?? '保险产品';

  return (
    <article
      className="product-row"
      data-testid={`product-row-${product.id}`}
      role="button"
      tabIndex={0}
      aria-label={`查看 ${product.name} 条款`}
      onClick={() => onView(product)}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          onView(product);
        }
      }}
    >
      <div className="product-row__media">
        {!imageFailed && product.image_url ? (
          <img
            src={product.image_url}
            alt=""
            loading="lazy"
            referrerPolicy="no-referrer"
            onError={() => setImageFailed(true)}
          />
        ) : (
          <span>{categoryLabel}</span>
        )}
        <span className="product-row__tag">{categoryLabel}</span>
      </div>

      <div className="product-row__info">
        <div className="product-row__head">
          <h3 title={product.name}>{product.name}</h3>
          <span className="product-row__insurer">{product.insurer}</span>
        </div>
        <p className="product-row__desc">{product.description}</p>
        {product.highlights.length ? (
          <ul className="product-row__highlights">
            {product.highlights.slice(0, 2).map((highlight) => (
              <li key={highlight}>
                <CheckCircleFilled />
                <span>{highlight}</span>
              </li>
            ))}
          </ul>
        ) : null}
        <p className="product-row__audience">
          <TeamOutlined />
          <span>适合人群：{product.target_group}</span>
        </p>
      </div>

      <div className="product-row__price">
        <span className="product-row__price-label">保费参考</span>
        <div className="product-row__price-line">
          <span className="price num">
            <span className="num__cur">¥</span>
            {formatPremium(product.min_premium)}
          </span>
          <span className="price__suffix">
            起<em>/年</em>
          </span>
        </div>
        <button
          type="button"
          className="btn btn--outline-gold"
          onClick={(event) => {
            event.stopPropagation();
            onView(product);
          }}
        >
          查看详情 <RightOutlined />
        </button>
      </div>
    </article>
  );
}
