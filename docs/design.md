# PenMind Lite · 一本手记，一个 HTML

把照片交给 Agent，得到一份可离线读写批注的 HTML。以后只要把这份手记和新笔记一起交给 Agent，就能在原有内容上继续追加。

## 如何对照原稿

![点击正文第 02 段，左侧对应的手写段落同时高亮](lite-preview.png)

[查看窄屏阅读效果](lite-mobile.png)

- 有原稿的页默认左图右文。两边可以独立滚动。窄屏时改为上图下文。纯文字页只显示正文和批注。
- 点击正文、段号、搜索结果或批注列表中的条目，原图自动定位到对应区域。点击框内笔迹，右边的段落也会滚动和高亮。不同段落的框重叠时可选择目标段。
- 一段可以对应多个区域，例如正文及旁边的补注。同段的所有框一起高亮，放大后可以逐处切换。选择「适宽」查看细节，点击缩放百分比恢复整页。
- 「待定位 · 框选」用来补框。「调整定位」可以增补、清空或重新绘制。编辑时可撤销，取消会放弃这次绘制，确认后记得保存到文件。
- 批注跟随段落。「原注」来自原稿，「AI 建议」来自用户要求 Agent 补充的内容，「我的批注」由读者添加。修改原注或建议后会标明「我改过」。

## 原稿如何跟随段落

手记使用 `penmind-lite/1` 数据格式。HTML 自带阅读器、样式和一段不可执行的 JSON。每页、段落和批注都有固定 ID，页码只用于显示。页图以 JPG 或 PNG 数据嵌入 `page.image`，原稿页的每段用 `block.regions` 保存一组矩形。

例如一张 1000 × 1400 像素的正向图片，笔迹从 (100, 280) 延伸到 (800, 490)，矩形的宽、高分别为 700 和 210 像素。将横向坐标和宽度除以 1000，纵向坐标和高度除以 1400，得到如下数据。

```json
{"regions":[{"x":0.1,"y":0.2,"w":0.7,"h":0.15}]}
```

阅读器按实际显示的图片宽高换算，缩放和调整窗口时定位框随图移动。双向点击按段落 ID 关联到这些区域。定位精度取决于 Agent 读图和框选的结果。看不清的字标为「[待确认]」，不能确定位置时保留页图和空框列表，交由读者校正。

新建和追加使用 `--image N FILE` 或 `--pdf N PDF PAGE` 为输入第 N 页提供原稿。其中 PDF 功能按指定页渲染 JPEG，需 `pypdfium2` 和 `Pillow`。可以先用文档工具将 PDF 转为页图。照片和扫描件会让文件变大，用户明确只要文字时可用 `--text-only` 跳过本批次的图片。

## 追加、升级和保存

1. Agent 用 `inspect` 检查已保存的手记，获取修订号、页数、批注数、原稿页数和待定位段数。只处理本次新增或需补全的页。
2. `append` 支持指定插页位置。脚本按页图字节或无图页的正文去重。不同扫描版本和改写过的文字可能无法识别为重复。插页后原段落、定位和批注仍然配对。
3. 旧手记可以通过 `refresh` 换用新阅读器。Agent 用 `inspect --page N` 获取稳定的段落 ID，必要时用 `--export-image` 提取已有页图。`refresh --image N FILE` 给原手记第 N 页补图，`--locations` 按 ID 填入缺失的定位框。两者可一起执行。已有的原图和定位受到保护。参见 [Skill 里的升级步骤](../SKILL.md#给旧手记补图和定位)。
4. 脚本在写入时检查修订号，将完整手记生成到同目录临时文件，检查目标文件是否有变化后替换原路径。正常结束仍是一份 HTML。原图越多，每次保存读写的数据也越多。

**浏览器里保存**　确认定位、添加或编辑批注只更新当前页面。首次保存需在选择框中选中正在阅读的 HTML，授权写入。看到「已保存到文件」或确认下载成功再关闭。若文件已被 Agent 或其他窗口更新，阅读器会停止写回，允许下载当前副本保留修改。这里不提供多人实时合并功能。参见 [Chrome 文件访问说明](https://developer.chrome.com/docs/capabilities/web-apis/file-system-access) 和 [MDN 浏览器兼容性说明](https://developer.mozilla.org/en-US/docs/Web/API/Window/showOpenFilePicker)。

**分享与隐私**　HTML 自包含，读者无需安装 Python、Skill 或桌面程序。内容由用户选择的 Agent 整理。原图可能保留元数据。文件没有加密，分享前检查原图和批注。重要手记请单独备份。

## 回归测试

在仓库根目录运行。第一条检查原图保留、错误输入、插页、去重、旧手记补图与补框。有 `pypdfium2` 和 `Pillow` 时也会验证多页 PDF 仅嵌入所选页。第二条需要 Node.js、Playwright 和 Edge。

```sh
python -B -X utf8 -m unittest discover -v -s tests
node tests/reader.cjs
```

浏览器测试先通过本机临时 HTTP 服务验证在线试读、直接下载和带批注副本的离线重开。接着在桌面和手机视口检查双向定位、多个区域、缩放、搜索和批注。测试会修改定位、下载文件、重新打开并插页，再核实原稿和批注。写回和冲突检查使用模拟的浏览器文件句柄。附加 `--screenshots` 可重建仓库中的截图。

## 发布试读页

[发布工作流](../.github/workflows/demo.yml) 在 `main` 上的示例 HTML 或工作流更新时运行，检查手记后只将这一份 HTML 作为 `index.html` 发布到 GitHub Pages。README 的试读链接打开阅读器，[下载链接](https://mingll7.github.io/PenMind-Lite/?download=1) 通过 `?download=1` 触发同源下载。在线批注只保留在当前页面，点「下载 HTML」将修改写进自己的离线副本。

## 示例原稿

[示例 HTML](https://mingll7.github.io/PenMind-Lite/) 第 1 页的演示手稿由内置 ImageGen 生成，图像直接保存在 HTML 中。它有 4 个段落、5 个定位框，其中第一段关联正文和红笔原注。第 2、3 页展示无图笔记的阅读效果。

<details>
<summary>查看生成演示手稿所用的完整提示词</summary>

```text
A realistic flatbed scan of a single Chinese student's handwritten study note. Portrait sheet aspect ratio 3:4, completely fills frame with warm white subtly textured paper and very faint grey-blue horizontal rules. Straight upright, almost no perspective. No desk or objects, no binding, no border, no shadow. Lively, genuinely hand-penned and highly legible simplified Chinese handwriting in dark navy gel ink, slightly slanted strokes, with blue-green section headings, orange hand drawn underlining on “合书复述”, and one short red pen margin note. Not typeset. Four well separated vertical blocks, left aligned, with generous spacing between blocks, spread evenly all down the page and a small blank bottom margin. Title written larger and underlined in dark navy. Each heading starts with a handwritten circled number. Only write this text, with no added words or dates:
怎样把读过的书记下来？
① 带着问题读书
为什么合上书就想不起刚读过的那段话？
先读一节，再回答最开始的问题。
② 合书复述
用自己的话讲一遍，作者解决了什么问题？
卡住的地方做个记号，再翻回去核对。
③ 给观点找个例子
试着讲给朋友听，换一件身边的小事。
不用书里的原话，能不能讲清楚？
④ 留一道题给明天
把难点写成问题。明天先回忆，
再对照原文，看看漏掉了哪一步。
The line 先读一节，再回答最开始的问题。 is a smaller red handwritten annotation below section 1. Fine pen pressure variations, clean, believable study notebook, readable at a small size.
```

</details>
