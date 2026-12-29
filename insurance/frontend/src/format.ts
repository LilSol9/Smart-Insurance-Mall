/** 保费金额：接口返回的是两位小数字符串（如 "285.30"），统一格式化成千分位 */
export function formatPremium(value: unknown): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return String(value ?? '');
  return amount.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}
