# 安装 Skill 与连接嘉立创 EDA 专业版

[返回首页复制指令](../README.md) · [桌面端](#桌面端) · [浏览器端](#浏览器端) · [连接排查](#怎么确认连上了)

## 安装到当前智能体

1. 获取[完整仓库](https://github.com/spiderman991/easyeda-pcb-craft.git)，或[下载 ZIP](https://github.com/spiderman991/easyeda-pcb-craft/archive/refs/heads/main.zip) 并解压。保留全部文件，进入包含 [SKILL.md](../SKILL.md) 的根目录。
2. 用 `python --version` 确认有 [Python 3.9 或以上](https://www.python.org/downloads/)。下文的 `python` 可换成 `python3` 或 `py -3`。脚本只用标准库。
3. 按当前智能体选择下面一行，安装一次即可。

| 智能体 | 在仓库根目录执行 |
|---|---|
| DeepSeek Harness | `python -B scripts/install_skill.py --target deepseek`（别名 `dsh`，菜单 7） |
| Codex | `python -B scripts/install_skill.py --target codex` |
| Claude Code | `python -B scripts/install_skill.py --target claude` |
| 其他支持 [Agent Skills](https://agentskills.io/) 的工具 | 按工具的技能安装说明导入完整目录，确保入口为 `easyeda-pcb-craft/SKILL.md` |

**验证安装**　安装器返回 `installed` 或 `unchanged` 后，进入返回的 `path` 目录，确认能读取 `SKILL.md`，并运行 `python -B scripts/eda.py --help`。用其他工具时在实际安装目录做相同检查。报告安装位置和检查结果。只安装时到此结束，无需连接或操作工程。新开对话后即可使用[首页的画板指令](../README.md)。

安装器遇到不同版本会保留原件。请先对比差异，保留本地修改，避免重复安装。仅想给单个 Codex 项目安装时，在目标项目根目录用安装脚本的绝对路径加 `--target project`，会写入该项目的 `.agents/skills/`。所有安装目标均支持 `--dry-run` 预演。

### DeepSeek Harness 的技能发现

默认安装到 `~/.dsh/skills/easyeda-pcb-craft`。自定义 DSH 主目录时，安装终端中的 `DSH_HOME` 需为与宿主一致的绝对路径。需要仅限当前项目时，在项目根目录使用安装脚本的绝对路径并传 `--target project`，放入 `.agents/skills`。这也是 Codex 可以发现的项目目录。不要把整个仓库再嵌套一层。

按[官方技能目录规则](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.zh.md)，项目内 `.dsh/skills` 和 `.agents/skills` 优先于用户安装。若版本不一致，先核对实际加载路径。只有 Codex 的 `~/.codex/skills` 或 Claude Code 的 `~/.claude/skills` 副本时，请单独安装到 DSH。安装不等于连接编辑器，也不需要 DSH Baton。

在新会话中可这样验证，不需要打开板图或授权改板。

> 用技能工具加载 easyeda-pcb-craft。读取电源完整性专题，使用随包脚本复算里面的增载例子，报告动态余量、目标阻抗和容量估计。只使用示例，不连接 EDA，不改文件。

对照[算例](power-integrity.md)，应得 30 mV、20 mΩ 和 150 µF。若只能读文档，不能执行脚本，应说明限制，不能把手算称作运行结果。需要本机终端时按当前工作区授权。不要在公开日志中贴出私人路径、工程数据和凭据。

**离线实测范围**　2026-12-28 在 Windows 的 DeepSeek Harness 桌面版（主程序文件版本 0.3.0.0）用两个新会话验证了用户目录发现、读取专题、执行 Python 和识别非零退出。另一次预算使用 82 mV、预留 12 mV、3 A、供回 6/4 mΩ、增量 2 A、3 µs、边沿 10 mV，得到 40 mV、20 mΩ、200 µF。三根底层同向线在 0.6 mm 节距和 0.18 mm 线宽下得到 0.42 mm 最小净距，反转外侧终点返回 no_plan。以上使用合成输入，未验证真实 EDA 写入、保存或 DRC。

## 连接编辑器

Windows 双击根目录的 [START.cmd](../START.cmd) 即可选功能。完成一个动作后会回到菜单，按 0 退出。其他系统在技能目录运行 `python3 scripts/eda.py`。已安装的用户可直接运行下表中的连接命令。

**只选一条连接路径。** AI 助手及命令行要能在使用 EDA 的电脑上运行。如果只能在远程环境运行，请先用[离线工具](offline-tools.md)分析导出的工程。无需向公网开放本机服务。

| 当前环境 | Windows 菜单 | 终端命令 | 需要的外部组件 |
|---|---|---|---|
| 桌面客户端 | 1 | `python scripts/eda.py desktop` | 客户端内置的官方 lceda-pro |
| 浏览器首次使用 | 2 → 导入扩展 → 3 | `python scripts/eda.py setup-web` 后运行 `python scripts/eda.py web` | 社区 easyeda CLI、同版 EDA 扩展 |
| 浏览器已有连接器 | 6 → 3 | `python scripts/eda.py start-web` 后运行 `python scripts/eda.py web` | 复用已安装的匹配版本 |
| 查连接问题 | 4 | `python scripts/eda.py doctor` | 两条通道分别诊断 |
| 安装本 Skill | 5 | `python scripts/eda.py install` | 只复制技能文件，不安装编辑器或联网 |

## 桌面端

1. 安装或打开[嘉立创 EDA 专业版客户端](https://lceda.cn/page/download)。[官方 CLI](https://prodocs.lceda.cn/cn/api/guide/cli.html)随 4.1.70 及以上客户端提供，具体命令按本机帮助核实。无需网页插件。
2. 在客户端打开实际工程，点击要检查的 **PCB 标签页**，保持该页在前台。
3. 选 1 或运行 `python scripts/eda.py desktop`。脚本读桥接、会话、当前工程及 PCB 文档，返回器件数量。默认不切换标签、不保存、不重铺、不跑 DRC。

未找到命令时重开终端，或将环境变量 `LCEDA_CLI` 设为可信的官方程序完整路径。多个会话先用 `doctor` 对照标题和 `session`，再显式选择。下列命令中的示例 ID 必须换成上一步的实际值。

```sh
python scripts/eda.py desktop --session SESSION_ID
python scripts/eda.py desktop --session SESSION_ID --pcb PCB_UUID
```

**仅在需要并已允许原生检查时**，可运行 `python scripts/eda.py desktop --session SESSION_ID --pcb PCB_UUID --drc`。此功能使用 4.1.93 起提供的 `checkDetailed`，执行前核对文档，返回状态、规则失败项和违规数量。遇到不支持、超时或不完整返回不能判断通过。它沿用现有铜，不替你重铺。若工程刚有改动，请先确认实铜版本和检查范围。

## 浏览器端

[官方 CLI 的会话](https://prodocs.lceda.cn/cn/api/guide/cli.html)限于客户端。浏览器接入采用独立社区项目 [easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent) 的本地服务和编辑器扩展。无需安装桌面客户端。优先在同机 Chrome 中打开[专业版网页编辑器](https://pro.lceda.cn/editor)和实际工程。可参考[浏览器环境说明](https://github.com/zhoushoujianwork/easyeda-agent/blob/main/docs/dev-environment.md)及 [Codex 内置浏览器说明](https://github.com/zhoushoujianwork/easyeda-agent/blob/main/docs/codex-web-eda-runbook.md)。不同浏览器配置的扩展可能互不共用。

### 首次使用

1. 选 2 或执行 `python scripts/eda.py setup-web`。该操作从 [v1.27.0 Release](https://github.com/zhoushoujianwork/easyeda-agent/releases/tag/v1.27.0) 下载适用平台的 CLI 与扩展，按[发布资产](https://github.com/zhoushoujianwork/easyeda-agent/releases/expanded_assets/v1.27.0)的固定 SHA-256 校验并启动本机服务。找到已有服务时不主动重启。已安装其他版本的用户先看下节。
2. 复制结果中 `extension` 显示的文件路径。默认路径是用户主目录下的 `.easyeda-pcb-craft/1.27.0/easyeda-agent-connector.eext`。Windows 可把 `%USERPROFILE%\.easyeda-pcb-craft\1.27.0` 粘贴到文件选择框。**在 EDA 网页内操作**，进入「高级 → 扩展管理器」，选择本地导入并选取该文件。它是 EDA 扩展，不能装到浏览器的扩展管理页面。
3. 在「已安装」选中 **EDA Agent Connector**，启用扩展，在「配置 / Config」中打开「允许外部交互」。这会允许本地工具与编辑器交互，具备操作工程的能力。请本人核对扩展来源和权限。若浏览器另行请求本地网络权限，只在确认目标站点和用途后允许。见[上游安装与连接说明](https://github.com/zhoushoujianwork/easyeda-agent/blob/main/.agents/skills/easyeda-agent/references/environment-setup.md)。
4. 保持登录状态并激活目标 PCB。若当前页面未加载连接器，先保护未保存内容，再按需重新打开网页工程。选 3 或运行 `python scripts/eda.py web`。收到工程、PCB 文档标识和器件数后才算读取成功。

### 已安装、再次使用与离线准备

- 如果已有 `easyeda` 和匹配的扩展，先用 `doctor` 和 `web`。服务未运行时选 6。脚本依次使用 `EASYEDA_CLI` 指定的路径、校验过的受管文件、PATH 及用户常见安装位置。显式路径应指向可信程序。若有不同版本运行，先核实 CLI、服务与扩展，别直接覆盖仍在使用的环境。CLI 与服务采用同一发布版，扩展用匹配的主次版本。
- 脚本启动的服务禁用自动更新其他技能及后台自动保存，仍可由获准的编辑操作显式保存。默认使用本机 60832 端口。只读检查不会自动启动社区服务。浏览器关闭后服务可能仍运行，若确定为自己启动且无其他任务使用，用输出的 `cli` 路径执行 `daemon stop`。已有服务沿用原配置。
- 只想下载和校验时用 `python scripts/eda.py setup-web --prepare-only`。缓存根目录可由 `EDA_CRAFT_HOME` 指定，受管文件在其版本子目录，不改 PATH。支持上游发布的 Windows x64、macOS 和 Linux 的 x64、ARM64 包。其他平台以发行方实际提供为准。
- GitHub 访问不畅时，从同一版官方发布页取得 `easyeda-agent-connector.eext` 和对应的 `easyeda_windows_amd64.exe`、`easyeda_darwin_arm64` 等平台文件，放入同一文件夹。运行 `python scripts/eda.py setup-web --from-dir "下载目录"`。校验失败先核对版本和文件，脚本不覆盖已存在的不同文件。
- 多个网页打开时，用 `python scripts/eda.py web --window WINDOW_ID --pcb PCB_UUID`。从 `doctor` 的 `web.browsers` 取值，重连后重读。自动入口只接受明确报告为浏览器的窗口。

## 怎么确认连上了

`doctor` 的 `ok` 表示诊断执行完成。看各通道的 `connected`，再查看会话或浏览器列表。服务在线但列表为空时，仍无法操作工程。以下是一次 `web` 成功返回的节选，数据为虚构。

```json
{
  "ok": true,
  "projectName": "练习板",
  "documentUuid": "example-pcb",
  "documentType": "pcb",
  "componentCount": 12
}
```

`desktop` 和 `web` 只读成功需确认活动页为 PCB 且器件数量可读。这个数字可以为零。退出码 0 表示所选命令完成，1 表示已执行的原生检查未通过，2 表示缺少输入、连接或验证条件。输出可能含本机路径、窗口标题和工程标识，公开反馈前请先脱敏。

| 现象 | 下一步 |
|---|---|
| 桌面可读、网页未连接，或反过来 | 只用所选路径，另一条通道可以保持关闭 |
| 服务已启动但 browsers 为空 | 检查当前浏览器的实际工程、扩展启用与外部交互权限。没有打开工程时，停留在首页可能不会注册 |
| 当前文档为原理图 | 点击 PCB 标签再读。脚本不会自行切页 |
| 身份漂移或多个窗口 | 按实际窗口和 UUID 指定目标，检查期间不要切页 |
| 读取超时 | 检查宿主是否仍在处理请求。超时不代表操作已取消，禁止盲目重发 |

下一步可对助手说：

> 使用 $easyeda-pcb-craft，连接我刚才选定的网页 PCB。先只读列出工程、目标板、元件数量及主要网络。不要保存、重铺或跑 DRC。

助手应按[现场操作](editor-operations.md)读取规则、板框、铜和焊盘。命令行示例里的 `easyeda` 如未加入 PATH，使用诊断结果中的 `cli` 绝对路径。使用 PowerShell 时可用 `& $Cli health`，其中 `$Cli` 是该路径。真正改板前先核实目标、允许的修改范围和当前备份。
