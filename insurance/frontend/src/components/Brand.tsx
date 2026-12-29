import { SafetyCertificateOutlined } from '@ant-design/icons';
import type { MouseEvent } from 'react';

interface BrandProps {
  subtitle?: string;
  /** 传了 href 时渲染成 <a>，并阻止整页刷新（走前端路由） */
  href?: string;
  onNavigate?: (event: MouseEvent<HTMLAnchorElement>) => void;
}

export function Brand({ subtitle = '保险优选平台', href = '/', onNavigate }: BrandProps) {
  return (
    <a className="brand" href={href} aria-label="保险商城首页" onClick={onNavigate}>
      <span className="brand__mark">
        <SafetyCertificateOutlined />
      </span>
      <span className="brand__text">
        <strong>保险商城</strong>
        <small>{subtitle}</small>
      </span>
    </a>
  );
}
