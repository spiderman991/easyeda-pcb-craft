# 嘉立创 EDA 专业版 PCB 设计 Skill

[**下载 ZIP**](https://github.com/spiderman991/easyeda-pcb-craft/archive/refs/heads/main.zip) · [第一次连接](#第一次连上-pcb) · [离线练习](#离线练习) · [常见问题](#常见问题) · [反馈问题](https://github.com/spiderman991/easyeda-pcb-craft/issues)

EasyEDA Pro PCB layout and review skill for Codex and Claude Code. Includes a desktop CLI adapter, a browser connector setup tool, and two offline PCB inspection tools. Instructions are in Simplified Chinese.

**easyeda-pcb-craft** 是一个中文 Agent Skill，内置桌面和网页两种连接入口，以及两款离线检查工具。让支持 `SKILL.md` 的助手按当前工程做布局、续接走线、局部修改和审查，并给出能在编辑器中复查的依据。

例如，当你说“只改我刚画的那几根线”，助手需要先分清哪版、哪块板、哪段支路。改过之后还要查旁边的线、弧、过孔、泪滴和铜是否按预期保留。**电气检查与布线工整度各有一份结论。**

[快速上手](references/quickstart.md) · [技能入口](SKILL.md) · [实操命令](references/editor-operations.md) · [离线工具](references/offline-tools.md) · [MIT 许可](LICENSE)

## 从这里开始

| 你手上有什么 | 推荐路线 | 成功标志 |
|---|---|---|
| 已打开专业版客户端 | 菜单 **5 → 1** | 返回当前 PCB 的文档 ID 和器件数 |
| 只用浏览器，没装客户端 | 菜单 **5 → 2**，导入扩展后选 **3** | 返回当前浏览器窗口及 PCB 信息 |
| 只有工程备份或两张引脚表 | 直接用[离线工具](references/offline-tools.md) | 读到板清单或可定位的差异 |
| 想先试试，不连接真实项目 | 跳到[离线练习](#离线练习) | 找到示例里的错网 |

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

### 给助手的第一次任务

建议选一块熟悉的练习板，先做一次只读检查。以下提示词可以直接复制。

> 使用 $easyeda-pcb-craft，只读检查我当前打开的 PCB。先给出工程名、板名、PCB 文档和器件数。然后任选一组去耦电容，沿芯片供电脚、电容、地孔和参考面说明实际回流路径。把看不到的部分列为待核实。不要修改、保存、重铺或运行 DRC。

如果只看到工程和器件数量，说明已完成连接检查。要回答回流问题，助手还需要通过[编辑器接口](references/editor-operations.md)读取焊盘、走线、过孔与实铜。执行真实改板任务前，建议先对副本操作，并核对备份能否恢复。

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
| 比对原生快照、核对管脚网络 | [离线工具](references/offline-tools.md) |

## 离线练习

在任意临时文件夹中创建两份 UTF-8 纯文本文件。把下面的内容分别保存为 `sch.csv` 和 `pcb.csv`。示例使用相同的连接器和编号，只改变一处网络分配。

**sch.csv**（原理图）

```csv
ref,pin,net
J1,1,3V3
J1,2,GND
```

**pcb.csv**（PCB）

```csv
ref,pin,net
J1,1,3V3
J1,2,5V
```

在技能目录运行 `python scripts/pincheck.py sch.csv pcb.csv`。若 CSV 放在其他位置，请传入对应路径。预期看到 `review_keys` 为 1，问题定位到 **J1 的 2 脚**，原因是 `conflicting_mapping`。此时退出码 1 表示发现差异。把练习用的 PCB 表第二脚改成 GND 后再试，预期为 0。真实工程应先核对设计意图，保留原始导出记录。

## 不打开 EDA 也能做的检查

在本目录运行以下命令。第一条只使用合成样本，后两条使用你自己提供的文件。

```sh
python -B -m unittest discover -s tests -v
python -B scripts/pcb_diff.py list before.epro2
python -B scripts/pincheck.py sch.csv pcb.csv
```

`pcb_diff.py diff` 可检查改板前后同一 PCB 的变化对象。原生读取仅覆盖特定的 `.epro2` 和 `.epru` 记录结构。`pincheck.py` 接受两份标准化清单，也支持从上述快照读取器件焊盘网络。请先看[格式、例子和退出码](references/offline-tools.md)。工具不能判定全板连通、备份可恢复或生产合格。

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
