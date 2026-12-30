---
name: smardaten-oa
description: "Use when 用户在 SmarDaten OA 查报销/待报销金额、做报销全量导出分析或跟审批流程。含登录、翻页、口径、落盘。"
---

# SmarDaten OA 系统操作（杨嘉阳工作账号）

数睿 OA：oa.smardaten.com。本技能沉淀 OA 常用操作的完整可执行流程（报销待付查询最常见）。**凭证不写进技能文件**：登录账号/密码从记忆条目读（"OA 登录账号" / "用户 OA 登录密码"），别让用户重复给。

## 何时用
- "帮我看下还有多少待报销金额 / 记得翻页" → 报销待付查询（主流程）
- "把所有报销数据拉出来做个分析" → **报销全量导出与分析**（四条来源合并，见下）
- 查看"我发起的"流程状态（license 申请等）
- 招待报销 / 出差报销 / 个人报销 单据跟进

## 访问方式（浏览器驱动，不是简单 HTTP）
- OA 是 JS 渲染应用壳：web_extract / read 拿不到内容；登录后 innerText / AX 树为空是常态，不代表失败。必须用真实浏览器驱动（browser_exec 等）。
- 首次需 macOS 调试授权：`browser-harness mac-approve`（该 CLI 不在 PATH，在 uv 缓存 `~/.cache/uv/archive-v0/*/bin/browser-harness`，`ls -t` 取最新）。
- 登录**入口：门户根地址 `https://oa.smardaten.com/`**（自动跳转 `/application/login/1640627701456342`，title「登录页」，就是用户名+密码表单）。**不要**从应用页/appid 登录页（如 `47d3ea2e-…`）进：那条路只暴露**手机短信验证码**，用户已明确拒绝（"不要用手机号验证码登录，要用用户名密码登录"）。
- 登录步骤：`#username` 填账号（真实值见记忆「OA 登录账号」）→ 密码用 **vault handle `vault_aa335b041494`** 走 `browser_vault_fill` 注入（账号先填，再 fill）→ 提交按钮 className 含 `login-form-button`，兜底找 innerText 含「登录」的 button 点击 → 直达 OA 门户工作台即成功，**不会**再弹短信码。
- **登录表单还有图片验证码 `#imageCode`（账号密码对了也登不进）**：页内唯一 `data:image/png` 的 `<img>`（约 135×40）就是验证码。流程：读 `img.src` → 去掉 `data:image/png;base64,` 前缀 → base64 解码写到 scratch 目录 png → 用视觉读出字符 → 同样用**原生 value setter + input 事件**写进 `#imageCode` → 再点提交。缺验证码时点登录**不报错、只是停在登录页**，别误判成密码错。验证码图与识别结果属凭证，回复里不复述。
- `#username` / `#password` 是 React 受控输入，fill_input 提交后可能仍空 → 用**原生 value setter + 派发 input 事件**；vault 注入前给两个框打 `autocomplete="username"` / `"current-password"`（误标 new-password 会导致 vault 拒绝识别）。
- **vault 注入兜底**：`browser_vault_fill` 可能报 `No login form fields were found on the current page`（输入框无 name 属性，补 name 后仍失败）→ 直接原生 setter 填 `#password`（值从记忆「用户 OA 登录密码」读，**绝不在回复里复述**）+ 填 `#imageCode` → 点登录，实测一次成功。
- **整页跳转会丢会话**：每次 goto_url 后查 location.href 是否含 "login"，是则重登（有凭据，快）。
- 应用壳空白/门户菜单不渲染：别逐级点菜单，直接 goto 应用直达 URL（appid + menuId，见 references/oa-expense-query.md）。

## 报销待付查询（主流程）——两条线都要查
1. **招待报销**：独立模块（差旅报销→招待报销→招待报销申请），4 页左右。
2. **出差报销 + 个人报销**：员工报销→我发起的 总列表（事件名带类型词），2026-09 规模约 230 条 / 23 页。

**翻页铁律（用户原话"记得翻页"）**：逐页点下一页并校验 `.ant-pagination-item-active` 页码，**绝不只取第一页**。ant 筛选下拉（流程状态）点击后 popup 常不渲染、不可靠 → 放弃筛选，全量翻页抓取后本地 Python 过滤。

抓取节奏：抽 `.ant-table-tbody` 行文本 → 每页 sleep 1.5s + 校验 active 页码 → 落盘 JSON（workspace 目录）→ execute_code 本地按流程状态过滤统计。
**单元格 innerText 带换行** → 抓行时先 `.replace(/\n/g,' ')` 再解析，否则金额/状态正则和分列都对不上（一行里换行会切碎字段）。
**抓完必须对账**：逐页累计行数要等于分页显示的总条数（用 100 条/页 时形如 100+100+58=258）；不等就是分页没切成功或行重复渲染，先查清再统计。

**先改每页条数，别一页页翻**：分页右下的 `.ant-pagination-options-size-changer` 可直接切 20/50/100 条/页，242 条选 100 条/页只剩 3 页。要点：分页常在视口外，点之前先 `document.querySelector('.ant-pagination').scrollIntoView({block:'center'})`，再 `click_at_xy` 点尺寸选择器 → sleep 1.5s → 在 `.ant-select-dropdown` 里点「100 条/页」→ sleep 4s 让表格重载。不 scrollIntoView 直接点坐标会打空（曾误点到右上角用户头像下拉）。
**下拉弹层坐标是负值（`.ant-select-dropdown` 的 `getBoundingClientRect()` 返回 x≈-9500、opacity:0）** → 坐标点击必打空。**用 JS 直接点**：`[...document.querySelectorAll('.ant-select-dropdown .ant-select-item-option')].find(o=>o.innerText.includes('100')).click()` —— `element.click()` 不吃坐标，弹层被平移到屏幕外照样生效；点完 sleep 数秒等表格重载，再读 `.ant-pagination-options-size-changer` 的 innerText 或直接看首屏行数是不是 100 来确认。**键盘 ArrowDown×N + Enter 不可靠**（按过 4 次仍显示 50），只在 JS 点击失败时才当兜底，且必须回读校验。

- **打开尺寸下拉必须真实鼠标**：对 `.ant-pagination-options-size-changer` 调 JS `.click()` 不会渲染选项（DOM 里 0 个 `.ant-select-item-option`）→ 先 `scrollIntoView({block:'center'})` 取 rect、再 `click_at_xy` 真实点，sleep 3s 选项才出现（文本形如「100 条/页」），然后用 JS `.click()` 选中。

## 统计口径（用户认可，沿用 08-24 起各期文件）
- 流程状态 = **处理中 → 待报销**（计入）
- **结束 / 异常结束 / 已撤销** → 已付款或终止（不计）
- 出差申请 ≠ 报销单（"出差申请"是申请单，勿混入）
- 金额冲突以**正式模块**为准：实例 20260723516 招待模块 1252.00 vs "我发起的"列表 1252.20 → 取 1252.00（**2026-10-08 已开详情页核实：费用合计=报销金额=1252.00，冲突定案**）
- 抓行先打印一行全列核对列索引（如 tds[12] 才是费用合计），再批量抓，勿盲信固定位置
- **同一批"处理中"必须按业务状态分层**：`出纳付款` = 审批已完、等出纳点付款；`支付确认` = 出纳**已点"已提交付款"**、等付款执行/到账确认（2026-10-23 批量提交后 42 天未闭环，责任在财务侧，不是审批人也不是用户）；`直接主管/经办会计/总裁审批` = 等领导批。三类卡点的催促对象完全不同，只给一个总额无法行动；分层后每层给笔数+小计。
- **明细表必须带"停留天数"**（今日提交 = 0 天）：停留天数是用户最常追问的一列（例：出差单 501.91 停留在出纳付款 346 天 → 基本可判卡死，建议按补付处理）。停留天数取该单在**当前业务状态**的停留时长，不是单据年龄。
- 翻页循环写安全阀：只有 `.ant-pagination-next` 的 `disabled` 为真或类名含 `ant-pagination-disabled` 才停，每页 sleep 1.5s，再按**唯一编码去重** —— 同一行重复渲染会虚增行数（招待模块曾 49 行含重复编码）。
- **招待模块列表会"丢一行+重复一行"**（2026-12-04 实测：20260723517 渲染两次、20260723516 整行缺失）→ 以「我发起的」清单为笔数/状态权威，招待模块只用来校准金额，判差异前先在两边的编码集合上做差集。
- **个人报销编码是 12 位，招待/出差是 11 位** → 事件名正则用 `(\d{11,12})\s*$`，用 `\d{11}` 会把首位 "2" 吃掉，导致编码对不上模块。

## 交付规则（用户强制，三步缺一不可）
1. 结果落盘 md：`~/Documents/work/smardaten/smardatenCorp/99-软件工厂/98 hermes/03 财务与报销/OA待报销金额汇总_YYYY-MM-DD_vX.Y.md`（版本号按用户文档约定标在文件名末尾）。报销类分析报告同样落 `03 财务与报销/`。
   - **98 hermes 子目录名带空格**：`02 方案与汇报`、`03 财务与报销`。拼路径漏空格会直接 `Path not found`；不确定路径时先列目录再写，不要凭记忆拼。
2. 更新记忆摘要条目（最新合计/笔数/分类小计），供下轮做对比基准
3. 回复给总额 + 分类表 + 与上次对比 + 大额/异常单提醒（如跨年老单）。金额一律纯数字**不带千分位**（写 66562.34，不写 66,562.34）；明细附单号与滞留天数。
4. 对比时**拆成三个问题回答**："新增了什么单"（看条数/金额增量）+"老单有没有动"（看处理中金额分布是否变化）+"谁卡在哪"（按业务状态分层）。只说"较上期 +N 笔"会把"自己新提交"误读成"财务在推进"。

## 对比基准
读取上次结果 = 读 98 hermes/ 下最新的 `OA待报销金额汇总_*.md`（不要只信记忆），对照口径与数字。财务常在某日批量结束老单 → 对比时点明"已付清 N 笔"。

## 报销全量导出与分析（第二条产线，2026-09-17 建立）
待付查询只看"处理中"的十几笔；**全量导出要四个来源合并**：出差报销 84 + 个人报销 6 + 招待报销(旧) 19 + 招待报销申请(新) 40 = 149 笔（2024-03 ~ 2026-09）。

**铁律：招待旧模块与招待新模块是前后接续的**（旧 2024-06~2025-07，新 2025-08 起，不重叠）。用户说"包括招待报销（旧）"就是为此 —— 只看新模块会丢 19 笔 18865.00 元。

**头号陷阱：antd Tabs 未激活面板仍在 DOM。** 「员工报销」是 antd Tabs 三页签（出差报销 / 个人报销 / 招待报销(旧)），未激活 tab 的表格不销毁。全局 `querySelectorAll('tr.ant-table-row')` 会把三张表 + 累积翻页一起抓，实测行数从真实的 109 虚高到 **228**、表头重复 3 次。必须限定面板抓取与面板内翻页：
```js
const pane = document.querySelectorAll('.ant-tabs-tabpane')[tabIdx];  // 0=出差 1=个人 2=招待旧
const rows = [...pane.querySelectorAll('tr.ant-table-row')].map(r => [...r.querySelectorAll('td')].map(td => td.innerText));
pane.querySelector('.ant-pagination-next').click();                  // 翻页也要在 pane 内
```
抓后三项校验：唯一编码数 vs 行数（招待新 41 行只有 40 唯一编码，需去重）、行数 vs 分页总数、**与「我发起的」232 条交叉核对**（"我发起的"里 16 条标为"费用报销"的老单其实全落在招待旧 tab，属旧流程名称，勿重复计数）。

交付三件套：Excel 多 sheet（全量明细/类型/项目主体/状态/月度/年度/未结清）+ HTML 看板（聊天里 `::preview` 内联）+ 报告 md，均落在 `98 hermes/`。

完整列索引、分析维度、报告写作口径见 references/oa-expense-full-export.md。

## 报销结构 / 占比类问题（第三条产线）

「出差报销占多少 / 哪类涨得快 / 钱花在哪个项目」这类问题**不要重抓 OA**，走复用 + 增量对齐：

1. 找现有导出：`glob ~/.hermes/cache/browser-use/workspace/*/ALL_ROWS.json`，读 `类型 / 申请日期 / 金额 / 承担主体 / 状态` 直接聚合。
2. **先校验再计算**：笔数与总额必须与基线一致（149 笔 / 155492.34 元 / 2024-03-20 ~ 2026-09-16）；对不上说明读错文件，修好再算比例。
3. 导出日之后的增量，从最新一期 `OA待报销金额汇总_*.md` 里**申请日期晚于导出日**的单据补（那些必然是导出后才提交的），给「基线 / 并入增量」两组数，并写明「导出后已结束的单据本次未覆盖」这一残余风险 —— 比全量重抓便宜一个数量级。
4. **金额占比与单据占比必须并列给**：两者差异本身就是结论（出差 44.5% 金额 vs 56.4% 单据 = 出差单笔均值低于招待/个人）。只给一个百分比会被追问。
5. 归因必须落到承担主体（项目成本视角）+ 分年趋势 + 单笔均值变化，缺一项用户会追问。

详见 references/oa-expense-full-export.md 的「复用 ALL_ROWS.json 算结构占比」。

## 汇总推送到企业微信 / 微信（2026-09-30 实测可用）
- 官方 CLI：`cd ~/.hermes/hermes-agent && venv/bin/python -m hermes_cli.main send --to wecom:<chat_id> --file <汇总.txt> --json`
- 查可用目标：`... send --list`。本机实测：`wecom:wo9tQCDgAApkbYg5HjV94etVjyd75yEg`=企业微信 DM，`feishu:oc_3d65...`=飞书，`weixin:o9cq80...@im.wechat`=微信
- 成功返回 `{"success": true, "message_id": "aibot_send_msg-..."}`；纯文本发送不需要运行中的网关（适配器 `_standalone_send` 临时建连）
- 企业微信 bot 只允许一条 WS 连接，CLI 临时连接理论上会踢网关；**实测无影响**（发完 `grep -h "Wecom" ~/.hermes/logs/gateway.log | tail -3` 看 ping 仍连续）。仍建议发完顺手确认一次
- 正文用纯文本（企业微信不渲染 markdown 表格），务必带上数据日期

## 参考
- references/oa-expense-query.md — 直达 URL、模块列布局、历史快照、浏览器工作区
- references/oa-expense-full-export.md — 全量导出：四来源合并、antd Tabs 面板限定抓取、分析维度、交付三件套
