import { CheckCircleOutlined, CustomerServiceOutlined } from '@ant-design/icons';
import { Button, Drawer } from 'antd';

import { CATEGORY_LABELS } from '../categoryLabels';
import { formatPremium } from '../format';
import type { Product } from '../types';

interface ProductDrawerProps {
  product: Product | null;
  onClose: () => void;
  onConsult: (product: Product) => void;
}

/** 产品条款详情：右侧抽屉（全站唯一带阴影的层之一） */
export function ProductDrawer({ product, onClose, onConsult }: ProductDrawerProps) {
  const categoryLabel = product ? CATEGORY_LABELS[product.category] ?? '保险产品' : '';

  return (
    <Drawer
      open={product !== null}
      title="产品条款"
      width="min(520px, 100vw)"
      rootClassName="app-drawer"
      destroyOnHidden
      onClose={onClose}
    >
      {product ? (
        <div className="pd">
          <div className="pd__head">
            <span className="eyebrow">{categoryLabel}</span>
            <h2 className="pd__title">{product.name}</h2>
            <div className="pd__meta">
              <span>{product.insurer}</span>
            </div>
          </div>

          <div className="pd__price">
            <span className="cur">¥</span>
            <strong>{formatPremium(product.min_premium)}</strong>
            <span className="unit">起 / 年</span>
            {product.max_premium ? (
              <span className="pd__price-max">最高 ¥{formatPremium(product.max_premium)}</span>
            ) : null}
          </div>

          <p className="pd__desc">{product.description}</p>

          <dl className="pd__facts">
            <div>
              <dt>承保公司</dt>
              <dd>{product.insurer}</dd>
            </div>
            <div>
              <dt>保险类型</dt>
              <dd>{categoryLabel}</dd>
            </div>
            <div>
              <dt>适合人群</dt>
              <dd>{product.target_group}</dd>
            </div>
            <div>
              <dt>保费参考</dt>
              <dd>¥{formatPremium(product.min_premium)} 起 / 年</dd>
            </div>
            {product.clause_name ? (
              <div>
                <dt>条款文件</dt>
                <dd>{product.clause_name}</dd>
              </div>
            ) : null}
            <div>
              <dt>产品状态</dt>
              <dd>{product.status === 'active' ? '在售' : product.status}</dd>
            </div>
          </dl>

          {product.highlights.length ? (
            <div>
              <h4 className="pd__section-title">产品亮点</h4>
              <ul className="pd__highlights">
                {product.highlights.map((highlight) => (
                  <li key={highlight}>
                    <CheckCircleOutlined />
                    <span>{highlight}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="pd__foot">
            <Button
              type="primary"
              icon={<CustomerServiceOutlined />}
              onClick={() => onConsult(product)}
            >
              咨询顾问
            </Button>
            <Button onClick={onClose}>关闭</Button>
          </div>
        </div>
      ) : null}
    </Drawer>
  );
}
