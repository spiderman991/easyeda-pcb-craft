# 嘉立创 EDA 专业版 PCB 设计 Skill

[**下载 ZIP**](https://github.com/spiderman991/easyeda-pcb-craft/archive/refs/heads/main.zip) · [第一次连接](#第一次连上-pcb) · [Codex 绘板对话](#codex-绘板对话) · [常见问题](#常见问题) · [反馈问题](https://github.com/spiderman991/easyeda-pcb-craft/issues)

EasyEDA Pro PCB layout and review skill for Codex and Claude Code. Includes a desktop CLI adapter, a browser connector setup tool, and two offline PCB inspection tools. Instructions are in Simplified Chinese.

**easyeda-pcb-craft** 是一个中文 Agent Skill，内置桌面和网页两种连接入口，让支持 `SKILL.md` 的助手按当前工程做布局、续接走线、局部修改和审查，并给出能在编辑器中复查的依据。

例如，当你说“只改我刚画的那几根线”，助手需要先分清哪版、哪块板、哪段支路。改过之后还要查旁边的线、弧、过孔、泪滴和铜是否按预期保留。**电气检查与布线工整度各有一份结论。**

[快速上手](references/quickstart.md) · [技能入口](SKILL.md) · [实操命令](references/editor-operations.md) · [MIT 许可](LICENSE)

## 从这里开始

| 你手上有什么 | 推荐路线 | 成功标志 |
|---|---|---|
| 已打开专业版客户端 | 菜单 **5 → 1** | 返回当前 PCB 的文档 ID 和器件数 |
| 只用浏览器，没装客户端 | 菜单 **5 → 2**，导入扩展后选 **3** | 返回当前浏览器窗口及 PCB 信息 |

菜单 5 用于安装到 Codex，只需执行一次。已安装技能或只使用独立脚本时可跳过。支持嘉立创 EDA **专业版**，标准版工程不适用。

### 获取文件

不用 Git 也可以使用。点击顶部「下载 ZIP」，解压到普通文件夹，找到与 `SKILL.md` 同级的 `START.cmd`。请先解压整个目录，保留 `scripts` 和 `references`。使用 Git 的读者可运行

```sh
git clone https://github.com/spiderman991/easyeda-pcb-craft.git
cd easyeda-pcb-craft
python --version
python -B scripts/install_skill.py --dry-run
python -B scripts/eda.py install
```

看到 `installed` 或 `unchanged` 后，新开一个 Codex 会话，输入 `$easyeda-pcb-craft`。以下命令均在技能根目录执行。Windows 找不到 `python` 时可试 `py -3`，macOS 和 Linux 通常用 `python3`。

## 第一次连上 PCB

解压后在本机准备 [Python 3.9+](https://www.python.org/downloads/)。Windows 双击 [START.cmd](START.cmd)，macOS 或 Linux 在目录中执行 `python3 scripts/eda.py`。想让 Codex 识别本技能，先在菜单选 **5**。也可直接运行下表的命令。

| 使用场景 | Windows 菜单 | 命令 |
|---|---|---|
| 安装到 Codex | 5 | `python scripts/eda.py install` |
| 已经打开桌面版 PCB | 1 | `python scripts/eda.py desktop` |
| 第一次使用网页版 | 2 | `python scripts/eda.py setup-web` |
| 已经启用网页扩展 | 3 | `python scripts/eda.py web` |
| 查看连接状态及多个窗口 | 4 | `python scripts/eda.py doctor` |
| 再次启动已安装的网页服务 | 6 | `python scripts/eda.py start-web` |

**桌面版**使用[官方客户端内置的 lceda-pro](https://prodocs.lceda.cn/cn/api/guide/cli.html)。打开专业版 4.1.70 或以上的 PCB 标签，选 1。无需导入扩展。

**网页版**无需桌面客户端。选 2 下载并校验 [easyeda-agent v1.27.0](https://github.com/zhoushoujianwork/easyeda-agent/releases/tag/v1.27.0) 及其连接器，启动本地服务。在[专业版网页编辑器](https://pro.lceda.cn/editor)中打开工程，进入「高级 → 扩展管理器」，导入菜单显示的 `.eext` 文件。启用 EDA Agent Connector，并在配置中打开「允许外部交互」。打开 PCB，回到菜单选 3。已有工具链可直接选 4 检查现状。

当 `desktop` 或 `web` 显示目标文档、`documentType: pcb` 和器件数时，即完成第一次只读检查。脚本默认不改图、不切页、不重铺、不跑 DRC。详细步骤、离线安装和多窗口选择见[快速上手](references/quickstart.md)。

### 如何确认读对了板

下方是网页读取结果的节选，使用虚构数据。请逐项对照工程名、活动文档和器件数量。如果页面上是原理图，请点开 PCB 后再读。

```json
{
  "ok": true,
  "projectName": "电机驱动练习板",
  "documentType": "pcb",
  "documentUuid": "demo-pcb",
  "componentCount": 32
}
```

多个窗口时，先运行第一条查看候选，再按实际使用的通道选择一条。用返回中的真实 ID 替换大写占位符。

```sh
python scripts/eda.py doctor
python scripts/eda.py desktop --session SESSION_ID --pcb PCB_UUID
python scripts/eda.py web --window WINDOW_ID --pcb PCB_UUID
```

## Codex 绘板对话

下面用一块 **STM32 双层控制板** 演示如何从已完成的原理图开始，让 Codex 分阶段摆件、布线和检查。假设已连接专业版桌面客户端，工程里已有板框和固定接口，助手可以调用编辑器的读写接口。对话中的位号、尺寸和检查结果均为教学示例。

### 第一轮 · 选对板，先摆件

**用户**

> $easyeda-pcb-craft 帮我画当前工程 Board1 的 PCB。原理图和封装已经定了，板子是 50 × 35 mm 的双层板。板框、两个安装孔、左侧电源口 J1、右侧 CAN 接口 J2 和底边下载口 J3 都不要动。先备份，再从原理图导入器件，摆好给我看，暂时不要在原板走线。

**Codex**

> 我核对了 Board1 关联的原理图和 PCB1，已导出修改前的工程备份。导入变更清单里只有新增器件，三个接口的位置和朝向都保留了。
>
> 我把稳压器 U2 放在 J1 旁，CAN 收发器 U3 放在 J2 旁，主控 U1 放在中间。晶振 Y1 和两颗负载电容靠近 U1 的振荡器引脚。俯视布局如下，示意图不按比例。
>
> ```text
> ┌─────────────────────────────────────────────┐
> │  ○            C5   Y1   C6               ○  │
> │                                             │
> │ J1 ── U2          U1          U3 ─ TVS ─ J2 │
> │                                             │
> │                   J3                        │
> └─────────────────────────────────────────────┘
> ```
>
> 在副本里试走 SWDIO 和 SWCLK 时，发现两根线会在 J3 前交叉。J3 是固定的，我建议把 U1 旋转 90°，让调试引脚朝下，再跟着移动晶振和去耦电容。原板还没加走线。

### 第二轮 · 按实际约束完成布线

**用户**

> 可以转 U1。电源模块的位置我刚手调过，保留我的改动。现在继续布线，CANH 和 CANL 一起走，底层尽量留连续的地铜。去耦电容不要为了排成一行离供电脚太远。

**Codex**

> 我重新读取了你手调后的版本，给它单独留了备份。U2 和周围阻容的位置保持不变。旋转 U1 后，SWDIO 和 SWCLK 能从顶层直接接到 J3。
>
> 我先完成了晶振、去耦和稳压器的局部回路，再从 U3 沿保护器件接到 J2。CANH 和 CANL 在顶层并行，靠近焊盘时分开。终端电阻的支路单独检查，没有算进主线长度。
>
> 重铺后发现底层一根状态灯信号线把 CAN 下方的地铜切出了一道缝。我把这根线改到顶层沿灯组外侧走，重新铺铜后，CAN 主线下方的参考地已经连续。

### 第三轮 · 整理丝印并验收

**用户**

> 把 J2 旁边的 CANH、CANL、GND 按实际针脚顺序标出来，再检查正反面丝印。跑一次原生 DRC，保存重开后告诉我还有什么没验证。先不导出生产文件。

**Codex**

> 已按 J2 的焊盘编号和网名放置标识，从插线方向复核了顺序。保存并重新打开 PCB1 后，检查结果如下。
>
> | 检查项 | 示例结果 |
> |---|---|
> | 保护范围 | 板框、两处安装孔、三个接口和你手调的电源区与布线前一致 |
> | 电气检查 | 原生 PCB DRC 完成，0 项违规，未连接 0 项 |
> | 铺铜与回流 | 已检查 CAN 下方参考地、主控去耦回路和稳压器地回路 |
> | 工整度 | 分层复核了扇出、转角和孔位，正反面可见丝印未压住焊盘开窗 |
> | 尚未验证 | 备份未实际恢复，仍需确认外壳插拔空间并实测电源温升和 CAN 通信 |
>
> 已按要求停在 PCB 验收阶段，未导出生产文件。

换成自己的工程时，先把第一轮里的 **目标板、板框尺寸、固定对象和本轮允许修改的范围** 换掉。后续按实际读回结果继续，不能把示例里的零违规当作当前板的检查结果。

## 其他安装方式

命令行安装器还支持 `python scripts/install_skill.py --target claude` 或 `--target project`。项目模式在当前工作目录下安装，请在目标项目目录用安装脚本的绝对路径调用。加 `--dry-run` 可预演。已有不同版本时会保留原件并提示处理，不自动覆盖。

将整个 `easyeda-pcb-craft` 文件夹放入所用助手的技能目录，保证 `SKILL.md` 位于这个文件夹第一层。下载仓库 ZIP 后若得到带分支名的目录，请把它改为 `easyeda-pcb-craft`。同名技能只留一个生效位置，升级前保留本地改动。

- Codex 可使用项目的 `.agents/skills/easyeda-pcb-craft/` 或用户目录下的 `~/.agents/skills/easyeda-pcb-craft/`。已配置其他技能目录的环境沿用其设置。参见 [Codex 技能说明](https://developers.openai.com/codex/skills/)。
- 其他兼容 [Agent Skills](https://agentskills.io/) 的工具按其技能目录安装。`agents/openai.yaml` 提供可选界面信息。
- 重新打开会话，确认能发现技能。在 Codex 中可直接输入 `$easyeda-pcb-craft`。如果还有其他 PCB 技能，显式点名可指定这套流程。

只阅读指南或分析截图无需安装其他软件。Python 脚本只用标准库。仓库不捆绑桌面客户端或第三方二进制文件。网页助手按需从上游下载、校验并独立存放，不修改系统 PATH。需要编辑时，助手还须有权使用相应的编辑器、CLI 或扩展 API。无需预装其他技能。

## 可以直接试的请求

| 目的 | 示例 |
|---|---|
| 只读审板 | `$easyeda-pcb-craft 只看当前 Board，按已有约束、缺失输入、可定位问题分列。不要保存、重铺或跑 DRC。` |
| 仅摆件 | `$easyeda-pcb-craft 保持板框、安装孔和接口不动。按引脚顺序摆好三组阻容，留出返修空间，原板先不走线。` |
| 局部续线 | `$easyeda-pcb-craft 先备份。照我手改好的第一组，把其余两组信号线接完。别动功率铜，回读并说明哪些对象变化了。` |
| 圆板采样 | `$easyeda-pcb-craft 只审查分流器到采样放大器的两条弧。查取样点、同心段净距、过渡相切及铺铜后提前汇流的位置。` |
| 丝印与交付 | `$easyeda-pcb-craft 只整理接口位号与方向标记，从实物两面复核，再列出投板前还有什么没验证。` |

## 从哪里开始读

| 工作 | 参考 |
|---|---|
| 找到正确工程、备份、连接器读写、保存失败或超时 | [现场操作](references/editor-operations.md) |
| 原理图到 PCB、封装、板厂工艺与规则 | [设计输入](references/intake.md) |
| 机械约束、试布、同组走线、总线、晶振、射频与回流 | [布局与布线](references/placement-routing.md) |
| 开关电源、电机驱动、热、过孔、开尔文采样与圆弧 | [功率与采样](references/power-sensing.md) |
| 保护手改、查残线与泪滴、重建铺铜、调位号 | [局部改板](references/local-edits.md) |
| DRC、视觉复核、Gerber、钻孔、BOM 与贴片坐标 | [验收与交付](references/verification.md) |

## 常见问题

| 遇到的情况 | 处理办法 |
|---|---|
| 双击没有进入菜单 | 先完整解压，检查 Python 版本。在解压目录打开终端执行 `python scripts/eda.py --menu` 查看提示 |
| 找不到桌面 CLI | 确认客户端版本，重开终端。自定义安装时将 `LCEDA_CLI` 指向可执行文件完整路径 |
| 网页服务在线，浏览器列表为空 | 确认是在同一台电脑、同一浏览器配置的 EDA 扩展管理器内安装，打开实际工程，检查「允许外部交互」 |
| 网页工具下载慢 | 按[离线准备步骤](references/quickstart.md)取得同版 CLI 和扩展，再运行 `python scripts/eda.py setup-web --from-dir "下载目录"` |
| 安装器说已有不同版本 | 先备份并移走旧技能目录，再安装新版本。手改文件单独对照合并 |
| 能否直接一键自动布完整板 | 菜单负责安装和连接。实际布局布线需要助手、可用的编辑接口、完整约束和用户授权。投板前仍需完成[原生检查与制造复核](references/verification.md) |

**验证范围**　已在 Windows 测试安装、桌面会话识别、网页工具下载校验和本地服务启停。浏览器读取使用模拟数据测试，尚未在真实网页工程完成端到端改板验证。macOS 和 Linux 未实机验证。

**数据与权限**　离线脚本只读取指定文件。网页端首次准备会从 GitHub 下载第三方程序，允许外部交互后本机工具具备操作编辑器的能力。仅向可信助手授权。提交 Issue 前请去掉账号、工程 UUID、会话 ID 和本地路径。

## 复用与贡献

新增逻辑请提供最小合成输入、预期行为、适用版本和离线测试。新增设计建议请说明成立条件以及反例。涉及软件菜单和命令时附对应的一手资料或版本帮助。提交前检查文件清单，勿附工程备份、真实网表、客户图纸、会话信息和未获授权的第三方资源。

本项目为独立社区技能。编写时参考了 [嘉立创 EDA 专业版指南](https://prodocs.lceda.cn/cn/quick-start.html)、[扩展 API](https://prodocs.lceda.cn/cn/api/reference/pro-api.html)、[文件格式](https://prodocs.lceda.cn/cn/format/index/)、[easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent)、[lceda-layout-skill](https://github.com/staystrongluo-eng/lceda-layout-skill) 以及 PCB 布局、扩展操作与原理图审查实践。具体原厂应用资料见各专题。

本仓库的原创文档、脚本和测试按 [MIT](LICENSE) 提供。所提及的产品、商标、外部项目和链接资料归各自权利人所有，未随包分发。
