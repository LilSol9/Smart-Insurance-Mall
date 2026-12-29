/** 回复未放行前的占位状态：思考 → 工具进度 → 出口审核中（同一位置只显示一种） */
export type ReplyStage =
  | { kind: 'thinking' }
  | { kind: 'tool'; tool: string | null }
  | { kind: 'guard_check'; slow: boolean };

export const GUARD_CHECK_SLOW_MS = 8000;

const TOOL_PROGRESS_LABELS: Record<string, string> = {
  query_candidate_products: '正在筛选候选产品…',
  query_product_clause: '正在查阅保险条款…',
  save_insurance_plan: '正在整理保险方案…',
  query_my_policies: '正在查询您的保单…',
  query_my_claims: '正在查询理赔记录…',
  transfer_to_human: '正在转接人工顾问…',
};

function toolProgressLabel(tool: string | null): string {
  if (!tool) return '正在处理…';
  return TOOL_PROGRESS_LABELS[tool] ?? '正在处理…';
}

export function ReplyStageIndicator({ stage }: { stage: ReplyStage | null }) {
  if (stage?.kind === 'guard_check') {
    return (
      <div className="guard-check">
        <div className="guard-check__bar">正在核查回复内容…</div>
        {stage.slow ? <div className="guard-check__slow">合规核查较慢，请稍候</div> : null}
      </div>
    );
  }
  const label = stage?.kind === 'tool' ? toolProgressLabel(stage.tool) : '正在思考';
  return (
    <span className="chat-stage">
      <span className="thinking-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      {label}
    </span>
  );
}
