# zhihu-article-publish

> 知乎爆款文章生成与自动发布 Skill —— 把"写稿 → 配图 → 发布 → 补图 → 验证"整条链路标准化。

一个 [WorkBuddy](https://www.workbuddy.cn/) agent skill，用于自动生成知乎爆款文章并通过浏览器自动化发布到已登录的知乎账号。内含多轮实战验证的完整踩坑解法，尤其是**表格发布**这个最容易翻车的环节。

## 效果示例

用本 skill 已成功发布并验证：

- 三篇城轨运维爆款文章，每篇含真实 HTML 对比表格 + 3 张写实配图
- 表格全部为 Draft.js 原生表格块，带边框、表头、行列对齐，**无竖杠乱码**
- 修复过已发布文章"线上表格变竖杠"的历史问题

## 核心亮点：CF_HTML 真表格粘贴

知乎正文是 Draft.js 富文本，**不解析 Markdown 表格竖杠**——`| --- |` 粘上去线上就是一道道竖杠纯文本。本 skill 沉淀的唯一可靠方案：

1. 把 Markdown 表格转成真实 HTML `<table>`（首行 `<th>`，数据行 `<td>`）
2. 用 `scripts/html_to_clipboard.py` 写入 CF_HTML 格式剪贴板
3. 给引导句打锚点 → click + `End` + `ctrl+v`（写剪贴板与粘贴必须在同一调用里紧凑执行）
4. Draft.js 自动解析成原生表格块

完整方法论见 [`references/table_publishing.md`](references/table_publishing.md)，含失败尝试、标准流程、修复竖杠表格、三篇实测记录。

## 安装

```bash
# 方式一：克隆到用户级 skills 目录
git clone https://github.com/zhujia-china/zhihu-article-publish.git \
  ~/.workbuddy/skills/zhihu-article-publish

# 方式二：下载 zip 解压到 ~/.workbuddy/skills/zhihu-article-publish/
```

安装后重启 WorkBuddy，说"写一篇知乎文章发布"即可触发。

## 目录结构

```
zhihu-article-publish/
├── SKILL.md                        # 主文档：6 阶段工作流 + 快速路径 + 表格专章
├── references/
│   ├── table_publishing.md         # ⭐ 表格发布专论（原理/失败尝试/修复流程）
│   ├── zhihu_editor_quirks.md      # Draft.js 填正文/插图/定位/重试踩坑手册
│   └── content_style.md            # "行业匠人"创作规范与写实配图要求
└── scripts/
    ├── html_to_clipboard.py        # HTML 表格 → CF_HTML 剪贴板（真表格必需）
    ├── text_to_clipboard.py        # UTF-8 文本 → CF_UNICODETEXT 剪贴板
    ├── png_to_clipboard.py         # PNG → CF_DIB 剪贴板（插图必需）
    └── bsk_install.sh              # bsk CLI 稳健安装（镜像加速 + 校验）
```

## 依赖

- Python 3 + Pillow（`pip install pillow`，用于配图水印裁剪）
- [BrowserSkill / bsk](https://github.com) CLI + Edge 浏览器扩展
- 已登录的知乎账号
- Windows 环境（剪贴板脚本用 ctypes，针对 Win32 优化）

## 关键结论速查

| 场景 | 正解 | 错误做法 |
|---|---|---|
| 填正文 | 文本剪贴板 + Ctrl+V | `fill`（Draft.js 无效、字数翻倍） |
| 表格 | CF_HTML 真 `<table>` | Markdown 竖杠 / TSV |
| 插图 | PNG 剪贴板 + plan 三步连发（含 End） | file input upload（被 CDP 防护） |
| 按钮定位 | evaluate 打 id 再 click | `:has-text()` 非标准 CSS |
| 连发多篇 | daemon `--session-idle 30m` | 默认 5 分钟（中途过期） |

## License

MIT
