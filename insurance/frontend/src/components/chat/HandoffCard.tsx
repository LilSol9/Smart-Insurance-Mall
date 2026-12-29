import { CustomerServiceOutlined } from '@ant-design/icons';

import type { StreamHandoff } from '../../types';

/** 输入护栏命中后的说明文案：医疗 / 法律用专门说明，其余一律默认文案 */
const HANDOFF_SUBTITLES: Record<string, string> = {
  medical: '该问题涉及医疗建议，需要人工顾问为您处理。',
  legal: '该问题涉及法律建议，需要人工顾问为您处理。',
};
const HANDOFF_DEFAULT_SUBTITLE = '该问题涉及合规审核，需要人工顾问为您处理。';

export function HandoffCard({ handoff }: { handoff: StreamHandoff }) {
  const subtitle =
    (handoff.category ? HANDOFF_SUBTITLES[handoff.category] : undefined) ?? HANDOFF_DEFAULT_SUBTITLE;
  return (
    <div className="handoff-card">
      <div className="handoff-card__header">
        <span className="handoff-card__icon">
          <CustomerServiceOutlined />
        </span>
        <div>
          <strong>已为您转接人工顾问</strong>
          <p>{subtitle}</p>
        </div>
      </div>
      <span className="handoff-card__status">
        <i />
        等待人工接入
      </span>
    </div>
  );
}
