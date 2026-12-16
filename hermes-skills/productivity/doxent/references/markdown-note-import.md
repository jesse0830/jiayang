# 把本地 Markdown 整篇导入 App 笔记

适用：用户要把本地已有的长 Markdown（模板、清单、笔记合卷）变成 App 里可读、可编辑的笔记。

## 步骤

1. **确认服务在线**：`--url "http://127.0.0.1:<port>/open-model-note/health"`。端口取 `doxent-cli --doxent-cli-endpoint` 返回的 `baseUrl`；note / schedule / office 各自端口不同，不要照抄上次的端口。
2. **先找落点目录**：`search?keyword=<主题>` 或 `list?parentId=0` + `fileList`，**优先复用用户已有文件夹**（例如 `MBA`）。不要凭主题新建近义文件夹，会造成重复目录。
3. **清洗正文**（App 不解析 Obsidian 语法）：
   - 剥 YAML front-matter：`re.sub(r'^---\n.*?\n---\n', '', t, count=1, flags=re.S)`
   - 双链降级为纯文本：`re.sub(r'\[\[([^\]]+)\]\]', r'\1', t)`
   - `t.strip()`
4. **拆条**：正文超过约 8000 字符，按一级/二级标题拆成多条笔记——单条更好读也更好改；本地合卷版可保留不动。
5. **建笔记**：`POST /open-model-note/file/create`，body `{"parentId":"<folderId>","name":"<标题>","markdown":"<正文>"}`。长正文写成 `/tmp/body_x.json` 用 `--body-file` 传（避开命令行长度与引号问题；Windows 中文必须走文件或 `--body-encoded`）。
6. **同步 + 校验**：`POST /open-model/sync`（body `{}`）→ `GET /open-model-note/file/content?id=<真id>` → 比对字符数与 3–5 个章节关键词。create 返回的 `local<uuid>` 是临时 id，真 id 要用 `search?keyword=` 取。
7. **清理误建**：`POST /open-model-note/folder/delete`，body `{"id":"..."}`。

## 校验口径

- 字符数一致 + 章节关键词命中即算写入成功。
- **不要**拿某个具体小节编号（如 `A0`/`B7`）当判据：导入后标题常被改写，会误报失败；改用该节里的实义关键词（`万能骨架`、`易错点`、`万能原因`、`图表`）。

## 副作用（要主动告知用户）

- App 笔记会在下一轮导出时落回本地导出目录，文件名形如 `<笔记名> [id前8位].md`。若本地已有一份手写合卷版，会变成三份内容重叠的文件——导入完成后主动问用户是否删掉本地那份。
