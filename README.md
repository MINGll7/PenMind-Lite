# 笔记性 · PenMind Lite

**一本手记，一个 HTML。** 把照片、PDF、Markdown 或零散文字交给 Agent，整理成一份能离线阅读、搜索和写批注的手记。下次只要给它这份 HTML 和新笔记，就能继续追加，保留已经保存的批注。

[下载 Skill 安装包](https://github.com/MINGll7/PenMind-Lite/raw/refs/heads/main/release/penmind-lite.zip) · [打开示例文件页](release/PenMind-Lite-示例.html) · [查看窄屏效果](docs/lite-mobile.png)

![PenMind Lite 阅读界面，左侧是目录，中间是手记，右侧是对应段落的批注](docs/lite-preview.png)

## 先试读

在上方示例文件页点击 **Download raw file**，双击下载的 HTML。试着搜索「合书复述」，在段落旁写一条批注，再点「保存到原文件」。重新打开文件，在左侧「批注」中就能找到它。

阅读和批注只需要支持 JavaScript 的浏览器。无需安装 Skill、桌面版或本地服务。

## 安装 Skill

1. 下载并解压 `penmind-lite.zip`，得到 `penmind-lite` 文件夹。
2. 将整个文件夹放入 Agent 的技能目录。使用 Codex 时，默认路径为 `~/.codex/skills/penmind-lite/`，在 Windows 上对应 `%USERPROFILE%\.codex\skills\penmind-lite\`。确保文件夹内直接包含 `SKILL.md`、`agents`、`assets` 和 `scripts`。
3. 在能读取笔记的工作区中打开新会话，使用 `$penmind-lite` 发起任务。

Agent 需要 Python 3.9 或更高版本，无需额外安装 Python 包。手写照片和扫描 PDF 由 Agent 自身的读图或文档能力解析。默认只写入文字，若想保留原稿对照，可要求内嵌 JPG 或 PNG 页图。

## 可以这样说

**新建手记**

> 用 $penmind-lite 把这三张照片整理成《阅读与记忆》。保留我的原注，看不清的字标为待确认。

**追加或插页**

> 用 $penmind-lite 把今天的笔记追加到「阅读与记忆.html」。其中第一张是上次漏拍的，放在原第 2 页后面，其余放到末尾。保留已有批注。

追加前先保存批注并关闭旧页面。可操作本地文件的 Agent 能直接更新原路径。如果通过聊天附件传递文件，请下载更新后的 HTML，下一次使用这份最新版。

## 保存和分享

- 编辑批注后，点「保存到原文件」并选择正在阅读的 HTML。浏览器无法直接写入时，下载含修改的副本，确认内容后再替换旧版。
- 阅读器不加载远程资源。整理新稿时，内容由你所选的 Agent 处理。分享 HTML 会一并分享已保存的批注和内嵌原图，文件没有加密。
- Lite 可以独立使用。[PenMind 桌面版](https://github.com/MINGll7/PenMind) 导出的只读 HTML 需要先转换成 Lite 格式，请保留原件。

## 仓库内容

[Skill 入口](SKILL.md) · [单文件设计与保存规则](docs/design.md) · [读写脚本](scripts/notebook.py) · [阅读器模板](assets/reader.html)

在仓库根目录可直接检查示例。正常结果为 3 页、3 条批注。

```sh
python -X utf8 scripts/notebook.py inspect "release/PenMind-Lite-示例.html"
```
