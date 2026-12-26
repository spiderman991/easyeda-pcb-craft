# 让 AI 帮你画 PCB · 嘉立创 EDA 专业版

适用于 **Codex、Claude Code** 等能在本机执行命令的智能体。点击代码框右上角的**复制按钮**，把整段话发给它。已安装可直接看第 2 步。

## 1. 安装 Skill（只需一次）

```text
请在本机为当前智能体安装 easyeda-pcb-craft 这个 Skill。
https://github.com/spiderman991/easyeda-pcb-craft.git

请下载完整仓库，按 references/quickstart.md 完成安装和验证。
保留已有修改，告诉我安装位置和验证结果。暂时不要改动工程。
```

## 2. 画一块双层 FOC 驱动板

在[嘉立创 EDA 专业版客户端](https://lceda.cn/page/download)（建议 4.1.93 及以上）打开**已有原理图和封装**的 FOC 工程，点开对应的 **PCB 标签页**。给智能体新开一个对话，发送下面这段话。

```text
请调用 easyeda-pcb-craft 这个 Skill，
帮我画一块简单的双层 FOC 电机驱动板。

先核对当前 PCB 和原理图。如果缺少供电电压、最大相电流或板框尺寸，
请一次问齐。先备份，再完成布局、布线、铺铜和丝印。
保留固定接口和安装孔，重点检查功率回路和电流采样线。
保存重开后运行原生 DRC，列出未连接的网络、报错和未验证项。
```

使用网页版时，首次需[导入连接器并授权](references/quickstart.md#浏览器端)。画其他板子时，改一下第二段里的板型和要求即可。

## 从引脚试摆到整组布线

已有板子时，可以指定一组试走，先看它如何处理瓶颈。

```text
用 $easyeda-pcb-craft 读当前板，保留固定件和我手调过的区域。
选最挤的一组引脚，带上相邻网络，比较两种摆件或扇出方案。
标出谁挡住了出口、哪里会缩颈或换层，给出可以复查的坐标。
这次只做离线试排，不改板，不运行 DRC。
```

[整板推演](references/floorplan.md) · [六类板图取证](references/board-patterns.md) · [嘉立创取点与落线](references/editor-recipes.md) · [按脚试摆](references/pin-placement.md) · [成组 45° 试布](references/channel-plan.md) · [拥挤时怎样调整布局](references/route-feedback.md) · [手改样板与整板验收](references/visual-review.md)

试摆和折点工具只用 Python 3.9+ 标准库。输出是候选，需结合目标板的铜、孔、规则、回流和手改保护区复核。可按原有方式连接桌面端或网页版。

## 项目展示

[![六层 FOC 电调、Portable Dock 扩展坞和 MP6540 四层圆板的 3D 预览](assets/boards-preview.png)](GALLERY.md)

从左到右依次是[六层 FOC 电调](GALLERY.md#六层-foc-电调)、[Portable Dock 扩展坞](GALLERY.md#portable-dock-扩展坞)和 [MP6540 四层圆板](GALLERY.md#mp6540-四层圆板)。

**[查看全部 13 张设计图和说明](GALLERY.md)** · [直接看原理图](GALLERY.md#foc-原理图)

我会结合自己的 PCB Layout 经验持续完善这个 Skill，把实际画板时遇到的问题和验证过的改法整理进来。

---

[手动安装与连接排查](references/quickstart.md) · [STM32 绘板示例与常见问题](references/examples.md) · [下载 ZIP](https://github.com/spiderman991/easyeda-pcb-craft/archive/refs/heads/main.zip) · [反馈问题](https://github.com/spiderman991/easyeda-pcb-craft/issues) · [MIT 许可](LICENSE)
