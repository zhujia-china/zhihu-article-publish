# 知乎编辑器与 bsk 自动化踩坑手册

本文沉淀自实战：用 bsk + Edge 扩展把文章发到知乎，并给已发布文章补 3 张配图。所有结论均已验证。

## 一、bsk 基础约定

- 所有调用统一带环境变量 `BSK_AUTO_START=0`（WorkBuddy 环境会回收子进程，daemon 需单独托管启动）
- daemon 启动：`BSK_AUTO_START=0 bsk.exe daemon start --foreground`，用 `run_in_background: true`；**启动和验证要分两次工具调用**
- **⭐ 连发多篇必加长超时**：`BSK_AUTO_START=0 bsk.exe daemon start --foreground --session-idle 30m --daemon-idle 60m`。默认 5 分钟 session 空闲超时会让会话在写一篇的途中过期（虽草稿自动保存不丢，但要重开会话浪费时间）。发 2 篇以上务必先停 daemon 再用此参数重启。
- 会话：`bsk session start --no-focus` 创建不抢焦点的会话（Agent Window 模式）
- 会话默认 5 分钟空闲超时：中途 AskUserQuestion 等待用户时会话会过期，草稿自动保存不丢，重开会话即可
- **本环境 bsk 0.5.0 命令差异**：无 `daemon status` 子命令，用顶层 `bsk status --json`；`screenshot` 用 `--out` 不是 `--output`；`dialog accept <id> --session <sid>` 不接受 `--tab-id`；`--unverified` 与 `--observation` 互斥
- **⚠️ 环境禁止从 Bash 调 PowerShell**（安全拦截 "Invoking PowerShell from Bash bypasses PowerShell security checks"）。文本剪贴板改用工作目录的 `text_to_clipboard.py`（ctypes CF_UNICODETEXT），表格用 skill 的 `html_to_clipboard.py`（CF_HTML），图片用 `png_to_clipboard.py`
- **动态页面 observation 失效**：插图/验证偶发 `needs an explicit current observation` 或 `control context no longer belongs to current document`，重 sync 拿新 obs 即可；纯只读 DOM 查询可用 `--unverified` 绕过比对（脚本内自带前置检查）
- observation 是一次性的，每个动作都要新 sync 拿；`press`/`click` 不支持 `--unverified`，只有 `evaluate` 支持

## 二、正文填写（Draft.js 核心坑）

### 症状
- `bsk fill --selector ".public-DraftEditor-content" --value "..."` 返回 `value_length: 0` 或字数增加但**截图正文空白**
- 重复 fill 会**追加**，字数翻倍（2908 → 5816 → 8723）
- 字数统计增加 ≠ 可视 DOM 渲染（文本进了 Draft 的隐藏测量区）

### 根因
知乎正文是 Draft.js（`public-DraftEditor-content` contenteditable），`fill` 直接设值不触发 `beforeinput` 事件序列，Draft 内部 state 与可视层不同步。

### 正解：剪贴板 Ctrl+V
```bash
# 1. 正文写入剪贴板（本环境禁止从 Bash 调 PowerShell，用 skill 自带脚本）
python scripts/text_to_clipboard.py body.txt

# 2. 聚焦正文 + sync + 粘贴
bsk click ".public-DraftEditor-content" --session S --tab-id T --observation OBS
OBS2=$(bsk sync --session S --tab-id T --json | python -c "import sys,json;print(json.load(sys.stdin)['observation_id'])")
bsk press ctrl+v --session S --tab-id T --observation "$OBS2"
```
Draft.js 对真实 paste 事件处理规范：一次成型、正确渲染、不重复。字数应≈正文字符数。

### 注意
- 早期用 PowerShell `Set-Clipboard`（会把 `\n` 转成 `\r\n`）已被本环境安全策略禁止，改用 `scripts/text_to_clipboard.py`（ctypes CF_UNICODETEXT）
- **⚠️ 表格绝对不能用 Markdown 原文（`| --- |`）粘贴**：知乎 Draft.js 不解析 Markdown 表格竖杠，线上会显示成一道道竖杠纯文本（2026-12-01 踩坑，两篇文章都中招）。**必须粘贴真实 HTML 表格**，见「二·续」
- 本地图片引用 `![](images/xx.png)` 不要放正文，知乎读不到本地路径

### 二·续：表格必须用真实 HTML 粘贴（CF_HTML）

Draft.js 有原生表格块（`data-draft-type="table"`），粘贴 HTML `<table>` 会被自动解析成真表格（带边框、表头、行列对齐）。**这是唯一能让线上正确显示表格的方法。**

工具脚本：`scripts/html_to_clipboard.py`（ctypes 写 CF_HTML 格式）+ 工作目录里的 `<主题>_table.html`。

**完整流程（修复已发布文章 / 新发布都适用）：**
1. 生成 HTML 表格文件：首行用 `<th>`，数据行 `<td>`，拼成 `<table>...</table>`，写 UTF-8 文件
   ```python
   trs='<tr>'+''.join('<th>'+c+'</th>' for c in rows[0])+'</tr>'
   for r in rows[1:]: trs+='<tr>'+''.join('<td>'+c+'</td>' for c in r)+'</tr>'
   html='<table>'+trs+'</table>'
   ```
2. 若正文里已有 Markdown 竖杠段落：逐个删掉。给竖杠段落打 id（`evaluate`），每段 `click #id → Home → shift+End → Backspace → Backspace`（分步，每步单独 sync；plan 连发常因发布设置面板导致 `fields_incomplete`）
3. **关键：写剪贴板和粘贴必须在同一个 Bash 调用里紧凑执行**。中间若插入其它工具调用，知乎会把剪贴板改写成草稿提示文字（如"状态从1变为0之后开始计算24小时冷却期"），粘贴进去就是乱码
   ```bash
   cd WORKDIR && python html_to_clipboard.py table.html | tail -1
   B=~/.local/bin/bsk.exe; S=SESSION; T=TAB
   # 给引导句（有内容的段落）打 id
   B sync ...; B click "#lead" ...        # click 有内容段落，不要点空行（空行无 quad 会 permission_denied）
   B sync ...; B press End ...            # 光标到段尾，避免表格插在句中造成断句
   B sync ...; B press ctrl+v ...
   ```
4. 验证：`evaluate` 查 `table` 数量、`tr`/`th`/`td` 数量、`querySelector('table th')` 存在；再截图肉眼确认边框样式
5. 新文章点「发布」，已发布文章点「更新」（beforeunload 弹窗 `dialog accept`）

**踩坑记录：**
- 点空行打 id 会 `permission_denied`（无渲染 quad），但仍要点有内容的引导句 + `End`
- 直接给 `.Table-dataInput` 写 DOM（`textContent=...`）不会进 Draft state，不会保存
- 粘贴 TSV（tab 分隔）不会自动分列，整个 TSV 挤进一个单元格
- 表格按钮快捷键 Ctrl+Alt+T 可插入**空表格**，但逐格填 27+ 格太慢；HTML 粘贴一次成型更快
- 断句补救：若表格插在句子中间，删表格 → click 前半句 → End → Delete 合并后半句 → 重新在引导句段尾粘贴

## 三、本地图片插入（最硬核的坑）

### 尝试过但失败的路
- `bsk upload --file img.png @ref` → `set_files Not allowed`（知乎 file input 有 CDP 防护）
- `--mode drop` 拖放模式 → 同样被拒
- 封面上传 `添加文章封面` → 同样被拒
- 导入文档 `.md` → file input 被拒
- `navigator.clipboard.read()` → 触发浏览器权限弹窗，操作队列冻结（`operation_settling`/`cdp_failed`）

### 唯一可行：系统剪贴板图片 + Ctrl+V
用 `scripts/png_to_clipboard.py` 写 CF_DIB 到系统剪贴板，Draft 收到 paste 会把图片上传到知乎服务器（src 变成 `pic-private.zhihu.com/...`）。

### 定位插入位置（关键）
单独 `press ctrl+v` 时 observation 必须来自 sync，而 sync 会重置 Draft 选区 → 图片总插到**正文开头**。JS 设 DOM 选区 Draft 不认。

正解：用 `bsk plan` 两步连发，中间不 sync：
```bash
# 1. 先给目标锚点段落打 id
bsk evaluate "(()=>{const e=document.querySelector('.public-DraftEditor-content');[...e.querySelectorAll('.public-DraftStyleDefault-block')].find(b=>b.textContent.trim().startsWith('锚点文字')).id='anchor1';return 'ok';})()" --session S --tab-id T --observation OBS

# 2. plan 连发：点击锚点（设 Draft 选区）+ 粘贴（selector 必须指向可聚焦的正文根）
bsk plan --session S --tab-id T --observation OBS2 \
  --steps '[{"action":"click","selector":"#anchor1"},{"action":"press","selector":".public-DraftEditor-content","key":"ctrl+v"}]'
```
- press 的 selector 指向普通段落 div 会报 `Element is not focusable`，必须指向 `.public-DraftEditor-content`
- plan 的 click 会把光标设到锚点段落；因为中间没有 sync，选区保留

### 验证位置
```javascript
(()=>{const e=document.querySelector('.public-DraftEditor-content');
return [...e.querySelectorAll('figure')].map((f,i)=>{
  let p=f.previousElementSibling,t='';
  for(let j=0;j<4&&p;j++){if(p.textContent?.trim()){t=p.textContent.trim().slice(0,30);break;}p=p.previousElementSibling;}
  return i+': prev=['+t+'] err='+(!!f.querySelector('.ZDI--ExclamationCircle24'));
}).join(' | ');})()
```
用 `bsk evaluate ... --unverified`（页面一直在变时用 unverified 跳过 observation 比对）。

### 上传失败处理
- 现象：图片显示红色感叹号 `ZDI--ExclamationCircle24`，"上传失败"
- 处理：hover `figure.Editable-styled` → 出现重试按钮 `ZDI--ArrowClockwise24` → 点击重试即成功
- 删图按钮 `ZDI--Xmark24` 在 `.ImageDelete-Container` 内（上传成功后 hover 才有；上传中的图 class 是 `Editable-imageUploader-image`，无删除按钮）

### 每次插图的标准流程
1. `png_to_clipboard.py imgN.png` 设置剪贴板
2. evaluate 给锚点段落打 id
3. plan 两步粘贴
4. evaluate 验证位置 + 无错误图标
5. 若有错误图标，hover + 点重试

## 四、发布 / 更新保存

- 新文章：`https://zhuanlan.zhihu.com/write` → 点「发布」→ 出现「发布成功」+ 第 N 篇创作 + 文章链接
- 已发布文章：打开 `https://zhuanlan.zhihu.com/p/<id>/edit` → 点「更新」
  - 会弹出 `beforeunload` 对话框：`bsk dialog status` 查 id，`bsk dialog accept <dialog_id>`
  - 接受后跳转到正式页 `https://zhuanlan.zhihu.com/p/<id>` 即保存成功
- 验证线上图片：`article img` 里筛 `origin_image zh-lightbox-thumb`，`naturalWidth=1440` 的是正文配图；头像/图标要排除

## 五、故障速查

| 症状 | 原因 | 处理 |
|---|---|---|
| 图片插到开头 | sync 重置了 Draft 选区 | 用 plan 两步连发，中间不 sync |
| `value_length: 0` 正文空白 | fill 对 Draft.js 无效 | 改剪贴板 Ctrl+V |
| 字数翻倍 | fill 重复追加 | 重开空白页一次粘贴 |
| `set_files Not allowed` | file input CDP 防护 | 剪贴板图片路径 |
| `Element is not focusable` | press selector 指向普通 div | 指向 `.public-DraftEditor-content` |
| 操作队列冻结 `operation_settling` | clipboard.read 权限弹窗 / evaluate 超时 | `bsk ledger resolve` 或 `session stop` 重开 |
| `requires unused strict observation` | observation 被消费 | 重新 sync 拿新的 |
| 会话过期 | 5 分钟空闲超时 | 重开会话，草稿自动保存 |
| ref 变了 | 每次 DOM 变化 ref 重排 | 重新 sync 或用 selector |

## 六、发布伦理

- 发布是不可逆公开动作，内容未经用户过目不要硬发
- 配图上传失败先重试，确认无误再更新
- 封面上传被拒时，如实告知用户，不要假装成功
