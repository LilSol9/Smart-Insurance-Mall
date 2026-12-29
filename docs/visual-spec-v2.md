# 视觉规范 v2：深墨蓝私人顾问

> 版本 v2.0 · 2026-12-28 · Designer
> 配套结构稿：`docs/mockups/v2-layout-board.html`（浏览器 / 预览标签页打开：色板、字号与四页在 1440/960/390 下的结构稿）
> 适用范围：`insurance/frontend/src` 全量重写（`index.html` / `main.tsx` / `styles.css` / 全部页面与组件）
> 行为基线：`docs/interaction-spec.md` v1.1 —— 登录注册、429 倒计时、未登录守卫、审核中三态、转人工、输出拦截、SSE 六类事件、方案确认 interrupt、申请流程全部沿用。**本规范只改视觉与页面结构，不改交互逻辑。**

**一句话**：深墨蓝是夜里书房的书桌与墙面，黄铜金是桌上唯一的一盏灯。90% 的面积是墨蓝底 + 暖白字，金色只落在「要用户做的那一件事」、价格数字和关键状态上。

**七条铁律（评审时逐条对）**

1. 颜色只用 §1.1 的 token，不新增色值。字号只用 `12 / 13 / 14 / 16 / 20 / 28 / 44` 七档，不出现 15、18、22、26、36。
2. 黄铜金 `#E3B25B` 是唯一强调色；金色填充只给主按钮（及选中 pill / 当前步骤 / 细线高亮）；一屏金色填充元素 ≤ 2 个。
3. 层级靠「表面亮度 + 1px 描边」；阴影只给浮层（hero 面板、弹窗、抽屉、hover 卡）。
4. 四页（首页 / 顾问页 / 申请页 / 登录弹窗）共用同一套页头、按钮、输入框、弹窗规格。
5. 保留全部现有功能行为（§9）；类名随意换，DOM 语义与可访问名按 §8 保留。
6. 不加新依赖：React 18 + antd 5（`theme.darkAlgorithm`）+ 原生 CSS 变量，沿用现有 `package.json`。
7. 三档宽度（1440 / 960 / 390）逐页过 §10 验收清单。

---

## 1. 色板

### 1.1 token 表（直接替换 `styles.css` 顶部旧 `:root`）

```css
:root {
  /* ---- 画布与表面（深 → 浅）---- */
  --bg:            #0B1424;  /* 画布：三页 body 背景 */
  --bg-inset:      #0A1322;  /* 内嵌凹槽：Segmented 轨道、代码块 */
  --surface-1:     #121D31;  /* 卡片 / 弹窗 / 抽屉 / hero 面板 */
  --surface-1-top: #16233A;  /* 浮层：Popover / Dropdown / Tooltip */
  --surface-2:     #18263E;  /* 嵌套块：输入框、chip、子卡 */
  --surface-3:     #1F3050;  /* 交互态：用户气泡、会话选中、hover 底、禁用底 */
  --overlay:       rgba(4, 9, 18, 0.72);
  --header-bg:     rgba(11, 20, 36, 0.86);

  /* ---- 描边 ---- */
  --line-subtle: #1B2940;
  --line:        #253850;
  --line-strong: #33496A;
  --line-hover:  #3E5678;

  /* ---- 文字三档 ---- */
  --text-1: #F4F1E8;
  --text-2: #B8C4D6;
  --text-3: #8C9BB0;

  /* ---- 黄铜金：唯一强调色 ---- */
  --gold:             #E3B25B;
  --gold-hover:       #EDC377;
  --gold-press:       #C9963F;
  --gold-tint:        rgba(227, 178, 91, 0.12);
  --gold-line:        rgba(227, 178, 91, 0.38);
  --gold-line-strong: rgba(227, 178, 91, 0.55);
  --gold-ring:        rgba(227, 178, 91, 0.20);
  --on-gold:          #0B1424;  /* 金底上的文字 */

  /* ---- 语义色（只做状态，不做装饰）---- */
  --danger:  #F07167;  --danger-bg:  rgba(240, 113, 103, 0.10);  --danger-line:  rgba(240, 113, 103, 0.35);
  --success: #52C08A;  --success-bg: rgba(82, 192, 138, 0.10);   --success-line: rgba(82, 192, 138, 0.32);
  --warning: #F0A93B;  --warning-bg: rgba(240, 169, 59, 0.10);   --warning-line: rgba(240, 169, 59, 0.32);
  --info:    #6FB1F5;  --info-bg:    rgba(111, 177, 245, 0.10);  --info-line:    rgba(111, 177, 245, 0.32);

  /* ---- 圆角（只有 5 档）---- */
  --r-sm: 8px; --r-md: 12px; --r-lg: 16px; --r-xl: 20px; --r-full: 999px;

  /* ---- 阴影：只给浮层 / hover 卡 ---- */
  --shadow-1:   0 1px 2px rgba(0, 0, 0, .35), 0 8px 24px rgba(0, 0, 0, .26);
  --shadow-2:   0 18px 48px rgba(0, 0, 0, .40);
  --shadow-pop: 0 24px 64px rgba(2, 6, 14, .65);
  --glow-gold:  0 6px 20px rgba(227, 178, 91, .20);

  /* ---- 字体 ---- */
  --font-sans: "Inter", "PingFang SC", "Microsoft YaHei", "Segoe UI", system-ui, -apple-system, sans-serif;
  --font-num:  Georgia, "Times New Roman", "Songti SC", serif;

  /* ---- 字号阶梯（只有 7 档）---- */
  --fs-12: 12px; --fs-13: 13px; --fs-14: 14px; --fs-16: 16px; --fs-20: 20px; --fs-28: 28px; --fs-44: 44px;

  /* ---- 间距（4 的倍数）---- */
  --s-1: 4px; --s-2: 8px; --s-3: 12px; --s-4: 16px; --s-5: 20px;
  --s-6: 24px; --s-8: 32px; --s-10: 40px; --s-12: 48px; --s-16: 64px;

  /* ---- 版心 / 断点 / 页头 ---- */
  --container: 1160px;
  --gutter: 40px;
  --header-h: 64px;
}
@media (max-width: 1199px) { :root { --gutter: 24px; } }
@media (max-width: 767px)  { :root { --gutter: 16px; --header-h: 56px; } }
```

**对比度实测**（WCAG 2.1，已用脚本逐对计算）：

| 前景 → 背景 | `--bg` | `--surface-1` | `--surface-2` | `--surface-3` |
|---|---|---|---|---|
| `--text-1` #F4F1E8 | 16.31 | 14.93 | 13.42 | 11.64 |
| `--text-2` #B8C4D6 | 10.45 | 9.56 | 8.59 | 7.46 |
| `--text-3` #8C9BB0 | 6.52 | 5.96 | 5.36 | 4.65（下限） |
| `--gold` #E3B25B | 9.46 | 8.66 | 7.78 | 6.75 |
| `--danger` #F07167 | 6.37 | 5.83 | 5.24 | 4.55 |
| `--success` #52C08A | 8.13 | 7.44 | 6.69 | 5.80 |
| `--info` #6FB1F5 | 8.14 | 7.45 | 6.70 | 5.81 |
| `--on-gold` #0B1424 压 `--gold` 底 | — | — | — | 9.46 |

规则：`--text-3` 不放在 `--surface-3` 上（仅 4.65，已到底线；禁用按钮除外，它是豁免态）。

### 1.2 表面层级怎么叠

| 层 | 值 | 用在哪 |
|---|---|---|
| 画布 | `--bg` #0B1424 | 三页 `body`；聊天消息直接铺在画布上（助手消息**不**套气泡） |
| 1 级表面 | `--surface-1` #121D31 + 1px `--line` | 产品长卡、三步卡、hero 右面板、handoff 卡、方案确认卡、申请页卡片、登录弹窗、线程抽屉、建议问题按钮、来源弹窗 |
| 2 级表面 | `--surface-2` #18263E | 1 级表面**内部**的嵌套块：输入框、亮点 chip、来源 chip、附加产品小卡、保单卡、plan-item、抽屉 hover 行、页头线程切换按钮 |
| 3 级表面 | `--surface-3` #1F3050 | 用户气泡、抽屉当前会话行、选中 / 按下态底、禁用按钮底 |
| 浮层 | `--surface-1-top` #16233A + `--shadow-pop` | antd Popover / Dropdown / Popconfirm / Tooltip |
| 凹槽 | `--bg-inset` #0A1322 | 登录弹窗 Segmented 轨道、markdown 代码块、申请页步骤条底 |
| 遮罩 | `--overlay` + `backdrop-filter: blur(6px)` | Modal、Drawer 的 mask |

不要出现「画布上直接放 surface-2 卡片」：1 级表面永远是 `--surface-1`，嵌套才用 `--surface-2`。

### 1.3 文字三档怎么用

| 档 | 值 | 用途 |
|---|---|---|
| `--text-1` 主文字 | #F4F1E8（暖白，不是纯白） | h1–h4、品牌名、产品名、价格数字、聊天正文、输入框已输入文本、当前步骤标题、卡片主值、用户气泡文字 |
| `--text-2` 次文字 | #B8C4D6 | 卡片描述、导航链接、未选中 tab、表单 label、弹窗副标题、次级按钮文字、AI 说明段落、banner 文字 |
| `--text-3` 弱文字 | #8C9BB0 | 承保公司、时间、计数、单位（起 / 年）、placeholder、脚注、图标默认色、禁用按钮文字、键盘提示 |
| 金底文字 | `--on-gold` #0B1424 | 所有 `background: var(--gold)` 的按钮 / pill / 步骤圆点里的文字与图标；**不要**用 `--text-1` |

### 1.4 黄铜金的使用规则（唯一强调色）

| 允许（只有这 5 类） | 规格 |
|---|---|
| ① 主 CTA 填充 | 每屏只有一个：首页 hero「让顾问帮我选」、登录弹窗「登录 / 注册并登录」、方案确认卡「确认方案」、申请页「下一步 / 支付」。`background: var(--gold); color: var(--on-gold); font-weight: 600;` hover `--gold-hover`，active `--gold-press`；`--glow-gold` 阴影只给首页 hero 主 CTA |
| ② 品牌与眉标 | 页头 logo 图标、eyebrow 小字（`● 私人保险顾问`、`服务流程`、`投保申请`）、`可以这样问我`、`顾问能做什么`：12px 600 金色，`letter-spacing: .12em` |
| ③ 强调数字 | hero 统计数字、产品价格数字、三步序号 01/02/03（Georgia 衬线） |
| ④ 状态高亮 | 分类横条选中 pill（金底深字）、当前步骤圆点（金描边）、当前会话左侧 3px 金条、输入框与按钮的 focus 描边 + 3px 光晕 `--gold-ring` |
| ⑤ 可点的次级操作 | outline 样式（「查看详情」「去投保」）：`border: 1px solid var(--gold-line); color: var(--gold); background: transparent;` hover 反转为金底深字 |

禁止：金色大面积底（除主按钮外不出现 > 56px 高的金块）；金色正文段落；金色渐变文字；同屏 ≥ 3 个金色填充；把 warning 黄 `#F0A93B` 当金色用（warning 只以带图标的说明条 / Alert 出现，且不与主 CTA 相邻）。

### 1.5 语义色

| 语义 | 前景 | 浅底 | 描边 | 用在哪 |
|---|---|---|---|---|
| 错误 danger | #F07167 | `--danger-bg` | `--danger-line` | 登录失败红字、字段错误、产品加载失败 Alert、聊天错误 Alert、申请页错误 Alert |
| 成功 success | #52C08A | `--success-bg` | `--success-line` | 投保成功块、保单「生效中」胶囊（步骤完成勾仍用金色） |
| 警告 warning | #F0A93B | `--warning-bg` | `--warning-line` | 申请页缺 plan_id/item_id 的 Alert（必须带 ⚠ 图标） |
| 提示 info | #6FB1F5 | `--info-bg` | `--info-line` | 一般信息说明 |

antd Alert 深色规则：`background: <语义>-bg; border: 1px solid <语义>-line; border-radius: var(--r-md); padding: 10px 14px;` 图标用语义色，标题 14/600 `--text-1`，描述 13/20 `--text-2`，操作按钮 `--text-2`。不要用 antd 默认亮蓝 / 亮黄底。

### 1.6 圆角 / 阴影 / 动效 / 全局

- 圆角：`--r-sm 8` 来源 chip、标签、小按钮；`--r-md 12` 按钮、输入框、建议问题、嵌套小卡、弹窗字段；`--r-lg 16` 产品长卡、三步卡、composer、handoff 卡、hero 面板内图；`--r-xl 20` hero 面板、申请页卡片、登录弹窗；`--r-full` 分类 pill、线程切换按钮、状态胶囊。
- 阴影：卡片**默认无阴影**（只描边）；`.product-row:hover` 用 `--shadow-1` + `translateY(-1px)`；hero 面板与申请页卡片用 `--shadow-2`；弹窗 / 抽屉用 `--shadow-pop`。
- 动效：hover / focus `150ms cubic-bezier(.2,.7,.2,1)`；抽屉、弹窗 240ms；审核条扫光 1.6s 循环；等待圆点呼吸 1.8s；启动条 1.2s。`@media (prefers-reduced-motion: reduce)`：过渡 0.01ms，扫光 / 呼吸静止。
- 全局：`html { color-scheme: dark; }`；`body { background: var(--bg); color: var(--text-1); font: 400 14px/22px var(--font-sans); -webkit-font-smoothing: antialiased; }`；`*:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }`；`::selection { background: rgba(227,178,91,.28); color: var(--text-1); }`；滚动条宽 10、thumb `--surface-3`、hover `#2A3F62`；`a { color: inherit; text-decoration: none; }`；`button, input, textarea { font: inherit; }`。
- 图标：antd 线性图标默认 `--text-3`（14/16px），强调处用 `--gold`。

### 1.7 antd 主题（`main.tsx` 的 `<ConfigProvider>` 直接替换）

```tsx
import { ConfigProvider, theme } from 'antd';

<ConfigProvider
  theme={{
    algorithm: theme.darkAlgorithm,
    token: {
      colorPrimary: '#E3B25B', colorInfo: '#6FB1F5', colorSuccess: '#52C08A',
      colorWarning: '#F0A93B', colorError: '#F07167', colorLink: '#E3B25B',
      colorBgBase: '#0B1424', colorBgLayout: '#0B1424', colorBgContainer: '#121D31',
      colorBgElevated: '#16233A', colorBgMask: 'rgba(4, 9, 18, 0.72)',
      colorBorder: '#253850', colorBorderSecondary: '#1B2940', colorSplit: '#1B2940',
      colorText: '#F4F1E8', colorTextSecondary: '#B8C4D6', colorTextTertiary: '#8C9BB0',
      colorTextPlaceholder: '#8C9BB0',
      colorFillSecondary: '#18263E', colorFillTertiary: '#18263E', colorFillQuaternary: '#18263E',
      borderRadius: 10, borderRadiusLG: 14, borderRadiusSM: 8,
      fontFamily: '"Inter", "PingFang SC", "Microsoft YaHei", "Segoe UI", system-ui, sans-serif',
      fontSize: 14, controlHeight: 36, controlHeightLG: 46,
      primaryShadow: 'none',
      boxShadowSecondary: '0 24px 64px rgba(2, 6, 14, .65)',
    },
    components: {
      Button: { primaryShadow: 'none', fontWeight: 600, defaultBg: 'transparent', defaultBorderColor: '#33496A', defaultColor: '#F4F1E8', defaultHoverBorderColor: '#E3B25B', defaultHoverColor: '#E3B25B' },
      Modal: { contentBg: '#121D31', headerBg: 'transparent', titleColor: '#F4F1E8', titleFontSize: 16 },
      Drawer: { colorBgElevated: '#121D31' },
      Segmented: { trackBg: '#0A1322', itemSelectedBg: '#E3B25B', itemSelectedColor: '#0B1424', itemColor: '#B8C4D6', itemHoverColor: '#F4F1E8' },
      Steps: { colorPrimary: '#E3B25B' },
      Input: { colorBgContainer: '#18263E', hoverBorderColor: '#3E5678', activeBorderColor: '#E3B25B', activeShadow: '0 0 0 3px rgba(227,178,91,.20)' },
      Tooltip: { colorBgSpotlight: '#16233A' },
      Popover: { colorBgElevated: '#16233A' },
    },
  }}
>
```

注意：不要覆盖 `colorTextLightSolid`（antd 还用它给 Tooltip 等深底组件上浅字）。金底深字只在按钮层面覆盖：

```css
.ant-btn-primary { color: var(--on-gold) !important; }
.ant-btn-primary:disabled, .ant-btn-primary[disabled] { background: var(--surface-3) !important; color: var(--text-3) !important; border-color: var(--line) !important; }
```

---

## 2. 字体与字号阶梯

### 2.1 字体栈

- 界面 / 正文：`"Inter", "PingFang SC", "Microsoft YaHei", "Segoe UI", system-ui, -apple-system, sans-serif`（Inter 管拉丁字母与数字，PingFang SC / 微软雅黑管中文）。
- 衬线大数字：`Georgia, "Times New Roman", "Songti SC", serif`，仅 `font-weight: 400`，只用于**价格数字、统计数字、步骤序号**，不用于正文或标题。
- 不引外链字体（Google Fonts 在国内不可靠）。若以后自带 Inter：放 `src/assets/fonts/`、`@font-face` + `font-display: swap`，权重 400/500/600/700；未自带时系统回退（Segoe UI + 微软雅黑）是**已接受的默认状态**。

### 2.2 阶梯表（全站只有这 7 档）

| token | 字号 / 行高 | 字族 | 字重 | 用途 |
|---|---|---|---|---|
| `--fs-44` | 44 / 52 | Georgia（数字）或 sans（1440 hero h1） | 400（数字）/ 600（h1） | Georgia：hero 统计数字、三步序号、产品卡价格（≥1200 可放大到 44，推荐 28，见 §4.4）；sans：1440 hero `<h1>`，`letter-spacing: .01em` |
| `--fs-28` | 28 / 36 | sans / Georgia | 600 / 400 | sans：分区 `<h2>`、≤1199 的 hero `<h1>`、顾问欢迎态 `<h1>`、申请页 `<h1>`；Georgia：产品卡价格数字、抽屉价格（不用） |
| `--fs-20` | 20 / 28 | sans / Georgia | 600 / 400 | sans：卡片 `<h3>`（产品名、步骤标题）、弹窗标题、抽屉标题、当前步骤 `<h2>`；Georgia：附加产品卡价格（20/26） |
| `--fs-16` | 16 / 26 | sans | 400 / 600 | 聊天正文（AI 与用户）、hero 副文、composer 输入、建议问题文字、登录提交按钮、hero 面板 / 申请页大按钮 |
| `--fs-14` | 14 / 22 | sans | 400 / 500 / 600 | UI 默认：导航、按钮、分类 tab、产品描述、卡片说明、表单输入、列表项、Alert 标题、抽屉会话标题 |
| `--fs-13` | 13 / 20 | sans | 400 / 500 | 表单 label、承保公司、面板说明、hero 信任条、来源 chip、banner、进度文案、审核条、状态胶囊、返回商城按钮 |
| `--fs-12` | 12 / 18 | sans | 400 / 600 | eyebrow 眉标、单位（起 / 年）、角标、计数、时间、表单错误、脚注、键盘提示 |

行高规则：标题 ≤ 1.3；正文 1.55–1.7；聊天正文 16/27（1.7）；按钮单行。禁止新增字号（不出现 15、18、22、24、26、32、36、46）。

### 2.3 Georgia 大数字规则

```css
.num { font-family: var(--font-num); font-weight: 400; letter-spacing: 0; font-variant-numeric: lining-nums; }
.num__cur { font-size: .58em; margin-right: 2px; }   /* ¥ 符号：0.58em，与数字同色 */
```

- 价格写法：`<span class="product-row__price-line"><span class="price num"><span class="num__cur">¥</span>3,200</span><span class="price__suffix">起<em>/年</em></span></span>`。数字 Georgia 28/36 `--gold`；`起` 13 `--text-3`；`/年` 12 `--text-3`（`em { font-style: normal }`）；千分位沿用 `toLocaleString('zh-CN')`。
- Georgia 数字是旧式数字（3/4/5/7/9 下沉），这是刻意的「私人银行账单」观感，不要换字体，也不要用 `font-feature-settings` 强改。
- 大数字与单位基线对齐：`display: inline-flex; align-items: baseline; gap: 4px; white-space: nowrap;`。
- sans 数字（计数、时间、编号）加 `font-variant-numeric: tabular-nums;`；聊天正文与描述里的金额保持普通 sans。

### 2.4 中英混排与截断

- 中文不加 `letter-spacing`；`.12em` 只给 12px 金色眉标。
- 单行截断：`overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0;`（产品名、会话标题、切换按钮标题、亮点 chip、来源 chip）。
- 多行截断：`display: -webkit-box; -webkit-line-clamp: N; -webkit-box-orient: vertical; overflow: hidden;`（产品描述 2 行、附加产品名 2 行；聊天正文不截断）。
- 段落 `word-break: break-word;`；数字与单位不拆行。

---

## 3. 全局框架：版心 / 页头 / 页脚 / 按钮与输入

**断点**：桌面 `≥1200`（基准截 1440）· 平板 `768–1199`（基准 960）· 手机 `<768`（基准 390）。

**版心** `.container { width: 100%; max-width: var(--container); margin: 0 auto; padding-inline: var(--gutter); }`，`--container: 1160px`，gutter 40 / 24 / 16。

**公共页头** `.site-header`（首页用；顾问页 / 申请页同色同高，见 §5.2 / §6）：
- 高 `var(--header-h)`（64 / 64 / 56）；`position: sticky; top: 0; z-index: 20; background: var(--header-bg); backdrop-filter: blur(14px); border-bottom: 1px solid var(--line-subtle);`
- 内层 `.container.site-header__inner`：`display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 32px; height: 100%;`
- 左：`<a class="brand" href="/" aria-label="安心保首页">` —— 印记 36×36（手机 30×30）`border-radius: 10px; background: var(--gold-tint); border: 1px solid var(--gold-line); color: var(--gold); font-size: 18px; display: inline-flex; align-items: center; justify-content: center;`（`SafetyCertificateOutlined`）；文字两行：`<strong>安心保</strong>` 18/24 700 `--text-1` `letter-spacing: .04em`，`<small>` 12/16 `--text-3`（首页「保险优选平台」/ 顾问页「智能顾问」/ 申请页「投保流程」）。
- 中：`<nav class="site-nav" aria-label="主导航">` 两个 `<a>`：`保险产品`（`href="#products"`、`class="is-active"`、`aria-current="true"`）、`服务保障`（`href="#service"`）。14/500 `--text-2`，`height: 100%; display: flex; align-items: center; gap: 28px;` hover / active `--text-1`；active 的 `::after` 为 2px `--gold`，`left: 20%; right: 20%; bottom: 0`。
- 右 `.site-actions`：未登录 —— `<button class="btn btn--ghost">`（高 36、`padding: 0 16px`、圆角 10、`border: 1px solid var(--line-strong)`、14/500 `--text-1`、`LoginOutlined` 14）「登录」；已登录 —— 用户名（13 `--text-2`）+ 文字按钮「退出」（高 36、`padding: 0 12px`、13 `--text-3` hover `--text-1`，无边框）。
- 手机（<768）：首页隐藏 `.site-nav`；顾问页 / 申请页隐藏用户名与品牌 `<small>`，「返回商城 / 返回顾问」改为 36×36 图标按钮（保留 `aria-label`）。

**页脚** `.site-footer`：`border-top: 1px solid var(--line-subtle); padding: 28px 0 36px; text-align: center; font-size: 12px; line-height: 18px; color: var(--text-3);` 文案不变。

**按钮公共类**（写在 `styles.css`，不依赖 antd 默认外观；可继续用 antd `<Button>` 只挂 className，也可用原生 `<button>`）：

- `.btn`：`display: inline-flex; align-items: center; justify-content: center; gap: 6px; white-space: nowrap; border: 1px solid transparent; background: transparent; cursor: pointer; font-family: var(--font-sans); transition: background 150ms cubic-bezier(.2,.7,.2,1), border-color 150ms, color 150ms, box-shadow 150ms;`
- `.btn--gold`：高 44、`padding: 0 22px`、`border-radius: 12px`、`background: var(--gold)`、`color: var(--on-gold)`、14/600；hover `--gold-hover`；active `--gold-press`；disabled：`background: var(--surface-3); color: var(--text-3); border-color: var(--line); cursor: not-allowed; box-shadow: none;`
- `.btn--lg`：高 48、16/600（hero 提交、登录提交用）。
- `.btn--outline-gold`：高 38、`padding: 0 16px`、`border-radius: 10px`、`border: 1px solid var(--gold-line)`、`color: var(--gold)`、14/500；hover `background: var(--gold); color: var(--on-gold); border-color: var(--gold);`
- `.btn--ghost`：高 36、`padding: 0 16px`、`border-radius: 10px`、`border: 1px solid var(--line-strong)`、`color: var(--text-1)`、14/500；hover `border-color: var(--gold); color: var(--gold);`
- 默认（`.btn--default`，对应 antd 非 primary）：高 40、`padding: 0 18px`、`border-radius: 10px`、`border: 1px solid var(--line-strong)`、`color: var(--text-2)`、14/500；hover 同上。
- 所有按钮 `:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }`。

**输入框**（antd Input 用 §1.7 token + 下列覆盖）：高 46、`padding: 0 14px`、圆角 10、`background: var(--surface-2)`、`border: 1px solid var(--line-strong)`、14 `--text-1`、placeholder `--text-3`；hover 边框 `--line-hover`；focus 边框 `--gold` + `box-shadow: 0 0 0 3px var(--gold-ring)`；错误：边框 `--danger` + `box-shadow: 0 0 0 3px rgba(240,113,103,.18)` + 12/18 `--danger` 文案（`margin-top: 4px`）。

---

## 4. 首页（`/`）

### 4.1 结构图（1440）

```
┌─ header 64：◆安心保 / 保险优选平台     保险产品   服务保障          [登录] ──────┐
│ hero  padding 72 0 56；画布 + 右上金色径向光晕 + 左下藏蓝光晕 + 底 1px 线            │
│  ┌─ 左列 1.08fr ─────────────────────────┐  ┌─ 右列 .92fr 面板 ────────────────┐  │
│  │ ● 私人保险顾问（金 12/600 .12em）      │  │ 在售产品    合作保司    保障类型   │  │
│  │ 选对保障，                              │  │ 12 款      5 家        4 类       │  │
│  │ 更从容地面对生活       44/52 600        │  │ ──────────────────────────────── │  │
│  │ 汇集多家…（16/26 次文字）              │  │ 顾问能做什么（12/600 弱字）       │  │
│  │ ┌───────────────────────────┬───────┐ │  │ ◇ 需求梳理  按年龄、预算理清…     │  │
│  │ │ 说说你的情况：年龄、预算…  │让顾问 │ │  │ ◇ 条款溯源  每条结论都能点开…     │  │
│  │ │ 输入 16，框高 64，金按钮 48│帮我选 │ │  │ ◇ 方案对比  先看可比较的方案…     │  │
│  │ └───────────────────────────┴───────┘ │  │ ◇ 合规与人工 回答先审核可转人工    │  │
│  │ ✓ 多家保险公司产品  ✓ 条款要点集中展示 │  └──────────────────────────────────┘  │
│  │ ✓ 支持人工顾问接管                     │                                        │
│  └────────────────────────────────────────┘                                        │
├─ 分类横条（sticky top 64，高 64，底 1px 线）：(全部) 医疗险 重疾险 寿险 意外险   共 12 款 ┤
│  ┌ 长卡 ─ 图 280×184 ─┬─ 标题 20 + 保司 13 ───────────┬─ 保费参考 12 ─────────┐   │
│  │    [标签 百万医疗险]  │ 描述 14/22 两行               │ ¥3,200 起/年  28 Georgia│   │
│  │                      │ ✓亮点  ✓亮点                  │ [ 查看详情 → ]  38     │   │
│  │                      │ 👥 适合人群：30-55 岁…        │                        │   │
│  └──────────────────────┴──────────────────────────────┴────────────────────────┘   │
│  （长卡 × N，间距 16；加载中 4 张骨架；失败 Alert + 重新加载；空态 Empty）            │
├─ 服务流程 band（margin 72 0 88）：服务流程 / h2 从疑问到保单，三步走完                │
│  ┌ 01（44 Georgia 金） ┐   ┌ 02 ┐   ┌ 03 ┐   三列 1fr，间距 20，卡内 padding 24       │
│  │ 说清需求  20/600    │   │ 比较方案 │   │ 核保投保 │                                   │
│  │ 说明 14/22 ──────── │   └───────┘   └───────┘                                       │
├─ footer：保险产品信息仅供参考…（12 弱字，居中）                                        ┘
```

### 4.2 Hero 规格

- `<section class="hero" data-testid="hero">`：`padding: 72px 0 56px; border-bottom: 1px solid var(--line-subtle);` 背景：
  ```css
  background:
    radial-gradient(900px 420px at 82% -10%, rgba(227, 178, 91, .10), transparent 70%),
    radial-gradient(700px 380px at 0% 100%, rgba(56, 104, 180, .12), transparent 70%),
    var(--bg);
  ```
- `.hero__grid { display: grid; grid-template-columns: minmax(0, 1.08fr) minmax(0, .92fr); gap: 56px; align-items: center; }`
- 左列 `<div class="hero__main">`：
  - eyebrow：`<p class="eyebrow"><span class="eyebrow__dot" aria-hidden="true" />私人保险顾问</p>`，12/18 600 `--gold`，`letter-spacing: .12em`，`display: flex; align-items: center; gap: 8px; margin: 0;` dot 6×6 圆 `--gold`。
  - `<h1>`：`margin: 18px 0 0; font-size: 44px; line-height: 52px; font-weight: 600; letter-spacing: .01em; color: var(--text-1);` 文案两行：`选对保障，<br />更从容地面对生活`。
  - 副文：`<p class="hero__lead">汇集多家保险公司产品，按需求清晰比较，保费以实际试算结果为准。</p>`，`margin: 16px 0 0; max-width: 480px; font-size: 16px; line-height: 26px; color: var(--text-2);`
  - **提问输入框** `<form class="ask" aria-label="向顾问提问">`：
    - 容器 `data-testid="hero-ask"`：`margin-top: 28px; display: flex; align-items: center; gap: 8px; height: 64px; padding: 0 8px 0 18px; background: var(--surface-2); border: 1px solid var(--line-strong); border-radius: var(--r-lg); transition: border-color 150ms, box-shadow 150ms;`；`:focus-within { border-color: var(--gold); box-shadow: 0 0 0 3px var(--gold-ring); }`；hover（未聚焦）`border-color: var(--line-hover)`。
    - 前置图标 `CustomerServiceOutlined` 18 `--gold`。
    - `<input class="ask__input" type="text" maxLength={200} aria-label="描述你的保险需求" data-testid="hero-ask-input" placeholder="说说你的情况：年龄、预算、最担心的风险…" />`：`flex: 1; min-width: 0; height: 100%; background: transparent; border: 0; outline: none; font-size: 16px; line-height: 24px; color: var(--text-1); caret-color: var(--gold);` `::placeholder { color: var(--text-3); }`。
    - 提交 `data-testid="hero-ask-submit"`：`<button type="submit" class="btn btn--gold btn--lg ask__submit">让顾问帮我选 <ArrowRightOutlined /></button>` —— 16/600、高 48、`padding: 0 22px`、圆角 12、`box-shadow: var(--glow-gold)`，icon 14。可访问名保持「让顾问帮我选」。
    - **行为**（不改变原 `consult()` 守卫流程）：提交时 `const draft = askInput.trim()`；`if (session) onConsult(draft); else { openAuth(true); 记住 draft; }`（登录成功后 `authenticated()` 再带同一个 draft 调 `onConsult(draft)`）。`App.tsx` 的 `onConsult(draft?)`：`draft` 非空则 `sessionStorage.setItem('alma.advisor.draft', draft)`，再 `navigate('/advisor')`。`AdvisorPage` 挂载时读取并 `removeItem`；非空则 `setInput(draft)` 并聚焦输入框 —— **只预填，不自动发送**（护栏 / interrupt 流程不变）。空字符串提交等价于原来的点按钮。
  - 信任条 `<ul class="hero__trust">`：`margin: 16px 0 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 6px 18px;` 每项 `display: inline-flex; align-items: center; gap: 6px; font-size: 13px; line-height: 20px; color: var(--text-3);` 前置 `CheckOutlined` 12 `--gold`。三项：`多家保险公司产品`、`条款要点集中展示`、`支持人工顾问接管`。
- 右列 `<aside class="hero__panel" aria-label="在售数据与顾问能力" data-testid="hero-panel">`：
  - 容器：`background: var(--surface-1); background-image: linear-gradient(180deg, rgba(227,178,91,.05), transparent 40%); border: 1px solid var(--line); border-radius: var(--r-xl); padding: 28px; box-shadow: var(--shadow-2);`
  - 统计 `data-testid="hero-stats"`：`display: grid; grid-template-columns: repeat(3, 1fr);` 每项 `.stat`：`padding-left: 16px; border-left: 1px solid var(--line-subtle);`（第一项 `padding-left: 0; border-left: 0;`）。值行 `display: flex; align-items: baseline; gap: 4px;`：数字 `<span class="stat__num num">—</span>` 44/52 `--gold`；单位 13 `--text-3`；标签 12/18 `--text-3` `margin-top: 2px`。

    | 标签 | 值 | 单位 | 数据来源 |
    |---|---|---|---|
    | 在售产品 | 全部产品数 | 款 | 首次 `category === 'all'` 加载成功后缓存 `catalogStats`；加载中 / 失败显示 `—` |
    | 合作保司 | `new Set(products.map(p => p.insurer)).size` | 家 | 同上 |
    | 保障类型 | `Object.keys(CATEGORY_LABELS).length` | 类 | 常量（当前 4） |

  - 分隔线：`height: 1px; background: var(--line-subtle); margin: 24px 0 20px;`
  - 能力：小标 `顾问能做什么`（12/18 600 `--text-3` `letter-spacing: .12em`）；`<ul>` `margin: 14px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 12px;` 每项 `display: flex; align-items: center; gap: 12px;` 图标盒 32×32 `border-radius: 10px; background: var(--gold-tint); border: 1px solid rgba(227,178,91,.22); color: var(--gold); font-size: 15px; flex-shrink: 0;`（图标依次 `ProfileOutlined` / `FileSearchOutlined` / `DiffOutlined` / `SafetyCertificateOutlined`）；文字块 `min-width: 0; flex: 1;`：`<strong>` 14/22 600 `--text-1`；`<span>` 13/20 `--text-3` 单行省略。四项：

    1. **需求梳理** — 按年龄、预算理清保障优先级
    2. **条款溯源** — 每条结论都能点开原文核对
    3. **方案对比** — 先看可比较的方案，再决定投保
    4. **合规与人工** — 回答先审核，可随时转人工

- `data-testid`：`hero`、`hero-ask-input`、`hero-ask-submit`、`hero-stats`、`hero-panel`。

### 4.3 分类筛选：保留 `dir-rail`（原「分类横条」作废）

> **2026-12-28 决定**：首页只保留一个筛选入口——沿用现有左侧目录栏 `dir-rail`（≥900 左侧 232px 目录，带数量、金色选中竖线；≤900 自动变顶部横向滚动条）。`catalog-bar` / 分类 chips **不再实现**，直接删掉冗余 DOM。以下原文仅作历史记录，不施工。
>
> 补充：≤900 时 `dir-rail` 右侧补滚动渐隐提示（`mask-image` 或伪元素，不加 DOM）；`ask-box__input` 窄屏字号 16px（防 iOS 聚焦放大）；`ask-box__chips` 窄屏单行横滚；hero placeholder 缩到约 22 字。

- 结构（作废）：`<section class="catalog" id="products">` → `<div class="catalog__bar" data-testid="category-bar">` → `<div class="container catalog__bar-inner">` → `<div class="tabs" role="radiogroup" aria-label="按保险类型筛选">` + `<span class="catalog__count">`。
- `.catalog__bar`：`position: sticky; top: var(--header-h); z-index: 15; background: rgba(11, 20, 36, .92); backdrop-filter: blur(12px); border-bottom: 1px solid var(--line-subtle);` 内层 `height: 64px; display: flex; align-items: center; justify-content: space-between; gap: 16px;`（手机 54）。
- tab（`<button type="button" role="radio" aria-checked={active}>`）：`height: 38px; padding: 0 18px; border-radius: var(--r-full); border: 1px solid transparent; background: transparent; font-size: 14px; line-height: 22px; font-weight: 500; color: var(--text-2); white-space: nowrap; cursor: pointer;`；hover `background: var(--surface-2); color: var(--text-1);`；选中 `.is-active { background: var(--gold); color: var(--on-gold); font-weight: 600; }`。`.tabs { display: flex; gap: 8px; }`
- 五个选项沿用 `CATEGORY_OPTIONS` 文案：全部 / 医疗险 / 重疾险 / 寿险 / 意外险（不改 label）。
- 计数：13/20 `--text-3` `font-variant-numeric: tabular-nums`；文案沿用 `正在加载` / `共 N 款产品`。
- 行为：等价于现有 antd `Segmented` 的 `onChange={setCategory}`；radiogroup 内左右方向键切换；点击后走原 `listProducts(category, signal)` 与 abort 逻辑，加载 / 失败 / 空态不变。

### 4.4 横向产品长卡（替换原 `ProductCard` 与 `.product-grid`）

```tsx
<article className="product-row" data-testid={`product-row-${product.id}`}>
  <div className="product-row__media">
    {/* 保留 img loading="lazy" referrerPolicy="no-referrer" onError → fallback 逻辑 */}
    <span className="product-row__tag">{CATEGORY_LABELS[product.category]}</span>
  </div>
  <div className="product-row__info">
    <div className="product-row__head">
      <h3 title={product.name}>{product.name}</h3>
      <span className="product-row__insurer">{product.insurer}</span>
    </div>
    <p className="product-row__desc">{product.description}</p>
    <ul className="product-row__highlights">{/* highlights.slice(0, 2) */}</ul>
    <p className="product-row__audience"><TeamOutlined /><span>适合人群：{product.target_group}</span></p>
  </div>
  <div className="product-row__price">
    <span className="product-row__price-label">保费参考</span>
    <div className="product-row__price-line">
      <span className="price num"><span className="num__cur">¥</span>{product.min_premium.toLocaleString('zh-CN')}</span>
      <span className="price__suffix">起<em>/年</em></span>
    </div>
    <button type="button" className="btn btn--outline-gold" onClick={() => onView(product)}>查看详情 <RightOutlined /></button>
  </div>
</article>
```

桌面（≥1200）：
- `.catalog__list { padding: 24px 0 0; display: flex; flex-direction: column; gap: 16px; }`
- `.product-row { display: grid; grid-template-columns: 280px minmax(0, 1fr) 224px; min-height: 184px; background: var(--surface-1); border: 1px solid var(--line); border-radius: var(--r-lg); overflow: hidden; transition: border-color 150ms, transform 150ms, box-shadow 150ms; }`
- `.product-row:hover { border-color: var(--line-strong); transform: translateY(-1px); box-shadow: var(--shadow-1); }`（hover 不变金）
- 图 `.product-row__media`：`position: relative; background: linear-gradient(135deg, #1A2B48, #0E192B); display: flex; align-items: center; justify-content: center;` img `position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;` fallback span 13 `--text-3` 居中。
- 标签 `.product-row__tag`：`position: absolute; top: 12px; left: 12px; height: 24px; padding: 0 10px; display: inline-flex; align-items: center; border-radius: var(--r-full); background: rgba(11, 20, 36, .80); border: 1px solid var(--gold-line); backdrop-filter: blur(6px); font-size: 12px; line-height: 18px; font-weight: 600; color: var(--gold);`
- 信息 `.product-row__info`：`padding: 20px 24px; display: flex; flex-direction: column; min-width: 0;`
  - `.product-row__head { display: flex; align-items: baseline; gap: 10px; min-width: 0; }` h3：`20/28 600 --text-1` 单行省略；insurer：`13/20 --text-3` `flex-shrink: 0; max-width: 40%;` 单行省略。
  - desc：`margin: 6px 0 0; font-size: 14px; line-height: 22px; color: var(--text-2);` 2 行截断；`min-height: 44px;`。
  - highlights：`list-style: none; margin: 12px 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: 8px;` li：`height: 26px; padding: 0 10px; display: inline-flex; align-items: center; gap: 6px; border-radius: var(--r-sm); background: var(--surface-2); border: 1px solid var(--line-subtle); font-size: 12px; line-height: 18px; color: var(--text-2); max-width: 260px;` 图标 `CheckCircleFilled` 12 `--gold`；span 单行省略。
  - audience：`margin: auto 0 0; padding-top: 10px; display: flex; align-items: center; gap: 6px; font-size: 13px; line-height: 20px; color: var(--text-3); min-width: 0;` 图标 14（`TeamOutlined` `--text-3`）；span 单行省略。
- 价格列 `.product-row__price`：`border-left: 1px solid var(--line-subtle); padding: 20px; display: flex; flex-direction: column; align-items: stretch; justify-content: center; text-align: right;`
  - 标签 12/18 `--text-3` `letter-spacing: .04em`；
  - `.product-row__price-line { margin-top: 4px; justify-content: flex-end; }` 数字 28/36 Georgia `--gold`、`num__cur` 16、`起` 13 `--text-3`、`/年` 12 `--text-3`；
  - `.btn--outline-gold { margin-top: 14px; width: 100%; height: 38px; }`
- 骨架：容器 `aria-label="产品加载中"`，4 个 `.product-row.is-skeleton`（`aria-hidden="true"`，同样 3 列 grid、`min-height: 184px`），块 `background: linear-gradient(90deg, #18263E 25%, #22344F 50%, #18263E 75%); background-size: 200% 100%; border-radius: 8px; animation: shimmer 1.4s linear infinite;`
- 错误：深色 `<Alert type="error" showIcon message="产品加载失败" description={error} action={<Button onClick={reload}>重新加载</Button>} />`，`margin-bottom: 16px`。
- 空态：深色 `<Empty description="该类型暂时没有可展示的产品" />`，容器 `padding: 48px 0`。
- 产品详情弹窗：沿用 antd `Modal width={620}`、`title={product.name}`、`footer=[关闭, 咨询顾问]`；套 §7 通用深色 modal：`dl` 两列 grid `gap: 12px 16px`（`dt` 12 `--text-3`、`dd` 14 `--text-1`；「保费参考」的 `dd` 用 Georgia 16 `--gold`）；`h4` 14/600 `margin: 20px 0 0`；`ul li` 14/22 `--text-2`（前置金色圆点）。行为不变：`onView` 打开、关闭、`consult()` 走守卫。

### 4.5 三步服务带

- `<section class="steps-band" id="service">`（保留 `id="service"` 供导航锚点）：`margin: 72px 0 88px;`
- 头部：`<p class="eyebrow">服务流程</p>`（同 hero 眉标）+ `<h2>从疑问到保单，三步走完</h2>`：28/36 600 `--text-1` `margin: 10px 0 0`。
- `<ol class="steps">`：`list-style: none; margin: 28px 0 0; padding: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px;`
- `<li class="step">`：`background: var(--surface-1); border: 1px solid var(--line); border-radius: var(--r-lg); padding: 24px 24px 26px; display: flex; flex-direction: column;` 卡间**不放连线**（序号已表达顺序）。
  - `.step__no`：Georgia 44/52 `--gold`（文案 `01` `02` `03`）；`<h3>` 20/28 600 `--text-1` `margin: 12px 0 0`；`<p>` 14/22 `--text-2` `margin: 8px 0 0; max-width: 300px;`

| 序号 | 标题 | 说明 |
|---|---|---|
| 01 | 说清需求 | 告诉顾问年龄、预算与最关心的风险，不必懂条款术语。 |
| 02 | 比较方案 | 顾问逐条引用条款解释保障范围，并给出可比较的方案清单。 |
| 03 | 核保投保 | 确认方案后进入步骤式投保，健康告知、保单信息逐项完成。 |

- 三档：960 —— `gap: 16px`、卡 `padding: 20px`、序号保持 44。390 —— 单列 `gap: 12px`、卡 `padding: 16px 18px; display: grid; grid-template-columns: auto 1fr; column-gap: 12px;`、`.step__no { grid-row: 1 / span 2; font-size: 28px; line-height: 34px; }`、h3 16/24、p 13/20 `grid-column: 2; margin-top: 4px; max-width: none;`。

---

## 5. 顾问页（`/advisor`）

### 5.1 结构图（1440）

```
┌ header 60（grid 1fr auto 1fr）：◆安心保/智能顾问   [ 💬 当前会话标题 ▾ ]   用户名 [← 返回商城] ┐
├───────────────────────────────────────────────────────────────────────────────────────────────┤
│                                  ┌─ 聊天列 760 居中 ──────────────────────────┐                │
│                                  │   欢迎态（垂直居中，可滚动）                 │                │
│                                  │   ◈ 你好，我是安心保智能顾问  28/36 600      │                │
│                                  │   告诉我你的年龄、职业、预算…  16/26 次文字    │                │
│                                  │   可以这样问我（12/600 金，.12em）            │                │
│                                  │   ┌ 30 岁，有医保，每年预算 3000 元…       → ┐ │                │
│                                  │   ├ 刚出生的宝宝，先配哪几类保险？          → ┤ │                │
│                                  │   └ 我手里有几份旧保单，帮我看看还缺什么。  → ┘ │                │
│                                  └──────────────────────────────────────────────┘                │
│                                  ┌ 760 composer（surface-2，圆角 16） ───────────┐                │
│                                  │ 描述你的保险需求…                        [发送] │                │
│                                  └──────────────────────────────────────────────┘                │
└───────────────────────────────────────────────────────────────────────────────────────────────┘
点 [💬 当前会话标题 ▾] → 左侧滑出线程抽屉 340：会话记录 / [＋ 新建咨询] / 会话行（重命名 · 删除）
```

### 5.2 页头 + 线程切换抽屉

**页头** `.advisor-header`：`height: 60px; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px; padding: 0 20px; background: var(--header-bg); backdrop-filter: blur(14px); border-bottom: 1px solid var(--line-subtle); flex-shrink: 0;`
- 左：品牌同 §3（印记 30×30，`<strong>安心保</strong>` 16/700，`<small>智能顾问</small>` 12 `--text-3`）。
- 中：线程切换按钮（见下）。
- 右 `justify-self: end; display: flex; align-items: center; gap: 12px;`：用户名 13 `--text-3` + `<button class="btn btn--ghost">` 高 36、`padding: 0 14px`、13/500 `--text-2`：`ArrowLeftOutlined` + `返回商城`（hover 边框 / 文字 `--gold`，沿用 `onBack`）。`<768`：隐藏用户名与 `<small>`，按钮改为 36×36 图标，`aria-label="返回商城"`。

**线程切换按钮**（替代原固定侧栏 `.thread-panel`）：

```tsx
<button type="button" className="thread-switch" data-testid="thread-switch"
  aria-haspopup="dialog" aria-expanded={drawerOpen} aria-controls="thread-drawer"
  onClick={() => setDrawerOpen(true)}>
  <MessageOutlined /><span className="thread-switch__title">{activeThread?.title ?? '新对话'}</span><DownOutlined />
</button>
```

`display: inline-flex; align-items: center; gap: 8px; height: 36px; max-width: 320px; padding: 0 14px; border-radius: var(--r-full); background: var(--surface-2); border: 1px solid var(--line); font-size: 13px; line-height: 20px; font-weight: 500; color: var(--text-1); cursor: pointer;` 首图标 14 `--text-3`、尾图标 11 `--text-3`；`.thread-switch__title { max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }`；hover `border-color: var(--line-strong); background: var(--surface-3);`。`aria-expanded` 必须与抽屉开合同步。`<768`：`max-width: 150px`，标题 `max-width: 92px`。

**线程抽屉**（antd `Drawer placement="left"`，`width={340}`（`<768` 用 `min(86vw, 320px)`）、`title={null}`、`closable={false}`、`className="thread-drawer"`、`styles={{ body: { padding: 0, display: 'flex', flexDirection: 'column' }, mask: { background: 'rgba(4,9,18,.6)', backdropFilter: 'blur(4px)' } }}`、`open={drawerOpen}`、`onClose={() => setDrawerOpen(false)}`、`destroyOnHidden`）：
- 面板：`background: var(--surface-1); border-right: 1px solid var(--line);` 内容外层 `<aside id="thread-drawer" aria-label="会话记录" data-testid="thread-drawer">`（沿用 antd 的 dialog 语义，不要去掉）。
- 头部 `.drawer__head`：`display: flex; align-items: center; justify-content: space-between; padding: 20px 20px 14px;` `<h2>` 16/24 600 `--text-1`「会话记录」；关闭按钮 32×32 `--text-3` hover `--text-1`，`aria-label="关闭会话记录"`。
- 新建 `.drawer__new`：`margin: 0 20px 14px;` `<button class="btn btn--gold">` `width: 100%; height: 44px;` `PlusOutlined` + `新建咨询` → 原 `startNewThread()`，成功后关抽屉。
- 列表 `.drawer__list`：`flex: 1; overflow-y: auto; padding: 0 12px 16px; display: flex; flex-direction: column; gap: 4px;`
- 行 `.thread-item`（沿用 `thread-item` / `thread-text` / `thread-actions` 类名便于对照）：`position: relative; display: flex; align-items: center; gap: 4px; min-height: 56px; padding: 6px 6px 6px 14px; border-radius: var(--r-md); border: 1px solid transparent;` hover `background: var(--surface-2);` 当前 `.is-active { background: var(--surface-3); border-color: var(--line); }`，`.is-active::before { content: ""; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px; border-radius: var(--r-full); background: var(--gold); }`
  - 主按钮（打开会话，`<button type="button">`）：`flex: 1; min-width: 0; display: flex; align-items: center; gap: 10px; padding: 0; background: none; border: 0; color: inherit; text-align: left; cursor: pointer;` `aria-current={active ? 'true' : undefined}`；`MessageOutlined` 14 `--text-3`；`.thread-text`：`<strong>` 14/20 500 `--text-1`（active 600）单行省略，`<small>` 12/16 `--text-3` `margin-top: 2px`（`formatThreadTime` 输出不变）。
  - 动作 `.thread-actions`：两个 28×28 图标按钮（`EditOutlined` `aria-label="重命名会话"`；`DeleteOutlined` `aria-label="删除会话"`，外包现有 `Popconfirm title="删除会话" description="删除后会同时清理该会话的历史状态。" okText="删除" cancelText="取消"`），图标 13 `--text-3`，hover `--text-1`，删除 hover `--danger`。桌面默认 `opacity: 0`，行 `:hover / :focus-within / .is-active` 时 `opacity: 1`；`<768` 始终 `opacity: 1`。
  - 加载：`loadingThreads` 时列表顶部居中 `<Spin />`；空：深色 `<Empty description="暂无会话" />`。
- 行为：点会话 → `openThread(id)` 后关抽屉；新建 → 关抽屉；重命名 / 删除在抽屉内完成（弹窗在抽屉之上）；`Esc` / 点遮罩关闭，焦点回到切换按钮。页面不再有任何常驻侧栏。

### 5.3 聊天列（760 居中）

- `.advisor-page { height: 100dvh; display: flex; flex-direction: column; background: var(--bg); overflow: hidden; }`；页头之后：`.chat-panel { flex: 1; min-height: 0; width: 100%; max-width: 792px; margin: 0 auto; padding: 0 16px; display: flex; flex-direction: column; }`（内容宽 760；`<768` 时 `max-width: 100%`）。
- `.chat-scroll { flex: 1; min-height: 0; overflow-y: auto; padding: 28px 0 12px; }`；消息列 `display: flex; flex-direction: column; gap: 24px;`。
- **用户消息** `.chat-message--user`：`align-self: flex-end; max-width: 78%; padding: 12px 16px; border-radius: 16px 16px 4px 16px; background: var(--surface-3); color: var(--text-1); font-size: 16px; line-height: 26px; white-space: pre-wrap; word-break: break-word;`
- **助手消息** `.chat-message--assistant`：`align-self: stretch; display: flex; flex-direction: column;` 无气泡，直接铺画布。文本消息顶部作者行 `.chat-message__author`：`display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px; line-height: 18px; color: var(--text-3);`（`SafetyCertificateOutlined` 13 `--gold` + `安心保顾问`）。
- 正文 `.md`：16/27 `--text-1`；`p { margin: 0 0 12px }`（末段 0）；`strong { font-weight: 600 }`；`ul/ol { margin: 8px 0 12px; padding-left: 22px }` `li { margin: 4px 0 }`；`a { color: var(--gold); text-decoration: underline; text-underline-offset: 3px }`；行内 `code { background: var(--bg-inset); border: 1px solid var(--line-subtle); border-radius: 6px; padding: 1px 6px; font-size: 13px }`；`pre { background: var(--bg-inset); border: 1px solid var(--line-subtle); border-radius: var(--r-md); padding: 14px 16px; overflow-x: auto; font-size: 13px; line-height: 20px }`；`blockquote { margin: 8px 0; padding: 4px 0 4px 14px; border-left: 2px solid var(--gold); color: var(--text-2) }`；`table { width: 100%; border-collapse: collapse; font-size: 14px }` `th { background: var(--surface-2); color: var(--text-2); font-size: 13px; font-weight: 600; text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line) }` `td { padding: 8px 10px; border-bottom: 1px solid var(--line-subtle); color: var(--text-1) }`；`h1–h4 { font-size: 16px; line-height: 24px; font-weight: 600; margin: 16px 0 8px; color: var(--text-1) }`。
- **来源 chip** `.source-list`：`display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 0; padding: 0; list-style: none;`；`.source-chip`（`<button type="button">`）：`display: inline-flex; align-items: center; gap: 6px; height: 28px; max-width: 260px; padding: 0 10px; border-radius: var(--r-sm); background: var(--surface-2); border: 1px solid var(--line-subtle); font-size: 12px; line-height: 18px; color: var(--text-2);`（`FileTextOutlined` 12 `--text-3`，文字单行省略）；hover `border-color: var(--gold-line-strong); color: var(--gold);`。点击仍打开 `clause-source-detail` 弹窗（深色 modal 宽 720：标题 16/600、路径 13 `--text-3`、正文 14/22 `--text-1`，`max-height: 60vh; overflow-y: auto`）。

### 5.4 欢迎态与三个建议问题

- `.chat-empty`：`min-height: 100%; display: flex; flex-direction: column; justify-content: center; padding: 24px 0;`（放在 `.chat-scroll` 内，空间够时垂直居中，不够时可滚）。
- 徽记 `.chat-empty__mark`：44×44、`border-radius: 12px; background: var(--gold-tint); border: 1px solid var(--gold-line); color: var(--gold); font-size: 20px; display: inline-flex; align-items: center; justify-content: center;`（`SafetyCertificateOutlined`）。
- `<h1>你好，我是安心保智能顾问</h1>`：`margin: 20px 0 0; font-size: 28px; line-height: 36px; font-weight: 600; color: var(--text-1);`
- `<p>` 文案沿用 `告诉我你的年龄、职业、预算和关注的保障类型，我会协助你梳理保险方案。`：`margin: 12px 0 0; max-width: 540px; font-size: 16px; line-height: 26px; color: var(--text-2);`
- 小标 `.chat-empty__label`：`margin: 28px 0 0; font-size: 12px; line-height: 18px; font-weight: 600; letter-spacing: .12em; color: var(--gold);` 文案 `可以这样问我`。
- `.suggestions`（`<div role="group" aria-label="建议问题">`）：`margin: 12px 0 0; display: flex; flex-direction: column; gap: 10px; max-width: 600px;` 每个 `<button type="button" className="suggestion" data-testid={`suggestion-${i}`}>`：`width: 100%; min-height: 52px; padding: 14px 16px; display: flex; align-items: center; gap: 12px; text-align: left; background: var(--surface-1); border: 1px solid var(--line); border-radius: var(--r-md); font-size: 14px; line-height: 22px; color: var(--text-1); cursor: pointer; transition: border-color 150ms, background 150ms;`；`span { flex: 1; min-width: 0; }`；`ArrowRightOutlined` 12 `--gold` `flex-shrink: 0; transition: transform 150ms;`；hover `border-color: var(--gold-line-strong); background: var(--surface-2);` 且箭头 `translateX(2px)`；`disabled={sending}` 时 `opacity: .55; cursor: not-allowed;`。

| # | 建议问题（完整一句，点击即发送） |
|---|---|
| 1 | 30 岁，有医保，每年预算 3000 元，医疗险和重疾险怎么配？ |
| 2 | 刚出生的宝宝，先配哪几类保险？ |
| 3 | 我手里有几份旧保单，帮我看看还缺什么保障。 |

- 行为：点击 → 若 `sending` 忽略；否则把该文案作为本次发送内容，走现有 `sendMessage` 同一路径（建议给 `sendMessage(textOverride?: string)` 加参数，避免 `setInput` 异步竞态）；发送后进入占位三态，欢迎态消失。
- 加载历史消息时：`.chat-loading { flex: 1; display: flex; align-items: center; justify-content: center; }` + 金色 `<Spin />`（保留现有条件顺序）。

### 5.5 六类 SSE 状态与卡片（深色重绘，行为按 interaction-spec v1.1）

| 元素 | 深色规格 |
|---|---|
| 思考 / 工具进度 `.chat-stage` | 13/20 `--text-2`；`display: inline-flex; align-items: center; gap: 8px; min-height: 40px;` 前置金色细圈 spinner（14px 圆环 `border: 2px solid var(--gold-line); border-top-color: var(--gold); animation: spin .8s linear infinite;`）；「正在思考」省略号跳动与四条工具文案映射不变 |
| 审核状态条 `.guard-check` | `position: relative; overflow: hidden; display: flex; align-items: center; gap: 8px; width: 100%; min-height: 40px; padding: 0 14px; border-radius: 10px; background: var(--surface-1); border: 1px solid var(--line-subtle); font-size: 13px; line-height: 20px; color: var(--text-2);` 图标 `SafetyCertificateOutlined` `--gold`；`::after` 扫光：`content: ""; position: absolute; inset: 0; background: linear-gradient(100deg, transparent 20%, rgba(227,178,91,.10) 50%, transparent 80%); transform: translateX(-100%); animation: guard-sweep 1.6s ease-in-out infinite; pointer-events: none;`（`to { transform: translateX(100%) }`）。`.guard-check__slow` 12/18 `--text-3` `margin-top: 6px; height: 20px;`；占位外层 `.stage-slot { min-height: 68px; }` 保证三态切换不推动列表 |
| 转人工卡 `.handoff-card` | `width: min(500px, 100%); background: var(--surface-1); border: 1px solid var(--line); border-left: 3px solid var(--gold); border-radius: 14px; padding: 18px 20px; box-shadow: var(--shadow-2);` 头部 `display: flex; align-items: center; gap: 12px;` 图标盒 36×36 圆 `background: var(--gold-tint); border: 1px solid rgba(227,178,91,.30); color: var(--gold);`（`CustomerServiceOutlined` 16）；`<h3>` 16/24 600 `--text-1`「已为您转接人工顾问」；说明 14/24 `--text-2` `margin-top: 12px`（三类文案沿用）；底部 `margin-top: 16px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; align-items: center; justify-content: space-between; gap: 12px;` 状态胶囊 `display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 10px; border-radius: var(--r-full); background: var(--gold-tint); border: 1px solid var(--gold-line); font-size: 12px; line-height: 18px; color: var(--gold);` 前置 7px 圆点 `--gold` + 呼吸 `box-shadow: 0 0 0 0 rgba(227,178,91,.45)` → `0 0 0 6px rgba(227,178,91,0)`，1.8s infinite；右侧 note 12/18 `--text-3`「这条消息不会被保存」 |
| 转人工 banner `.handoff-banner` | `margin-bottom: 10px; min-height: 36px; padding: 8px 12px; display: flex; align-items: center; gap: 8px; border-radius: 10px; background: var(--gold-tint); border: 1px solid rgba(227,178,91,.30); font-size: 13px; line-height: 20px; color: var(--gold);` 文案沿用 |
| 方案确认卡 `.plan-interrupt` | `width: 100%; background: var(--surface-1); border: 1px solid var(--line); border-radius: var(--r-lg); padding: 20px 22px; box-shadow: var(--shadow-1);` 标题 16/24 600 `--text-1`；`.plan-items { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; }`；`.plan-item { background: var(--surface-2); border: 1px solid var(--line-subtle); border-radius: var(--r-md); padding: 14px 16px; }` 商品名 14/22 600 `--text-1`、meta 12/18 `--text-3`、价格 Georgia 20 `--gold`；`去投保` 用 `.btn--outline-gold`（高 34、13px、`padding: 0 14px`、圆角 8）；`.plan-actions { margin-top: 16px; display: flex; justify-content: flex-end; gap: 10px; }` 拒绝按钮 `.btn--default`（高 40、`padding: 0 18px`），`确认方案` `.btn--gold`（高 40、`padding: 0 20px`） |
| 产品状态胶囊 `.product-status` | `display: inline-flex; align-items: center; height: 24px; padding: 0 8px; border-radius: var(--r-full); font-size: 12px; line-height: 18px; border: 1px solid;` 进行中 / 已选：`--gold` + `--gold-tint` + `--gold-line`；已完成：`--success` + `--success-bg` + `--success-line`；待处理：`--warning` + `--warning-bg` + `--warning-line`；`.product-status-note` 12 `--text-3` |
| 附加产品 `.additional-products` | 小标 12/18 600 `--text-3` `letter-spacing: .06em`；`.additional-product-grid { margin-top: 10px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }`（`<768` 单列）；`.additional-product-card { display: flex; gap: 12px; padding: 12px; background: var(--surface-2); border: 1px solid var(--line-subtle); border-radius: var(--r-md); }` hover `border-color: var(--line-strong)`；图 72×72 圆角 8 `flex-shrink: 0`；标题 14/20 600 `--text-1` 2 行截断；承保 12/18 `--text-3`；价格 Georgia 20/26 `--gold`；查看按钮 `.btn--outline-gold` 高 30、13px |
| 保单卡 `.policy-card` | `background: var(--surface-2); border: 1px solid var(--line-subtle); border-radius: var(--r-md); padding: 14px 16px;` 网格 2 列 `gap: 10px`（`<768` 单列）；顶行 `display: flex; justify-content: space-between; gap: 8px;` 标题 14/22 600 `--text-1`；字段 标签 12/18 `--text-3` + 值 13/20 `--text-1` |

### 5.6 Composer（聊天输入）

- `.chat-composer-wrap`：`padding: 8px 0 12px; padding-bottom: calc(12px + env(safe-area-inset-bottom)); flex-shrink: 0;`
- `.chat-composer`：`display: flex; align-items: flex-end; gap: 8px; padding: 8px 8px 8px 14px; background: var(--surface-2); border: 1px solid var(--line-strong); border-radius: var(--r-lg); transition: border-color 150ms, box-shadow 150ms;` `:focus-within { border-color: var(--gold); box-shadow: 0 0 0 3px var(--gold-ring); }`
- `Input.TextArea`（`variant="borderless"`、`autoSize={{ minRows: 1, maxRows: 4 }}`）：`font-size: 16px; line-height: 24px; color: var(--text-1); background: transparent; padding: 10px 0; min-height: 44px; resize: none;`（覆盖：`.chat-composer .ant-input { background: transparent; border: 0; box-shadow: none !important; padding: 10px 0; }`、`.chat-composer .ant-input::placeholder { color: var(--text-3); }`）。`onPressEnter`（Enter 发送、Shift+Enter 换行）与 `disabled={sending}` 逻辑不变，placeholder 沿用现有长文案。
- 发送 `data-testid="chat-send"`：`<button type="button" className="btn btn--gold btn--send" aria-label="发送">`：`height: 44px; padding: 0 18px; border-radius: 12px; font-size: 14px; font-weight: 600; gap: 6px; flex-shrink: 0;` `SendOutlined` 14 + 文字 `发送`；`disabled={sending}` 走 `.btn--gold:disabled`（底 `--surface-3`、字 `--text-3`）。
- `.composer-hint`：`margin-top: 8px; display: flex; justify-content: space-between; gap: 12px; font-size: 12px; line-height: 18px; color: var(--text-3);` 左 `Enter 发送 · Shift+Enter 换行`，右 `回答仅供参考，以保险合同为准`；`<768` 隐藏左句、保留右句。
- 重命名弹窗 / 拒绝理由弹窗：沿用现有 antd `Modal`（`Input` / `Input.TextArea`、`okText` / `cancelText`、`okButtonProps={{ disabled: !rejectReason.trim() }}` 与提交逻辑不变），套 §7 通用深色 modal 样式；`<768` 同 §7 底部抽屉化。

---

## 6. 申请页（`/apply`）

### 6.1 结构

```
┌ header 60：◆安心保/投保流程                    用户名  [← 返回顾问] ┐
│              （画布 + 顶部居中淡金径向光晕）                             │
│             ┌── 卡片 760 居中，padding 36 40 32，圆角 20 ──┐            │
│             │ ────── 顶部 1px 金色渐隐光丝 ──────           │            │
│             │ 投保申请（12/600 金，.12em）                  │            │
│             │ 确认投保               28/36 600              │            │
│             │ 当前产品  [ 产品 ID：p12 ]  13 弱字 chip       │            │
│             │ 投保以页面流程为主，顾问负责解释…  14/22 次     │            │
│             │ ┌ 步骤条 5 步（凹槽底，圆角 14，padding 18 20）┐ │            │
│             │ │ ●───●───○───○───○   32px 圆点 + 13 标题     │ │            │
│             │ └───────────────────────────────────────────┘ │            │
│             │ ────────────── 1px 分隔线 ───────────────────  │            │
│             │ 客户告知                20/28 600              │            │
│             │ 演示版本暂不填写本步骤内容…  14/22 次           │            │
│             │                            [上一步]  [下一步]  │            │
│             └──────────────────────────────────────────────┘            │
└────────────────────────────────────────────────────────────────────────┘
```

- 页面 `.apply-page { min-height: 100dvh; display: flex; flex-direction: column; background: radial-gradient(700px 300px at 50% -80px, rgba(227,178,91,.07), transparent 70%), var(--bg); }`
- 页头 `.apply-header`：与 §5.2 顾问页头同构（高 60、`grid 1fr auto 1fr`），品牌 `<small>投保流程</small>`，右侧用户名 + `返回顾问` ghost 按钮（`ArrowLeftOutlined`，`onBack`）。`<768` 规则同顾问页头。
- `.apply-shell { flex: 1; display: flex; justify-content: center; align-items: flex-start; padding: 48px 24px 64px; }`
- `.apply-card`（`data-testid="apply-card"`）：`position: relative; width: min(760px, 100%); background: var(--surface-1); border: 1px solid var(--line); border-radius: var(--r-xl); padding: 36px 40px 32px; box-shadow: var(--shadow-2);` 顶部光丝 `::before { content: ""; position: absolute; top: 0; left: 40px; right: 40px; height: 1px; background: linear-gradient(90deg, transparent, var(--gold-line-strong), transparent); }`
- 卡头：
  - `<p class="eyebrow">投保申请</p>`（同 §4.2 眉标）；
  - `<h1>确认投保</h1>`：`margin: 10px 0 0; font-size: 28px; line-height: 36px; font-weight: 600; color: var(--text-1);`
  - meta 行：`margin-top: 8px; display: flex; align-items: center; gap: 8px; font-size: 13px; line-height: 20px; color: var(--text-3);` 文案 `当前产品` + `<code class="apply-meta__id">产品 ID：{productId}</code>`（`background: var(--surface-2); border: 1px solid var(--line-subtle); border-radius: 6px; padding: 2px 8px; font-family: inherit; font-size: 13px; color: var(--text-2);`）；无 `product_id` 时 code 文案 `未选择产品`。**可见文本 `产品 ID：{productId}` 必须保留**（现有页面与检查依赖它）。
  - 引导文：`<p class="apply-lead">投保以页面流程为主，顾问负责解释条款、填写项和注意事项。</p>`，`margin: 12px 0 0; font-size: 14px; line-height: 22px; color: var(--text-2);`
- **步骤条** `.apply-steps`（`data-testid="apply-steps"`）：`margin-top: 28px; padding: 18px 20px; background: rgba(11, 20, 36, .55); border: 1px solid var(--line-subtle); border-radius: 14px;` 继续用 antd `<Steps current={paid ? APPLICATION_STEPS.length : currentStep} items={APPLICATION_STEPS} />`（5 步、图标、`current` 逻辑不变），CSS 覆盖：
  - 节点圆 `.ant-steps-item-icon`：32×32、`background: var(--surface-2); border-color: var(--line-strong);` 图标 14 `--text-3`；标题 `.ant-steps-item-title` 13/20 `--text-3`；
  - 当前 `.ant-steps-item-process`：icon `background: var(--gold-tint); border-color: var(--gold);` 图标 / 数字 `--gold`；标题 `--text-1` 600；
  - 已完成 `.ant-steps-item-finish`：icon `background: var(--gold); border-color: var(--gold);` 图标 `--on-gold`；标题 `--text-2`；
  - 连接线 `.ant-steps-item-tail::after`：`background: var(--line-subtle) !important;` 已完成段 `background: var(--gold-line) !important;`
- **步骤内容** `.apply-body`：`margin-top: 24px; padding-top: 24px; border-top: 1px solid var(--line-subtle);` `<h2>` 20/28 600 `--text-1`；说明 `<p>` 14/22 `--text-2` `margin-top: 8px`；Alert `margin-top: 16px`（深色语义 Alert）。
- **操作区** `.application-actions`：`margin-top: 28px; display: flex; justify-content: flex-end; align-items: center; gap: 10px;` `上一步` = `.btn--default` 高 44、`padding: 0 20px`、`margin-right: auto`；`下一步` / `支付` = `.btn--gold` 高 44、`padding: 0 24px`（支付带 `PayCircleOutlined`、`loading={paying}`、`disabled={!planId || !itemId}` 条件不变）。
- **成功态** `.apply-success`：`text-align: center; padding: 12px 0 8px;` `CheckCircleFilled` 48 `--success`；`<h2>` 20/28 600 `margin-top: 14px`「投保成功」；`<p>` 14/22 `--text-2` `margin: 8px auto 0; max-width: 420px;`（现有说明文案不变）；步骤条 `current={5}` 全为金色勾。
- 三档：1440 / 960 —— 卡片 760 居中、padding 36 40 32、步骤条横向；390 —— `.apply-shell { padding: 24px 16px 40px; }`、`.apply-card { padding: 24px 18px 20px; border-radius: var(--r-lg); }`、`.apply-card::before { left: 18px; right: 18px; }`、`.apply-steps { padding: 14px 10px; }`，步骤条走 antd `responsive` 默认（<532px 自动竖向：图标 28、标题 13、项最小高 44、末项无 tail）；`.application-actions` 不换行，`上一步` 自适应宽、主按钮 `flex: 1`。

---

## 7. 登录 / 注册弹窗（深色）与其他弹窗

**通用 Modal 覆盖**（登录弹窗 + 产品详情 + 重命名 + 拒绝理由 + 条款来源）：

```css
.ant-modal-mask { background: var(--overlay) !important; backdrop-filter: blur(6px); }
.ant-modal-content { background: var(--surface-1) !important; border: 1px solid var(--line-strong); border-radius: var(--r-xl) !important; box-shadow: var(--shadow-pop) !important; padding: 28px 28px 24px !important; }
.ant-modal-close { top: 14px !important; inset-inline-end: 14px !important; width: 32px; height: 32px; border-radius: 8px; color: var(--text-3) !important; }
.ant-modal-close:hover { background: var(--surface-2) !important; color: var(--text-1) !important; }
.ant-modal-title { font-size: 16px !important; line-height: 24px !important; font-weight: 600 !important; color: var(--text-1) !important; }
```

**登录弹窗**（沿用 `<Modal className="auth-modal" width={420} centered title={null} footer={null} destroyOnHidden maskClosable={!submitting} ...>` 与全部现有状态逻辑）：
- 内容区 `.auth-modal .ant-modal-content { padding: 32px 32px 28px !important; }`
- 头部 `.auth-modal__header { text-align: center; }`：
  - 徽记 `.auth-modal__mark`（新增）：44×44、`margin: 0 auto 14px; border-radius: 12px; background: var(--gold-tint); border: 1px solid var(--gold-line); color: var(--gold); font-size: 20px; display: inline-flex; align-items: center; justify-content: center;`（`SafetyCertificateOutlined`）
  - `<h2>`：20/28 600 `--text-1`「欢迎来到安心保」；`<p>`：13/20 `--text-3` `margin-top: 6px`「登录后可使用智能顾问服务」
- 过期提示 `.auth-modal__notice`（`notice && !locked`）：`margin-top: 16px; padding: 8px 12px; display: flex; align-items: center; gap: 8px; border-radius: 10px; background: var(--surface-2); border: 1px solid var(--line-subtle); font-size: 13px; line-height: 20px; color: var(--text-2);` 前置 `InfoCircleOutlined` 14 `--gold`；不用红色（沿用交互稿 §0）。
- Segmented「登录 / 注册」：`margin-top: 18px;` 高度 42；通过 §1.7 的 `Segmented` token 得到 `--bg-inset` 轨道 + 金色选中滑块（`color: var(--on-gold); font-weight: 600;`），轨道补 `border: 1px solid var(--line-subtle); padding: 3px; border-radius: 12px;`，滑块 `border-radius: 9px`，未选中 `--text-2` hover `--text-1`，`disabled` 时 `opacity: .55`。
- 表单 `<Form layout="vertical" requiredMark={false}>`：`margin-top: 18px;` 字段间距 16（`.ant-form-item { margin-bottom: 16px }`）；label 13/20 500 `--text-2`（`.ant-form-item-label { padding-bottom: 6px }` `.ant-form-item-label > label { height: auto; font-size: 13px; color: var(--text-2); }`）。
- 输入（用户名 / 邮箱 / 密码 / 确认密码，`Input size="large"`、`Input.Password size="large"`，prefix 图标 `UserOutlined / MailOutlined / LockOutlined` 15 `--text-3`）：高 46、`background: var(--surface-2)`、`border: 1px solid var(--line-strong)`、圆角 10、14px、`--text-1`；hover 边框 `--line-hover`；focus 边框 `--gold` + `box-shadow: 0 0 0 3px var(--gold-ring)`；错误态（`.ant-form-item-has-error` 下的 input / affix-wrapper）边框 `--danger` + `box-shadow: 0 0 0 3px rgba(240,113,103,.18)`；密码眼睛图标 `--text-3` hover `--text-1`。
- 字段错误 `.ant-form-item-explain-error`：12/18 `--danger`、`margin-top: 4px`（`USER_EXISTS` → 用户名下方；`INVALID_CREDENTIALS` → 密码下方并清空密码框、聚焦，逻辑不变）。
- 表单级错误 `.auth-modal__error`：`margin: 4px 0; padding: 8px 12px; border-radius: 10px; background: var(--danger-bg); border: 1px solid var(--danger-line); font-size: 13px; line-height: 20px; color: var(--danger);`
- 提交按钮 `data-testid="auth-submit"`（`<button className="auth-submit" type="submit" disabled={submitting || locked}>`）：`margin-top: 6px; width: 100%; height: 48px; border: 0; border-radius: 12px; background: var(--gold); color: var(--on-gold); font-size: 16px; font-weight: 600; cursor: pointer; transition: background 150ms;` hover `--gold-hover`、active `--gold-press`、`:disabled { background: var(--surface-3); color: var(--text-3); cursor: not-allowed; }`。文案逻辑不变：`请 N 秒后再试` / `提交中…` / `登录` / `注册并登录`。
- 429 说明条 `data-testid="auth-lock-hint"` `.auth-modal__lock-hint`（`locked` 时）：`margin-top: 10px; padding: 8px 10px; display: flex; align-items: center; justify-content: center; gap: 6px; border-radius: 8px; background: var(--surface-2); border: 1px solid var(--line-subtle); font-size: 12px; line-height: 18px; color: var(--text-3);` 前置 `ClockCircleOutlined` 12；文案 `尝试次数过多，请稍后再试`。
- 行为沿用：打开时重置错误、只保留上次用户名；切 tab 保留用户名；`submitting` 时表单禁用、按钮「提交中…」、`maskClosable={!submitting}`；429 为独立状态（按钮禁用倒计时、说明条、不清空用户名、输入框保持可编辑、`retryAfterSeconds ?? 60`、归零恢复）；`USER_EXISTS` / `INVALID_CREDENTIALS` 落点不变。
- **<768**：底部抽屉化 —— `.ant-modal-wrap { display: flex; align-items: flex-end; }`、`.ant-modal { top: 0; margin: 0 !important; max-width: 100% !important; width: 100% !important; padding: 0 !important; }`、`.auth-modal .ant-modal-content { border-radius: var(--r-xl) var(--r-xl) 0 0 !important; border-left: 0; border-right: 0; border-bottom: 0; padding: 28px 20px calc(24px + env(safe-area-inset-bottom)) !important; max-height: 92dvh; overflow-y: auto; }`

**启动骨架**（`booting`，`.auth-boot`，保留 `aria-label="正在恢复登录状态"`）：`height: 100dvh; display: flex; flex-direction: column; align-items: center; justify-content: center; background: var(--bg);` logo 56×56 `border-radius: 16px; background: var(--gold-tint); border: 1px solid var(--gold-line); color: var(--gold); font-size: 26px;` + `<strong>安心保</strong>` 20/28 600 `--text-1` `letter-spacing: .06em; margin-top: 14px;` + 进度条 `margin-top: 18px; width: 120px; height: 2px; border-radius: var(--r-full); background: var(--surface-2); overflow: hidden;` 内部 `width: 40%; background: var(--gold); border-radius: inherit; animation: boot-slide 1.2s ease-in-out infinite;`（`from { transform: translateX(-100%) } to { transform: translateX(250%) }`）。

---

## 8. DOM 语义与可访问名（不可改的约定）

| 项 | 要求 |
|---|---|
| Landmark | 每页 `<header>` → `<main>` → `<footer>`（首页）；`<aside aria-label="在售数据与顾问能力">`（hero 面板）；抽屉内 `<aside aria-label="会话记录">`；`<nav aria-label="主导航">` |
| 标题层级 | 每页唯一 `<h1>`：首页 hero 标题 / 顾问欢迎态标题（有消息后欢迎态消失，聊天区不另设 h1）/ 申请页「确认投保」；分区 `<h2>`；卡片 `<h3>` |
| 可访问名保留 | 让顾问帮我选、咨询顾问、查看详情、关闭、重新加载、登录、退出、返回商城、返回顾问、新建咨询、上一步、下一步、支付、发送、注册并登录、确认方案（方案确认卡现有按钮文案不变）、重命名会话、删除会话、关闭会话记录 |
| 控件角色 | 动作一律 `<button type="button">`（提交用 `type="submit"`）；导航一律 `<a href>`；不写 `div onClick`；图标按钮必须有 `aria-label`；分类筛选 `role="radiogroup"` + `role="radio" aria-checked`；线程切换 `aria-haspopup="dialog" aria-expanded`；当前会话行 `aria-current="true"` |
| 表单 | 沿用 antd `<Form>` 的 label 关联；登录弹窗输入保留 `autoComplete="username|email|current-password|new-password"` 与用户名 `autoFocus` |
| 现有文案不变 | 产品加载失败 / 该类型暂时没有可展示的产品 / 正在加载 / 共 N 款产品 / 投保五步标题（保费试算、客户告知、健康告知、保单信息、确认支付）/ 申请页说明与错误提示 / 欢迎语 / handoff 三类说明 / 免责声明 |
| 测试钩子（新增 `data-testid`） | 首页：`hero` `hero-ask-input` `hero-ask-submit` `hero-stats` `hero-panel` `category-bar` `product-row-{id}` `home-steps`；顾问页：`thread-switch` `thread-drawer` `suggestion-0/1/2` `chat-scroll` `chat-composer` `chat-send` `guard-check` `handoff-card`；申请页：`apply-card` `apply-steps`；登录：`auth-modal` `auth-submit` `auth-lock-hint` |

**建议的组件拆分**（可按开发者习惯调整）：`components/AppHeader.tsx`（brand + nav + 右侧插槽）、`components/ProductRow.tsx`、`components/ThreadDrawer.tsx`、`components/ChatMessage.tsx`、`pages/HomePage.tsx`、`pages/AdvisorPage.tsx`、`pages/ApplicationPage.tsx`、`modals/AuthModal.tsx`；`MarkdownMessage.tsx` 保留职责，只换 class 与深色样式。

---

## 9. 行为保持清单（重写后逐条不回归）

**首页 / 全局**
- 启动先静默 `restoreSession()`，期间只渲染启动骨架，不闪登录框；失败才视为未登录。
- 未登录点「登录」→ 弹登录弹窗；登录成功关弹窗、页头换「用户名 + 退出」。
- 未登录点 hero 提交或产品详情「咨询顾问」→ 弹登录弹窗，登录成功后进 `/advisor`；若带了提问草稿，`/advisor` 预填输入框且**不自动发送**（草稿读取后立即从 sessionStorage 移除，刷新不重复出现）。
- 已登录点 hero 提交 → 直接进 `/advisor`（有草稿则预填）。
- 访问 `/advisor`、`/apply` 未登录：弹登录弹窗（`initialAuthOpen`），不丢原 url。
- 会话过期 401：清 session、`authNotice='登录已过期，请重新登录'` 回首页并弹窗，提示显示在弹窗头部下方（中性说明条，非红色）。
- 退出：`logoutAccount()` → 回首页；在 `/advisor`、`/apply` 上退出回到 `/`。
- 产品列表按分类请求 `listProducts(category, signal)`，切分类 abort 上一次请求；加载骨架、失败 Alert + 「重新加载」、空态、计数文案一致。
- 产品详情弹窗字段与顺序不变：描述、承保公司、保险类型、适合人群、保费参考（`¥X 起/年`）、产品亮点列表；图失败回退类别文字；亮点只展示前 2 条；「适合人群」保留。
- 分类筛选仍为 全部 / 医疗险 / 重疾险 / 寿险 / 意外险（文案不变）。
- hero 统计取全部在售数据（首次 `all` 结果缓存），不随分类筛选跳动；加载中 / 失败显示 `—`。

**登录 / 注册弹窗**（同 interaction-spec v1.1 §1、§8、§9）
- 登录失败：密码框下方「用户名或密码不正确」，密码清空并聚焦，不出现「用户名不存在」。
- 注册重名：用户名框下方「这个用户名已被注册」并聚焦。
- 429：按钮禁用显示「请 N 秒后再试」逐秒递减；下方中性说明条；用户名不清空；输入框可编辑；归零自动恢复；`Retry-After` 优先、缺省 60 秒；两个 tab 各自独立状态。
- 提交中：表单只读、按钮「提交中…」、连点不发两次请求、不可点遮罩关闭。
- 切换 tab 保留用户名；关闭重开保留上次用户名、清掉上次错误。

**顾问页**
- 会话：加载 Spin、空态、切换、新建、重命名（回车保存 / 空值禁用）、删除（Popconfirm 确认）全部保留；当前会话高亮；新建后切到新会话。
- 消息：用户乐观上屏；助手占位三态互斥（思考 / 工具进度 / 审核条）；8 秒后才出「合规核查较慢，请稍候」；最终回复整段一次出现、无逐字动画；占位切换不推动消息列表。
- `handoff`：移除乐观用户气泡（淡出 150ms）、渲染 handoff 卡（按 `category` 取三类文案之一）、显示等待 banner、被拦截内容不落库不显示原文；卡片出现后输入仍可用。
- 输出被拦截（合规兜底话术）：按普通助手文本渲染，无卡片、无特殊标记。
- 来源引用：`source-list` 渲染，点击打开条款来源详情弹窗。
- `interrupt`：方案确认卡（计划项、产品状态、去投保跳 `/apply?product_id=&plan_id=&item_id=`、确认方案 `approve`、调整一下 → 拒绝理由弹窗 → `reject` 带 `reason`）；拒绝理由被护栏拦截时仍走 `handoff` 替换方案卡。
- `additional_info`：附加产品 / 名下保单卡片渲染，去投保、查看等按钮行为不变。
- Enter 发送、Shift+Enter 换行；`sending` 时输入禁用、按钮 loading、不重复发送；发送前自动 refresh 逻辑不变。
- 欢迎态三个建议问题点击即发（`sending` 时禁用）。
- 线程切换按钮与抽屉：`aria-expanded` 同步；切会话 / 新建后抽屉关闭；重命名 / 删除留在抽屉内；Esc、遮罩可关。

**申请页**
- 5 步步骤条、当前步标题与说明、上一步（非首步）、下一步、最后一步「支付」调 `markPlanItemInsured(planId, itemId)`；`paying` loading、`paid` 成功态（步骤条全完成 + 投保成功）；失败错误 Alert，401 走 `onSessionExpired`；缺 `plan_id` / `item_id` 时显示警示 Alert 且支付按钮禁用。
- 「返回顾问」回 `/advisor`。

---

## 10. 验收清单（评审按此逐条打勾）

**构建与 token**
- `npm run build`（`tsc -b && vite build`）通过；无新增 npm 依赖。
- `styles.css` 的颜色值全部来自 §1.1；允许的例外只有：token 定义处、`rgba(227,178,91,…)` 系金描边 / 光晕、`rgba(4,9,18,…)` 遮罩、hero 两个装饰径向（含 `rgba(56,104,180,.12)`）、图片 fallback 渐变 `#1A2B48 → #0E192B`、骨架高光 `#22344F`、滚动条 hover `#2A3F62`。
- 全站 `font-size` 只出现 12/13/14/16/20/28/44（antd 图标继承除外）；`font-family` 只用 `--font-sans` / `--font-num`。
- `main.tsx` 已换 §1.7 的 ConfigProvider（`theme.darkAlgorithm`）；未覆盖 `colorTextLightSolid`；`.ant-btn-primary` 文字为 `--on-gold`。
- 金色只出现在 §1.4 允许的 5 类；无金色大面积底、无金色正文段落，单屏金色填充 ≤ 2。

**1440（截图 1440×900）**
- 首屏：页头 64 + hero（左标题 / 输入框 / 主 CTA；右面板 3 统计数字 + 4 能力）+ 左侧目录栏 `dir-rail` 完整可见（分类横条已作废，见 §4.3）；无横向滚动条。
- 产品长卡三列（图 280 / 信息 / 价格 224），价格 Georgia 金色，按钮金描边；hover 出描边高亮 + 1px 上浮 + 轻阴影；默认无阴影。
- 三步服务带三列、序号 Georgia 金色 44；页脚居中 12 号。
- 顾问页：无常驻侧栏；页头中间线程切换按钮；欢迎态垂直居中 + 三个建议问题；composer 居中 760 固定在底部。
- 线程抽屉：宽 340、左侧滑出、顶部「会话记录」+ 金色「新建咨询」、当前行左侧 3px 金条；切会话后抽屉关闭。
- 申请页：760 卡片居中、顶部金丝、步骤条清晰、主按钮金色、上一步在左。
- 登录弹窗：420 宽、`--surface-1` 深底、金底深字提交按钮、Segmented 选中金底；输入聚焦金色描边 + 3px 光晕。

**960（截图 960×800）**
- hero 两列（右面板 340），h1 为 28；输入框与主 CTA 同行；统计数字 28 不换行。
- 产品长卡 220 / 1fr / 188，信息不溢出（描述 2 行截断、亮点 chip 可换行）；三步带仍三列。
- 顾问页聊天列 760 居中；抽屉左侧覆盖；composer 与消息列同宽。
- 申请页卡片 760 居中、步骤条 5 步横向可读，不折行不裁切。
- 登录弹窗 420 居中；无横向滚动条。

**390（截图 390×844）**
- 页头 56、导航隐藏、登录 / 退出可见可点；hero 单列：h1 28、输入框整宽、CTA 整宽在输入框内下方、信任条换行；统计面板在 CTA 之后，三数字一行、能力 2×2（说明隐藏）。
- `dir-rail` 变顶部横向滚动条并吸顶、可横向滑动、无页面横向滚动；右侧有滚动渐隐提示。
- 产品卡左图 112 + 右信息，价格行独占底部一行（价格左、查看详情右），亮点 chip 隐藏，标题 / 描述不溢出。
- 三步带单列，序号 28 在左、标题与说明在右。
- 顾问页：线程切换按钮 ≤150 宽；建议问题整宽；composer 不溢出、发送按钮图标化（仍需 `aria-label="发送"`）；handoff 卡 / 方案卡 100% 宽；抽屉 86vw。
- 申请页：卡片 padding 24 18、步骤条竖向、按钮同排不溢出。
- 登录弹窗为底部抽屉（仅顶部圆角、宽 100%、可滚动），429 文案与说明条可见。

**行为与可访问性**
- §9 全部勾选；`docs/interaction-spec.md` §9 的验收项在深色样式下同样通过。
- 键盘：Tab 依次到达页头 → hero 输入 → 主 CTA → 分类 tab → 卡片按钮；焦点可见（金色 outline）；Esc 关闭弹窗 / 抽屉。
- `prefers-reduced-motion: reduce` 下无扫光、无呼吸、无位移动画。

---

## 11. 给 Developer 的执行顺序

1. 替换 `styles.css` 顶部 `:root` 为 §1.1；`main.tsx` 换 §1.7 的 ConfigProvider（`theme.darkAlgorithm`）；全局基础（body、focus、滚动条、按钮 / 输入 / Alert / Modal 公共类）。
2. 公共页头 + 首页：hero（含提问框 → 草稿传递）→ 分类横条 → 横向产品长卡 → 三步服务带 → 页脚。
3. 顾问页：页头线程切换按钮 + 抽屉（迁移原有线程增删改查）→ 760 聊天列 + 欢迎态三建议 → 消息 / 来源 / 占位三态 / handoff 卡 / 方案确认卡 / 附加产品 / 保单卡深色化 → composer。
4. 申请页：卡片 + 步骤条 + 按钮。
5. 登录弹窗 + 启动骨架 + 其余弹窗深色化。
6. `npm run build`，在 1440 / 960 / 390 下按 §10 截图逐条核对，再对照 §9 点一遍行为。

---

## 12. 与在写实现的 token 对齐（按 20:55 的 `theme.css` 对过）

Developer 已在 `src/theme.css` 落了同方向的 token（`--bg #0b1424`、`--gold #e3b25b`、`--on-gold #0b1424`、字号 12/13/14/16/20/28/44、Georgia）。两套命名不必合并，**只要值满足下表即可**：

| 项 | 规范值（本文档） | 在写实现 | 结论 |
|---|---|---|---|
| 画布 / 金 / 金上文字 | `#0B1424` / `#E3B25B` / `#0B1424` | 相同 | ✅ 保持 |
| 表面 1 / 2 / 3 | `#121D31` / `#18263E` / `#1F3050` | `#111c2e` / `#16233a` / `#1c2b45` | ✅ 等价可接受（层级次序一致即可，同一页不混用两套） |
| 文字 1 / 2 | `#F4F1E8` / `#B8C4D6` | `#f5f1e8` / `#c9d2df` | ✅ 可接受 |
| 文字 3 | `#8C9BB0` | `#7e8aa0` | ⚠️ **需改**：`#7e8aa0` 压在 `--surface-3 #1c2b45` 上只有 **4.07:1**（< 4.5）。换成 `#8C9BB0`（5.02 / 5.56 / 6.04）或 `#8f9db3` |
| 语义 danger / success | `#F07167` / `#52C08A` | `#f08a6e` / `#6fd3a0` | ✅ 可接受（对比度均 ≥ 5.7） |
| 警告 / 提示 | `#F0A93B` / `#6FB1F5` | 未定义 | 用到 Alert 时按规范补 token，不直接用 antd 默认亮色 |
| 圆角 xl / 版心 | 20 / 1160 | 22 / 1120 | ✅ 可接受，文档与实现择一即可 |
| 字号阶梯 | 12/13/14/16/20/28/44 | 相同 | ✅ |

**结构项（不可偏离，与 §4–§7 一致）**
1. 顾问页**不设常驻侧栏**：页头中间放会话切换按钮，点开左侧 340 宽抽屉（`ThreadRail.tsx` 若是常驻栏需改为抽屉形态；行内样式、重命名 / 删除 / 新建 / 切换行为原样迁移）。
2. 首页 hero 的提问输入框与「让顾问帮我选」主 CTA 合并为一个表单；右侧为「3 个在售统计 + 4 条顾问能力」面板；hero 必须深色（画布 + 金色径向光晕）。
3. 产品为单列横向长卡：图 280（960 档 220、390 档 112 左图）/ 信息 / 价格 224（960 档 188），价格 Georgia 金色，细节按 §4.4。
4. 申请页居中卡片 760 + 顶部金丝 + 五步步骤条（§6）。
5. 登录弹窗按 §7 深色（金底深字提交、Segmented 选中金底、429 中性说明条）。
