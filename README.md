# 笔记性 · PenMind Lite

**一本手记，一个 HTML。** 把手写照片或扫描 PDF 交给 Agent，默认保留每页原稿。左边看笔记，右边读正文。点任何已定位的段落或笔迹，另一侧会滚动到对应位置并一起高亮。原稿、正文、定位和批注都保存在同一份文件里。

[在线试读](https://mingll7.github.io/PenMind-Lite/) · [下载单文件示例](https://mingll7.github.io/PenMind-Lite/?download=1) · [下载 Skill 安装包](https://github.com/MINGll7/PenMind-Lite/raw/refs/heads/main/release/penmind-lite.zip) · [查看手机效果](docs/lite-mobile.png)

![PenMind Lite 实际阅读界面，左侧原稿中的「合书复述」和右侧第 02 段同时高亮](docs/lite-preview.png)

## 先试读

**[打开示例 HTML 在线试读](https://mingll7.github.io/PenMind-Lite/)**，无需安装 Skill。想离线看，可以[下载单文件示例](https://mingll7.github.io/PenMind-Lite/?download=1)，双击打开下载的 `PenMind-Lite.html`。如果浏览器没有自动下载，点试读页右上角的「下载 HTML」。

1. 点右侧第 02 段「合书复述」，左侧对应的手写内容会亮起。再点左侧第 ④ 处笔迹，正文会跳到第 04 段。
2. 点第一段下方的红色手写批注，能看到同一段对应的两处笔迹。放大后可用「切换区域」逐处查看。
3. 定位有偏差时点「调整定位」，清空旧框后在图上拖动，可连续框选多处。点「确认定位」。
4. 在段落下写一条批注。在线试读时点「下载 HTML」保留修改，离线打开手记后可以「保存到原文件」。重新打开保存的文件，从「批注」列表找回它。

第 2、3 页展示纯文字笔记的布局。窄屏手机上原稿在上、正文在下。可随时隐藏原稿，临时专注阅读正文。

## 安装或更新 Skill

1. 解压 `penmind-lite.zip`，将整个 `penmind-lite` 文件夹放入 Agent 的技能目录。更新时用新版替换旧版技能文件夹，个人手记请另存放。
2. Codex 默认使用 `~/.codex/skills/penmind-lite/`，在 Windows 上对应 `%USERPROFILE%\.codex\skills\penmind-lite\`。确保目录内直接包含 `SKILL.md`、`agents`、`assets` 和 `scripts`。
3. 在能读取笔记的工作区打开新会话，输入 `$penmind-lite` 和任务描述。

Agent 需要 Python 3.9+ 和文件读写能力。文字、JPG 和 PNG 仅需 Python 标准库。识别字迹和标注位置依赖 Agent 的读图能力。脚本直接导入 PDF 指定页需要 `pypdfium2` 和 `Pillow`，也可以让 Agent 用已有工具先把所选页转成图片。HTML 只内嵌选中页的图像。

## 可以这样说

**新建手记**

> 用 $penmind-lite 把这三张手写照片整理成《阅读与记忆》。保留我的原注，看不清的字标为待确认。

位置不确定的段落会显示「待定位 · 框选」，可以直接在原稿上补框。仅提供 Markdown 或文字时使用纯文字布局。若希望舍弃本次新增页的图片，可明确说「这次只保留文字」。

**继续追加或插页**

> 用 $penmind-lite 把今天的笔记追加到《阅读与记忆.html》。第一张是漏拍的，插在原第 2 页后面，其他放到末尾。保留现有批注和定位。

追加前先保存并关闭旧页面。本地 Agent 可以直接更新原路径。若通过聊天附件传递文件，下载新版替换旧版，下次继续用这一份。

**升级旧的 Lite 手记**

> 用 $penmind-lite 升级这份旧手记。第 2 页缺的原稿在附件里，请为已有段落补上笔迹定位，保留正文和批注。

旧 HTML 自带阅读器，安装新版 Skill 后需要让 Agent 升级旧文件。已内嵌的原图可以直接用于补定位，原先没保存的原稿需要重新提供。[PenMind 桌面版](https://github.com/MINGll7/PenMind) 导出的只读 HTML 需要先转换为 Lite 格式，请保留原件。

## 保存和分享

- 在线试读时，批注和定位修改只保留在当前页面，关闭前点「下载 HTML」保存自己的副本。修改不会上传到公共示例。
- 离线打开 HTML 后，修改定位或批注再点「保存到原文件」，首次选择正在阅读的 HTML 并允许写入。若浏览器不支持，下载最新版，核对后再替换旧文件。
- 阅读器不加载远程资源。整理时的内容由你选择的 Agent 处理。内嵌原稿会增加文件大小，分享文件也会分享原图、可能保留的照片元数据和已保存的批注。手记没有加密。

## 仓库内容

[Skill 入口](SKILL.md) · [单文件设计和测试](docs/design.md) · [读写脚本](scripts/notebook.py) · [阅读器模板](assets/reader.html)

在仓库根目录检查示例。预期为 3 页、1 张演示原稿、3 条批注，原稿页上 4 段正文均已定位。

```sh
python -X utf8 scripts/notebook.py inspect "release/PenMind-Lite-示例.html"
```
