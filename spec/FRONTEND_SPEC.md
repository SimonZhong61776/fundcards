# 前端规范：基金从业「三色卡片」单文件网页

## 0. 交付物（只做这两个文件，写在自己的写作用域 `web/` 内）
1. `web/template.html` —— 最终模板，**单文件、零外链、可离线**。必须包含数据占位：
   ```html
   <script id="card-data" type="application/json">[]</script>
   ```
   我（Lead）会把 `[]` 替换成真实卡片数组后再产出最终 HTML，所以：
   - 该 script 标签必须唯一、id 精确为 `card-data`、内容只有 JSON 数组（不能在数组里写注释）
   - 模板直接打开时（空数组）要显示友好空状态：「题库尚未加载」，不能报错
2. `web/preview.html` —— 同模板内容，但注入 30~40 张示例卡片（覆盖 2 个科目、3 种 type、不同长度答案），用于截图自测。示例卡片内容可自拟，但字段与真实数据结构完全一致。

另可写 `web/NOTES.md`（可选，记录实现要点）。

## 1. 技术约束
- 纯 HTML/CSS/JS，单文件内联，**不允许任何外部请求**：不用 CDN、外链字体、外链图片、框架。图标用内联 SVG 或 emoji。
- 目标浏览器：手机微信内置浏览器（X5/WKWebView）、iOS Safari、Android Chrome、桌面 Chrome/Edge。
  语法保守：可用 const/let/箭头函数/模板字符串，**禁用** `?.`、`??`、顶层 await、可选 catch 绑定；CSS 用标准写法，`100dvh` 前先给 `100vh` 兜底。
- 文件体积控制在 400KB 以内（600 张卡片数据约 150–250KB，UI 部分要精简）。
- 无障碍：按钮 aria-label、`prefers-reduced-motion` 时取消动画。

## 2. 数据格式（由 Lead 注入）
```js
[
  { "id":"s1-0001", "subject":"s1", "chapter":"第一章 金融市场与资产管理",
    "type":"concept", "front":"金融市场的五大构成要素包括哪些？",
    "back":"主体、客体、交易价格、交易方式和交易中介。",
    "explain":"…（可为空）", "src":"《核心考点100条》P2 考点2", "topic":"金融市场构成要素" }
]
```
- `subject`：`s1`=科目一，`s2`=科目二（UI 显示「科目一 / 科目二」）
- `type`：`concept`=🔵概念法条，`number`=🟠数字比例，`process`=🟢流程计算对比
- 卡片可能 500–700 张；`explain`/`topic`/`src` 可能为空字符串，需容错。
- 卡片文字内可能含 `①②③`、中文括号、`≥` 等，渲染时用 `textContent` 或先转义，**不能 innerHTML 注入用户数据**（数据来自本地，但仍要避免 XSS 与排版破坏）。

## 3. 页面结构（手机优先，桌面居中 max-width 720px）
底部导航 4 个 Tab：**学习** / **已会清单** / **统计** / **设置**。

### 3.1 学习页
- 顶部栏：标题「基金从业 · 三色卡片」+ 右侧筛选入口（显示当前筛选摘要，如「科目一·未会」）。
- 当前卡片：
  - 正面（默认）：type 三色小标签 + 题干文字（大字号、居中偏左对齐、行高 1.7）+ 底部提示「轻点卡片查看答案」+ 卡片右上角显示 `src` 小字。
  - 背面：答案（加粗突出）+ `explain`（浅色小字）+ 底部两个按钮：「✓ 已会」和「↩ 移出已会（仅当该卡已会时可点）」。
  - **翻转动效**：CSS 3D `rotateY(180deg)`，500ms cubic-bezier，`backface-visibility:hidden`；点击卡片任意位置正反面互相翻转；翻到背面按钮点击不能触发翻转（`stopPropagation`）。
  - 防误触：`-webkit-tap-highlight-color: transparent`、`user-select:none`、`touch-action:manipulation`。
- 卡片下方控制条：`‹` 上一张、进度 `23 / 480`、`›` 下一张；另外提供「乱序」开关。
- 手势：水平滑动（|dx|>60 且 |dx|>|dy|）切换上一张/下一张；键盘 ← → 切换，空格翻转。
- 「已会」操作：点按钮 → 卡片标记已会并持久化 → 轻提示「已标记为已会 · 撤销」（撤销 5 秒内可点，或提示里给按钮）→ 约 350ms 后自动跳下一张未会卡片。
- 队列规则：学习队列 = 符合当前筛选条件、且（默认）不在已会集合中的卡片。当前筛选下队列为空时，显示完成态：「当前筛选下没有待学卡片，去已会清单看看 / 调整筛选」，并显示今日已学数量。
- 空题库时（模板状态）显示「题库尚未加载」。

### 3.2 筛选（学习页弹出层，底部抽屉式）
- 科目：全部 / 科目一 / 科目二
- 章节：全部 / 按当前科目动态列出（从数据里去重）
- 类型：全部 / 🔵概念法条 / 🟠数字比例 / 🟢流程计算对比（三色圆点）
- 学习范围：未会（默认）/ 已会 / 全部
- 搜索：关键词，匹配 front/back/topic/src
- 筛选即时生效并保存到 localStorage；提供「重置筛选」。

### 3.3 已会清单页
- 顶部：已会数量 / 总卡片数、搜索框、科目筛选、全部展开/收起
- 按章节分组（可折叠），每条显示题干+类型色点+「移出」按钮
- 多选模式：勾选后底部出现「批量移出已会（N）」，确认后移出
- 移出后卡片回到学习队列（筛选为「未会」时可再见到）；每张卡也可单独「移出」
- 空状态：「还没有标记已会的卡片」

### 3.4 统计页
- 数据卡：总卡片 / 已会 / 待学 / 今日已学 / 今日已会 / 连续学习天数
- 每日目标：默认 30 张/天，显示「今日已学 12 / 30」+ 进度条，可在设置里改
- 科目进度：科目一、科目二各一条进度条（已会/该科目总数，百分比）
- 章节进度列表：每章「已会/总数 + 百分比条」，按科目分组
- 最近 7 天学习柱状图（纯 CSS/SVG 绘制，无库）
- 掌握率环形图（可选，SVG 实现即可）
- 预估完成：按最近 7 天日均新增已会数估算剩余天数（无数据时显示「—」）
- 考试倒计时：从设置读取考试日期（默认 `2026-12-01`），显示「距考试剩 N 天」

### 3.5 设置页
- 字号：小 / 中 / 大（影响卡片正文，CSS 变量）
- 主题：浅色 / 深色 / 跟随系统
- 乱序默认开关
- 每日目标（数字输入，默认 30）
- 考试日期（默认 2026-12-01）
- 数据管理：
  - 导出进度：生成 JSON 文件下载；若 `a[download]` 不可用（微信内），退化为弹窗显示 JSON 文本 + 「复制」按钮
  - 导入进度：file input 选择 JSON；不可用时提供文本框粘贴 JSON + 导入按钮
  - 重置进度（二次确认，红色危险按钮）
- 使用说明（3–5 行短文案：点卡翻转、标已会、已会可移出、数据存本机建议导出备份）
- 版本号与卡片总数

## 4. 本地存储（重点）
- key：`fundcards_progress_v1`
- 结构：
  ```js
  { version:1,
    known:{ "<cardId>": 1730000000000 },      // 标记已会时间
    daily:{ "2026-10-22": { "studied":12, "known":3 } },  // studied=当天看过的不同卡片数
    lastSeen:{ "<cardId>": 1730000000000 },   // 可选，最近学习时间
    settings:{ theme:"auto", fontSize:"md", shuffle:false, dailyGoal:30, examDate:"2026-12-01" },
    filter:{ subject:"all", chapter:"all", type:"all", scope:"unknown", q:"" },
    streak:{ lastDate:"2026-10-22", days:3 } }
  ```
- 每次变更立即写入；`localStorage` 读写全部 try/catch。**不可用时**（例如某些浏览器用 file:// 打开被限制）自动退化为内存存储，并在页面顶部常驻黄色提示条：「当前环境无法保存进度，请使用浏览器打开或导出备份」。
- 导出 JSON = 上述对象 + `exportedAt` + 卡片总数；导入时校验 version 与结构，容错：未知卡片 id 忽略并提示。
- 统计规则：今日已学 = 今天翻看过的不同卡片数（首次翻到背面或标记已会都算「学过」）；今日已会 = 今天标记已会的卡片数；连续天数 = 连续有学习记录的日历天数（当天未学则断）。

## 5. 调试/QA 钩子（必须实现）
- 打开时读取 URL 参数：
  - `?view=stats` / `?view=known` / `?view=settings`：直接进入对应 Tab（也支持 hash：`#stats` 等）
  - `?flip=1`：当前卡片直接显示背面
  - `?before=<ISO日期>`：把「今天」虚拟为该日期，便于验证连续天数与 7 天图（可选实现，加简单说明）
- 暴露 `window.__fundcards = { state, cards, markKnown(id), unmark(id), stats(), setFilter(obj), flip(), next(), prev() }` 供自动化 QA 调用；不能影响正常使用。

## 6. 视觉风格
- 柔和浅灰蓝背景 + 白色卡片（深色模式为深灰蓝底 + 深灰卡片），圆角 18–22px，柔和阴影
- 三色：concept `#3b82f6` 蓝、number `#f59e0b` 橙、process `#10b981` 绿（深色模式下保持辨识度，可提高亮度）
- 字体：系统字体栈（-apple-system, "PingFang SC", "Microsoft YaHei", sans-serif）
- 卡片正文手机字号：小 17px / 中 19px / 大 22px（用 CSS 变量）
- 按钮最小点击区 44×44px；底部导航固定，适配 `env(safe-area-inset-bottom)`
- 卡片高度自适应内容，最长答案可在卡内滚动（不撑破屏幕）；页面整体不出现横向滚动

## 7. 自测要求（必须做）
用无头浏览器截图自测，反复迭代到效果满意：
```powershell
# 找浏览器（Edge 或 Chrome 均可）
Test-Path "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
Test-Path "C:\Program Files\Google\Chrome\Application\chrome.exe"
# 截图（手机尺寸）
& "<浏览器路径>" --headless=new --disable-gpu --window-size=390,844 `
  --screenshot="web\_qa\front.png" --virtual-time-budget=2500 `
  "file:///C:/Users/zhong/Desktop/开发项目/DSH基金从业资格考试三色卡片/web/preview.html"
```
至少截 4 张：卡片正面（?flip=0）、卡片背面（?flip=1）、统计页（?view=stats）、已会清单（?view=known），自己 read_image 检查排版后用文字修正。
另需在控制台无 JS 错误（可加 `--enable-logging --dump-dom` 粗查，或直接人工审查代码）。
完成后再用 `send_message` 向 lead 汇报：文件路径、自测截图路径、已知限制。

## 8. 重要边界
- 不要改 `source/`、`data/`、`spec/`、`tools/` 下任何文件
- 不要动工作区根目录的最终 HTML（Lead 负责生成）
- 不要安装任何依赖、不要联网
- 最终交付必须两个文件：`web/template.html`（空数据可运行）与 `web/preview.html`（示例数据）
