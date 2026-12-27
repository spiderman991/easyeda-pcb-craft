# 离线对比工具

本页脚本只读本地文件，无需安装第三方库或连接编辑器。在技能根目录运行。Python 3.9 以上，命令示例使用 PowerShell，将文件路径和变量换成自己的。其他终端把变量替换为实际值即可。输出 UTF-8 JSON，可能含私有标识、网名及坐标，报告留在项目的私有工作目录。

## 1. 盘点原生导出文件

```powershell
python -B scripts/pcb_diff.py list 'before.epro2'
python -B scripts/pcb_diff.py list 'after.epro2'
```

每份结果的 `pcbs` 列出 PCB 文档 UUID、标题、所属 Board、各类有效记录数、空记录数与阻止比较的原因。逐份核对目标。空白 PCB、缺少 `META.board` 的片段可能仍能盘点，但无法用于后续比较。两个不同工程可能继承同一份标识，还需核对来源和修订关系。

- 适用范围是[专业版格式文档](https://prodocs.lceda.cn/cn/format/index/)所述记录格式中的一部分。只接受带 `DOCHEAD` 分段、每行一条记录的 UTF-8 `.epru`，或恰含一份此类成员的 ZIP 形式 `.epro2`。不解压到磁盘。源流上限 256 MiB，单行上限 32 MiB。
- `source_sha256` 是所读 **.epru 数据流**的 SHA-256。它既不覆盖包内所有附件，也不表示压缩包已试恢复。需要整包校验时另用 `Get-FileHash -Algorithm SHA256 -LiteralPath 'before.epro2'`。
- 空记录作为删除痕迹单列。遇到 PCB 文档删除标记、重复 PCB UUID、同一 PCB 同类 ID 重复、结构不明或解析失败即拒绝推演历史。请使用原生编辑器导出的单一、完整、无歧义的版本。不要改扩展名、删除异常行或将两个日志拼在一起。
- 不直接支持数据库、旧版数组格式、文件夹工程、第三方 `pcb dump` JSON 或缺少文档头的单页源码。非 PCB 文档只用于划分边界，不查原理图、库、附件或其他文档的变更。工具不能识别所有语义错误、完全缺失的对象类别或恰好在行尾截断的文件。

## 2. 比较局部修改

```powershell
$PcbId = 'paste-pcb-document-uuid'
python -B scripts/pcb_diff.py diff 'before.epro2' 'after.epro2' --pcb $PcbId
python -B scripts/pcb_diff.py diff 'before.epro2' 'after.epro2' --pcb $PcbId --expect 'LINE:demo1' --expect 'LINE:demo2' --limit 0
```

先根据已批准的局部计划确定预期对象。每个 `--expect` 指**一个应发生变化的对象**，格式为类型、冒号和完整 ID，不接受整网通配。第二条示例只预期两段虚构的线发生变化。检查以下字段。

| 字段 | 用法 |
|---|---|
| `changes`、`details` | 变更总数、对象、增删改类别、前后定位字段和变化的字段名。默认显示 30 条，未列入预期的在前 |
| `unlisted` | 实际变了、计划没有列出的对象数。先定位意外变化 |
| `expected_but_unchanged` | 应变却未见差异的键，包括写错或并不存在的键 |
| `omitted` | 未展示的详情数。非零时用 `--limit 0` 看完整结果 |

只比所选 PCB 的有效对象记录体。键顺序和头部票号不计，数组顺序保留，数值按十进制精确比较，布尔值与数字分开。定位字段保留原始坐标，小数可能以字符串输出，先校准单位和方向。重编号显示为删旧增新。参照[局部改板](local-edits.md)再查几何覆盖和相邻对象。

**退出 0 仅说明变化的对象集合与预期相符。** 例如只准改线宽，预期内同一段线被换网，仍可能退出 0。逐项检查 `changed_fields`、新旧值、数量与几何，复杂字段回原始记录核实。若未传预期项，任何变化都会使比较退出 1。想保护其他板时分别对它们执行无预期项的比较。

## 3. 逐脚核对

将实际原理图管脚清单规范成 UTF-8 逗号 CSV，允许 BOM，表头 `ref,pin,net`，可加 `state` 列，列序可换。一个实体一行，不要合并相同编号。以下为可保存成 `sch.csv` 的虚构例子。

```csv
ref,pin,net,state
J1,01,VIN,connected
J1,02,GND,connected
U1,3,,nc
```

将 PCB 焊盘导出成同样的列，或用受支持的原生文件作为第二个输入。**第一项始终是已规范化的原理图 CSV**，脚本不会从工程自动解析原理图。

```powershell
python -B scripts/pincheck.py 'sch.csv' 'pcb.csv'
python -B scripts/pincheck.py 'sch.csv' 'after.epro2' --pcb $PcbId
```

- 位号、编号、网名只去除两端空白。区分大小写和前导零。显式 `nc` 需空网名且已有未连接依据，`connected` 要有网名，`unknown` 一律复查。缺省状态按有网名为已分配、无网名为未知。字符串 `NC` 写入网名列仍是一个网名。
- 同一位号与编号出现多次时保留每一行。按 `issues` 看双方具体行号或实体盘、缺失、冲突、未知和重号。多单元符号、内部共脚或多个同号散热盘可能合理，分别核实后记下依据。
- 原生读取只支持通过 `ATTR.Designator` 关联器件、键为 `["PAD_NET", 器件ID, 编号, 实体盘ID]` 的记录。空网一律未知。器件缺少整个焊盘映射或存在独立 PAD 时，另在 `native` 报数量或位号，退出 1，须看原件。无清晰映射的版本改用已核实的双 CSV。
- 若两表都遗漏同一行，脚本无法察觉。对照原图页数、器件数、真实封装焊盘数和不转板清单。网络分配一致不代表电气接通。

## 4. 把选定直线原位投影到另一外层

想知道一段底层短线能否原样移上去时，先找出[两孔间的整条支路](routing-aesthetics.md)。取同版 easyeda-agent `pcb dump --include-copper` 的 mil 快照。核对工程及 PCB 身份、观测时间、图层和读数精度。用 `copper.lines[].primitiveId` 逐段指定 1 至 128 个不重复 ID，选同一有名网络、同一外层的直线。下例的 ID 和 6 mil 均为演示值，需换为本板实际值。

```powershell
python -B scripts/project_traces.py board.json --line t17 --line t18 --onto 1 --clearance-mil 6
```

- `--onto 1` 从底层投影到顶层，`--onto 2` 反向。原 XY、宽度不变。逐对检查目标层的异网直线，按有限线段最近距离减去两线半宽之和，含圆端帽。单次只支持一个正净距值。不同网类的约束不同时分开核实。
- `hits` 按图元对列出中心线相交或重合、实体铜相触或重叠、未达给定净距三种情形。`signed_gap_mil` 为上述有符号差值。`affected_nets` 按网名去重，空网名须单独认领。原板分层投影出现交会不代表原板短路。
- 返回 1 表示投影有冲突，0 仅表示在上述直线对里没有发现冲突。2 表示参数、文件、身份或采集状态不满足要求。若缺少单位字段，按该 Agent 快照契约读取 mil。不能把其他格式伪装成快照。
- 对照 `selected_ids`、`selected_length_mil`、`partial` 和图层视图核对是否选全。脚本不判断所选线是否连续，不查同网分叉、弧、过孔、焊盘、实铜、禁布、参考面、阻抗或时序。即使返回 0，仍需单独复查这些对象和原生规则。脚本不移线、不删孔。

## 退出码与自测

`0` 表示完成盘点或所比较的数据符合上述条件，`1` 表示有差异或需人工核对，`2` 表示输入、格式、目标身份或参数错误。检查标准错误输出。盘点返回 0 仍需看每页的 `comparison_blockers`。这些工具都不执行原生 DRC。

在技能目录运行 `python -B -m unittest discover -s tests -v`，只在系统临时目录生成合成样本。无需联网。
