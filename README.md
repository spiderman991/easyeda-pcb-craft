# 让 AI 帮你画 PCB · 嘉立创 EDA 专业版

`easyeda-pcb-craft` 是一款基于 **[easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent)** 的 PCB 设计 Skill，帮助 AI 在嘉立创 EDA 专业版中完成元件布局、走线优化和设计审查。

目前已支持通过 **[嘉立创官方 lceda-pro](https://prodocs.lceda.cn/cn/api/guide/cli.html)** 连接桌面客户端。后续将进一步扩展基于该官方接口的自动布局、布线和改板复核能力。

适用于 **DeepSeek Harness、Codex、Claude Code** 等能在本机执行命令的智能体。点击代码框右上角的**复制按钮**，把整段话发给它。已安装可直接看第 2 步。

## 1. 安装 Skill（只需一次）

```text
请在本机为当前智能体安装 easyeda-pcb-craft 这个 Skill。
https://github.com/spiderman991/easyeda-pcb-craft.git

请下载完整仓库，按 references/quickstart.md 完成安装和验证。
保留已有修改，告诉我安装位置和验证结果。暂时不要改动工程。
```

Windows 双击 `START.cmd`，选 **7** 安装到 DeepSeek Harness，选 **5** 安装到 Codex，选 **8** 安装到 Claude Code。命令行可在仓库根目录执行 `python -B scripts/install_skill.py --target deepseek`。安装后新开会话，输入「使用 easyeda-pcb-craft」，让助手先说明它读到了哪些参考资料。[分平台安装与验证](references/quickstart.md)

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

## 已有 PCB，先让 AI 审一遍

```text
用 $easyeda-pcb-craft 只读检查当前 PCB，不保存、不重铺、不跑 DRC。
从一个外部端口或开关节点追踪 EMC 干扰和回流路径。
选一条关键电源，从负载引脚反查供回压降和去耦，缺少参数时列出缺项。
找一组值得整理的线，用图层和坐标说明哪些弯或过孔可以优化、哪些要保留。
把板图上能确认的事实、计算假设和需要实测的项目分开写。
```

| 想解决的问题 | 从真实工程学什么 |
|---|---|
| [EMC · 插拔复位、PWM 干扰、线束辐射](references/emc.md) | Glasgow USB-C 的两条入口走法不同。沿保护前的路径和地孔查到实际参考铜，再设计对照试验 |
| [PI · 负载一变就掉压](references/power-integrity.md) | 从 Feather RP2040 和 MAX98357A 追到供电脚。附可运行的压降、目标阻抗与有效容量算例 |
| [布线美学 · 转角、孔列、调长](references/routing-aesthetics.md) | 对照错开的首弯、等间距差分弯和跨层短线，量清改变几何的代价 |

[![Glasgow 的一段底层短线为何保留两次换层](assets/dqs-projection.svg)](references/board-tradeoffs.md)

[看 VESC 与 Glasgow 的完整推演](references/board-tradeoffs.md) · [看首弯错开的净距对比](assets/fanout-pitch.svg)

<details>
<summary>进阶用法 · 从引脚试摆到整组布线</summary>

已有板子时，可以指定一组试走，先看它如何处理瓶颈。

```text
用 $easyeda-pcb-craft 读当前板，保留固定件和我手调过的区域。
选最挤的一组引脚，带上相邻网络，比较两种摆件或扇出方案。
标出谁挡住了出口、哪里会缩颈或换层，给出可以复查的坐标。
这次只做离线试排，不改板，不运行 DRC。
```

[整板推演](references/floorplan.md) · [六类板图取证](references/board-patterns.md) · [嘉立创取点与落线](references/editor-recipes.md) · [按脚试摆](references/pin-placement.md) · [成组 45° 试布](references/channel-plan.md) · [拥挤时怎样调整布局](references/route-feedback.md) · [手改样板与整板验收](references/visual-review.md)

试摆和折点工具只用 Python 3.9+ 标准库。输出是候选，需结合目标板的铜、孔、规则、回流和手改保护区复核。可按原有方式连接桌面端或网页版。

## 不同电路先看哪里

| 手上的板子 | 布局时先解决的问题 |
|---|---|
| [精密 ADC、称重桥和微电流](references/precision-analog.md) | 同一电源网上，哪些电容真正服务于采样和基准？ |
| [FPGA、DDR 和闪存](references/digital-memory.md) | 哪些引脚同组？算上封装延迟后应该给哪条线补长？ |
| [Wi-Fi、蓝牙和 GNSS](references/rf-antennas.md) | 天线下方该挖空还是保留完整地？ |
| [惯导、电子罗盘和温湿度](references/motion-environment.md) | 哪些位置易受振动、电机电流和壳内热风影响？ |
| [USB-C 和以太网](references/wired-interfaces.md) | 正反插都能用吗？变压器禁铜与信号参考面怎样兼顾？ |
| [音频功放和电容触摸](references/audio-touch.md) | 喇叭回路、触摸屏蔽和显示屏排线怎样错开？ |

同一块板同时具备几种功能时，参见[多模块共板的布局取舍](references/mixed-board.md)。每篇都区分样板实测或资料建议、可迁移的方法和本板仍需复核的条件。

</details>

## 项目展示

[![六层 FOC 电调、Portable Dock 扩展坞和 MP6540 四层圆板的 3D 预览](assets/boards-preview.png)](GALLERY.md)

从左到右依次是[六层 FOC 电调](GALLERY.md#六层-foc-电调)、[Portable Dock 扩展坞](GALLERY.md#portable-dock-扩展坞)和 [MP6540 四层圆板](GALLERY.md#mp6540-四层圆板)。

**[查看全部 13 张设计图和说明](GALLERY.md)** · [直接看原理图](GALLERY.md#foc-原理图)

我会结合自己的 PCB Layout 经验持续完善这个 Skill，把实际画板时遇到的问题和验证过的改法整理进来。

---

[手动安装与连接排查](references/quickstart.md) · [STM32 绘板示例与常见问题](references/examples.md) · [下载 ZIP](https://github.com/spiderman991/easyeda-pcb-craft/archive/refs/heads/main.zip) · [反馈问题](https://github.com/spiderman991/easyeda-pcb-craft/issues) · [MIT 许可](LICENSE)
