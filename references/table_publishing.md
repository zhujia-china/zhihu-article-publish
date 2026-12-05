# 知乎表格发布专论：从"竖杠灾难"到真表格

> 本文是 2026-12-01 两篇文章中招、2026-12-05 三篇文章全部验证成功的经验总结。核心结论只有一句：**知乎 Draft.js 不认 Markdown 表格竖杠，必须粘贴真实 HTML `<table>`。**

## 一、问题现象

写稿时表格用标准 Markdown：

```
| 对比维度 | 传统做法 | 现在的要求 |
|---|---|---|
| 工作重心 | 事后处置 | 事前预防 |
```

本地 md 文件里看着好好的，但**发布到知乎线上后变成一道道竖杠纯文本**，表格完全散架。这是用户明确反馈过、最在意的问题。

## 二、根因

知乎正文编辑器是 Draft.js 富文本。它**不解析 Markdown 语法**：

- `|` 只是普通竖杠字符，`---` 只是连字符，不会被渲染成表格
- Draft.js 有自己的**原生表格块**（DOM 上 `data-draft-type="table"`）
- 只有当剪贴板里是**真实 HTML `<table>`** 时，Draft.js 的 paste 处理器才会把它解析成原生表格块（带边框、表头、行列对齐）

所以：Markdown 竖杠 → 绝对失败；HTML 表格 → 唯一正解。

## 三、已证伪的失败尝试（不要再试）

| 尝试 | 结果 | 原因 |
|---|---|---|
| Markdown 表格原文直接粘贴 | ❌ 线上竖杠 | Draft.js 不解析 Markdown |
| TSV（tab 分隔）粘贴 | ❌ 整段挤进一个单元格 | 不自动分列 |
| 直接给 `.Table-dataInput` 写 DOM `textContent` | ❌ 不保存 | 不进 Draft state |
| 表格按钮 Ctrl+Alt+T 插入空表格再逐格填 | ⚠️ 能成但极慢 | 27+ 格逐格填，效率太低 |

## 四、标准流程（新发布 / 修复都适用）

### 步骤 1：把 Markdown 表格转成 HTML 表格

首行用 `<th>`，数据行用 `<td>`：

```python
trs = '<tr>' + ''.join('<th>'+c+'</th>' for c in rows[0]) + '</tr>'
for r in rows[1:]:
    trs += '<tr>' + ''.join('<td>'+c+'</td>' for c in r) + '</tr>'
html = '<table>' + trs + '</table>'
```

UTF-8 存为 `table_x.html`。本 skill 的 `prepare_publish.py` 模式可自动从 md 提取转换。2026-12-05 三篇的实测规模：消防篇 9行×3列、对比篇 6行×4列、跨海篇 8行×3列，全部一次成型。

### 步骤 2：给引导句打锚点 id

表格前必须有一句**有内容的引导句**（如"把以前和现在摆一起看，变化很清楚。"）。用它定位，不要点空行：

```bash
bsk evaluate "(()=>{const e=document.querySelector('.public-DraftEditor-content');const b=[...e.querySelectorAll('.public-DraftStyleDefault-block')].find(x=>x.textContent.trim().startsWith('引导句开头')).id='lead1';return 'ok';})()" --observation <obs>
```

- 点空行打 id 会 `permission_denied`（无渲染 quad）
- 引导句要唯一，取开头 8-12 字即可

### 步骤 3：写 CF_HTML 剪贴板 + 粘贴（⚠️ 必须同一 Bash 调用紧凑执行）

**关键中的关键**：写剪贴板和粘贴之间如果插入其它工具调用，知乎会把剪贴板改写成草稿提示文字（如"状态从1变为0之后开始计算24小时冷却期"），粘进去就是乱码。

```bash
cd WORKDIR
python scripts/html_to_clipboard.py table_x.html | tail -1
B=~/.local/bin/bsk.exe; export BSK_AUTO_START=0; S=SESSION; T=TAB
OBS=$($B sync --session $S --tab-id $T --json | python -c "import sys,json;print(json.load(sys.stdin)['observation_id'])")
$B click "#lead1" --session $S --tab-id $T --observation "$OBS"
OBS=$($B sync --session $S --tab-id $T --json | python -c "import sys,json;print(json.load(sys.stdin)['observation_id'])")
$B press End --session $S --tab-id $T --observation "$OBS"
OBS=$($B sync --session $S --tab-id $T --json | python -c "import sys,json;print(json.load(sys.stdin)['observation_id'])")
$B press ctrl+v --session $S --tab-id $T --observation "$OBS"
```

要点：
- **click 有内容的引导句**（不是空行），把光标定位到引导句
- **必须加 `End`**：光标移到段尾，表格插在引导句之后；少了 End 表格会插在句中造成断句
- click 偶报 `the selected target is not currently actionable`，但只要后续 End 和 ctrl+v 成功、验证通过即可（页面动态面板导致的误报）
- 若 `sync` 返回的 obs 解析为空或报 observation 失效，重 sync 一次拿新 obs

### 步骤 4：验证（两个判据都要过）

**DOM 判据**（`evaluate`）：
```javascript
(()=>{const e=document.querySelector('.public-DraftEditor-content');
const ts=e.querySelectorAll('table');
let r='tables='+ts.length;
if(ts.length){const t=ts[0];r+=' tr='+t.querySelectorAll('tr').length+
' th='+t.querySelectorAll('th').length+' td='+t.querySelectorAll('td').length+
' firstTh='+t.querySelector('th')?.textContent;}
return r;})()
```
期望：`tables=1`，`tr` = 行数，`th` = 列数，`td` = (行数-1)×列数，`firstTh` = 表头首格文字。

**截图判据**：肉眼确认表格有边框、行列对齐、无竖杠。DOM 判据通过后截图一般也是好的。

## 五、修复已发布文章的竖杠表格

2026-12-01 的场景：文章已发布，线上是竖杠，要求修复。流程：

1. **打开编辑页**：`https://zhuanlan.zhihu.com/p/<id>/edit`
2. **逐个删除 Markdown 竖杠段落**：给竖杠段落打 id，每段 `click #id → Home → shift+End → Backspace → Backspace`（**分步，每步单独 sync**；plan 连发常因发布设置面板导致 `fields_incomplete`）
3. **在引导句段尾粘贴真表格**：按上面步骤 2-4
4. **点「更新」保存**：beforeunload 对话框 `bsk dialog accept <id> --session <sid>` → 跳正式页
5. **新标签打开正式页验证**：`table` 存在、`th`/`td` 正确、正则 `/\|[\s-]+\|/` 检查 `innerText` 确认无竖杠

## 六、2026-12-05 三篇实测记录

| 文章 | 表格规模 | 引导句 | 结果 |
|---|---|---|---|
| 消防管控 | 9行×3列（8数据格×3=24 td） | "把以前和现在摆一起看" | ✅ 真表格，无竖杠 |
| 中外热点对比 | 6行×4列（5数据格×4=20 td） | "五、一张表看清中外这几个热点的位置" | ✅ 真表格，无竖杠 |
| 跨海隧道检修 | 8行×3列（7数据格×3=21 td） | "跨海隧道维护这件事" | ✅ 真表格，无竖杠 |

三篇正式页均用同一套 `evaluate` 验证脚本确认：`tables=1`、th/td 数量正确、`pipeTable=false`。证明该方案稳定可复用。

## 七、配套工具

- `scripts/html_to_clipboard.py`：ctypes 注册 `HTML Format` 剪贴板格式，写入 CF_HTML。调用 `python scripts/html_to_clipboard.py table_x.html`，输出 `CF_HTML clipboard set, bytes: N fmt: N`。
- `prepare_publish.py`（工作目录）：把 md 拆成干净正文 txt（去 markdown 标记、去表格行、去图片占位）+ HTML 表格文件，一次处理多篇。
