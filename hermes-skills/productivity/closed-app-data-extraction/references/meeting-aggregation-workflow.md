# 办公本会议纪要全量汇总流水线（doxent / 读写笔记）

## 适用

用户说"把办公本所有会议内容汇总一下"这类需要**全库**（不是单篇）的场景。单篇看 note 模块即可。

## 前置

- skill: `productivity/doxent`（v1.3.8+），DOXENT CLI 已装，`shared/scripts/doxent_api.py --cli-action login-status` 返回`已登录`。
- 本地 daemon 默认 `http://127.0.0.1:46589`，先查 `/sync/status` 的 `initialSyncPhase` 是否为 `complete`（不是就等同步）。

## 步骤

1. **全量元数据**：`GET /open-model-note/fileList?page=1&pageSize=200`（一次能拿全，实测 23 篇），字段含 id/name/updateTime。
2. **会议判定**：标题 + 正文关键词过滤（会议/纪要/沟通/评审/周会/讨论/对齐/汇报/面试/待协调），不能只看标题——部分会议笔记标题是日期时间（如 `2026-10-10_09_41_47`）。
3. **逐篇取正文**：`GET /open-model-note/file/content?id=<id>`，注意限流，串行 + 0.2s sleep。
4. **落 Markdown**：文件名 `{updateTime日期}_{安全标题}.md`，跳过 <50 字的笔记（多为误录）。
5. **分组提炼**：转写稿总量常达 25 万字，必须 `delegate_task` 并行（每组 1~6 篇、按文件大小配平），要求子代理只输出 JSON：
   `meetings[].{title,date,type,participants,topics,decisions,actions[{item,owner,due}],risks,numbers}`，并强制"只依据原文、不推断"。
6. **机械合成**：用 Python 从子代理 JSON 直接渲染 md（正文不经过模型复述，避免失真），只由人工/模型手写"跨会议主线"和"系统性问题"两章。
7. **去重**：同一场会议常有"录音版 + 纪要版"两份笔记（如 `用友采购对接方案沟通` 69KB + 5.6KB），合并为 1 场并注明。

## 坑

- 子代理返回的 summary 在父上下文里会被截断（head+tail），**必须读** `~/.hermes/cache/delegation/subagent-summary-*.txt` 全文再合成；直接拿截断版会丢决议。
- 文档拼接时最后一个 `---` 会和下一章标题前的 `---` 连成双分隔线，生成后要 `.replace('\n---\n\n\n---\n','\n---\n')`。
- 转写同音错字极多（齐航/启航/秦航、曹晓/曹雪、王佩琪/王佩奇/王培琪、向宇轲/项宇科/向宇科、杨嘉阳/杨佳阳），提炼时按语义归并，汇总文档里要单列"转写质量说明"，不可当成不同的人。
- 日程模块 `/open-model-schedule/overview` 必须带 `startDay` & `endDay`，否则 `{"code":500,"msg":"缺少参数startDay"}`；会议内容基本都在笔记里，日程只是提醒。
- 输出位置：`98 hermes/06 会议纪要/`，文件名带区间与版本号（`办公本会议纪要汇总_20261007-20261026_v1.0.md`）。
