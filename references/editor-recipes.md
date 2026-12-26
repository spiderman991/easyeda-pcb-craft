# 从只读坐标到局部走线计划

先按[现场操作](editor-operations.md)确定工程、Board、PCB、关联图页、授权边界和当前版本。现场读取与离线计划分开。下面的写入参数只用于生成计划，不能整段提交。只有用户已授权对应修改、实际待改版已备份、身份和保护区刚复核通过时，才能逐项实施。只摆件时，试线留在草图或获准的副本。

## 1. 在同一宿主读取实测端点

**桌面客户端。** [官方 CLI](https://prodocs.lceda.cn/docs/cli-for-ai.md) 的会话只属于客户端。下例从 Skill 根目录执行。用国内版 `lceda-pro`，国际版取本机实际命令名。先运行 `python -B scripts/eda.py desktop --session $SessionId --pcb $B`。按结果核实工程 UUID `$P`、PCB UUID `$B`、标签页 `$Tab` 和器件数 `$ExpectedCount`，不要把会话号当作标签页 ID。

[固定只读脚本](../scripts/read_placement.js) 逐器件调用 [getPrimitivesBBox([id])](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitive.getprimitivesbbox.html)，记录全板器件的外包框、姿态和锁定状态，仅对请求的位号读取器件焊盘。以 PowerShell 7.3+ 的标准原生命令参数传递为例。将 `$Request` 设为[焊盘试摆请求](pin-placement.md)的路径，`refs` 需包含请求中的所有源和目标器件。将 `$Placement` 设为工程外的新 JSON 绝对路径，父目录须已存在。

```powershell
$InputJson = @{project=$P; pcb=$B; tab=$Tab; refs=@("U1","C1")} | ConvertTo-Json -Compress
$Raw = lceda-pro invoke --session $SessionId --code-file scripts/read_placement.js --args $InputJson
if ($LASTEXITCODE -ne 0) { throw '只读采集失败' }
$Response = ($Raw -join "`n") | ConvertFrom-Json -ErrorAction Stop
$Value = $Response.value
$Capture = $Value.capture
if ($Response.ok -isnot [bool] -or !$Response.ok -or
    $Value.format -cne 'easyeda-pcb-craft/placement-v1' -or $Value.units -cne 'mil' -or
    $Capture.identityVerified -isnot [bool] -or !$Capture.identityVerified -or
    $Capture.projectUuid -cne $P -or $Capture.documentUuid -cne $B -or $Capture.tabId -cne $Tab -or
    $Value.components.Count -ne $ExpectedCount -or !$Value.components.Count) {
    throw '身份、格式或器件数量不符，重新取证'
}
$Value.partial
$Bytes = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $Value -Depth 50 -ErrorAction Stop))
$Stream = [IO.File]::Open($Placement, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
try { $Stream.Write($Bytes, 0, $Bytes.Length) } finally { $Stream.Dispose() }
python -B scripts/place_by_pin.py "$Placement" "$Request"
```

只保存响应的 `value`。格式 `placement-v1` 的单位为 mil，Y 向上。未请求焊盘的器件保留为外包框障碍，`availability.pads` 为 `not_requested`。此文件仅供摆件筛选，不能替代 `pcb dump --include-copper`、布线基线或恢复备份。脚本拒绝外框缺失、位号缺失或重复、身份切换及前后姿态不一致。即使成功，各次读取间仍可能发生编辑。若会话超时，先等当前操作结束。原生接口含预览能力，本节只做过模拟接口与试摆脚本联测，未在现场编辑器试运行。

**网页版。** 使用[已连接的网页窗口](quickstart.md)与对应社区 CLI 路径 `$Cli`。本例以窗口 `$W` 选路，重连后重取窗口。不要把桌面会话号传给网页端。逐条检查退出状态，`$Before` 与其 `.capture.json` 伴随文件均须是新路径。

```powershell
python -B scripts/eda.py web --window $W --pcb $B
& $Cli pcb group list --window $W --json
& $Cli pcb list --window $W --include-pads --include-bbox
& $Cli pcb dump --window $W --include-copper --out $Before
```

只取一个端点可用以下离线查询。传入刚核对的工程、PCB、窗口和快照。先看 `partial`、各类 `availability`、`capture.missing`、`unsupported` 及响应中的 `staleRisk`。采集缺项会影响当前操作时，先补测。

```powershell
$D = Get-Content -Raw -Encoding utf8 -LiteralPath $Before | ConvertFrom-Json
$C = $D.capture
if (!$P -or !$B -or !$W -or $C.identityVerified -isnot [bool] -or !$C.identityVerified -or
    $C.projectUuid -cne $P -or $C.documentUuid -cne $B -or $C.windowId -cne $W -or
    $C.documentType -cne 'pcb') { throw '快照身份不匹配' }
function Read-CraftPin($Ref, $Number) {
    $Part = @($D.components | Where-Object { $_.designator -ceq $Ref })
    if ($Part.Count -ne 1) { throw "位号缺失或重复 $Ref" }
    $Pad = @($Part[0].pads | Where-Object { [string]$_.padNumber -ceq $Number })
    if ($Pad.Count -ne 1 -or [string]::IsNullOrWhiteSpace($Pad[0].net)) {
        throw "焊盘或网络不唯一 $Ref.$Number"
    }
    $Pad[0]
}
$A = Read-CraftPin 'U1' '3'
$Z = Read-CraftPin 'C1' '1'
if ($A.net -cne $Z.net) { throw '端点异网，回查原理图' }
$Net = $A.net
$A,$Z | Select-Object primitiveId,padNumber,net,x,y,layer,rotation,shape
```

## 2. 把坐标变成摆件计划

- PCB 数据为 mil，右上为正。用位号、焊盘号、网名和层同时复核。板坐标焊盘不再加器件原点。器件的 `x,y` 是封装锚点，`center` 是外包框中心。两者都不能替代实际焊盘中心。底层用非对称焊盘确认方向。一般 [PCB 坐标与多边形源数组的 Y 方向有别](https://prodocs.lceda.cn/cn/api/guide/)。
- 整组平移时，从基准焊盘当前点 A 到目标 T 算 `dx=Tx−Ax, dy=Ty−Ay`。每个锚点及焊盘都加相同偏移，角度、层、锁定不变。先检查位号唯一、无锁定、成员齐全，另查原生 UI 组。社区虚拟组不等同于 UI 组，也不会带走线和过孔。已有布线超出本次范围时，换一个方案。
- 改朝向时，先试一个器件。核实角度正方向后，同面绕基准 O 逆时针 90° 的候选锚点为 `(Ox−(y−Oy), Oy+(x−Ox))`，角度同步增加 90° 并取模。换面需要另取实际镜像后的焊盘。旋转后重读，再按焊盘残差平移。若以外框对齐，单独用 `--center`，禁止与旋转合成一步。虚拟组没有整组旋转命令，不用 `--break-group` 绕过。

以下 PowerShell 只构造**互斥的候选参数数组**，不调用任何程序。各变量取已核实的图元 ID 和测量值。姿态补丁示例为 UTF-8 JSON `{"rotation":90}`，表示目标绝对角度。多窗口写前重新核实 `$W` 与 `$P` 的绑定，写命令另用 `--doc` 固定目标。

```powershell
$Bind = @('--window',$W,'--doc',$B)
$GroupPlan = @('pcb','group','move','--group',$Group,'--dx',$Dx,'--dy',$Dy,'--json') + $Bind
$MovePlan = @('pcb','move','--ids',($ComponentIds -join ','),'--dx',$Dx,'--dy',$Dy) + $Bind
$TurnPlan = @('pcb','modify','--id',$Id,'--patch-file',$PatchFile) + $Bind
```

## 3. 从端点到折线、换层与原生弧

选 A 与 Z 前先对原理图复核同网支路，不能跨串阻、磁珠或分流器短接。已有线从实测端点接起。核对真实铜形和孔，异形盘的锚点可能在铜外。多层焊盘层号 12 不能直接当走线层。按[整组通道试布](placement-routing.md)检查线序、间距和回流后再定走线层。

例如同层两点 A=(100,200)、Z=(400,320)，单位 mil。先水平后斜走可取折点 (280,200)，先斜走可取 (220,320)。把两种方案都与邻线对照。删零长段、合并共线段。逐段检查整段铜宽和端帽。跨层时前一段终点、过孔中心、后一段起点完全相同。以下均为参数计划，不含调用。

```powershell
$LegPlan = @('pcb','track','--net',$Net,'--layer',$Layer,'--width',$Width,
             '--x1',$Ax,'--y1',$Ay,'--x2',$Bx,'--y2',$By) + $Bind
$ViaPlan = @('pcb','via','--net',$Net,'--x',$X,'--y',$Y,'--hole',$Drill,'--diameter',$Outer) + $Bind
```

桌面端把同一计划映射到下列官方方法。调用前按[现场操作第 4 节](editor-operations.md)检查目标和保护区，每次只允许一项已授权修改。每项写完重新查询。不要执行官方示例中的随机测试图元创建或删除。

| 计划 | 官方方法与参数顺序 |
|---|---|
| 单件绝对姿态 | [pcb_PrimitiveComponent.modify](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivecomponent.modify.html) 传 `id, {x, y, rotation}`，只保留需要改的字段 |
| 每段折线 | [pcb_PrimitiveLine.create](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitiveline.create.html) 传 `net, layer, ax, ay, bx, by, width` |
| 普通过孔 | [pcb_PrimitiveVia.create](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivevia.create.html) 传 `net, x, y, holeDiameter, diameter`，外径大于正孔径，盲埋孔另查层对与规则 |
| 原生弧 | [pcb_PrimitiveArc.create](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivearc.create.html) 传 `net, layer, ax, ay, bx, by, arcAngle, width`，角度有符号，绝对值在 0° 与 360° 之间，不含端点 |

社区 v1.25.2 的 `pcb` 帮助中没有单弧创建子命令。网页端需要原生弧时，使用可核实的专业版扩展环境或 GUI。不能把客户端 `invoke` 发给网页，也不能用全板美化代替指定弧。先按[圆板采样](power-sensing.md)确定共同圆心、半径、扫角与切向。用已知弧校准符号，核对中点位于预期一侧，防止起止相同却绕错方向。

## 4. 用另一轮读取决定下一步

网页端先核实当前窗口，将 `$From`、`$To` 设为真实的“位号.焊盘号”。为 `$After` 和伴随文件选用新的路径，禁止覆盖基线。

```powershell
& $Cli pcb track-list --window $W --net $Net --precise
& $Cli pcb via-list --window $W --net $Net
& $Cli pcb net-path --window $W --from $From --to $To --net $Net --json
& $Cli pcb dump --window $W --include-copper --out $After
```

1. 网页端检查 `precision`、`preciseFallbacks`、`arcsAvailable`。混合精度时逐个核对降级 ID。过孔精读不加 `--fast`。同层路径加 `--layer` 会排除过孔，指定经过某盘可用 `--through`。未证明路径还要另查实铜、平面和弧中部接入。
2. 桌面端新开一轮只读调用，重跑第 1 节，分别取 `eda.pcb_PrimitiveLine.getAll(net)`、[圆弧](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivearc.getall.html)及[过孔](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivevia.getall.html)各自的 `getAll(net)`。逐项等待返回，用 getter 导出几何。不要复用写入返回对象。
3. 将前后同网、同层、同线宽的共线段投影到计划轴，合并相接区间，查缺口、超出和旧端残铜。另查重复段。弧比较端点、带符号扫角、半径和相切，过孔比较位置、孔径、外径及层对。复查移件后每个焊盘的网络和实际偏移。全量快照另比非目标对象和手改区。出现额外差异或超时先停止本批，按[保存重开和异常恢复](editor-operations.md)处理。

**核对范围**　桌面端参考本机 4.1.140 可执行文件版本与官方文档，含[器件属性](https://prodocs.lceda.cn/cn/api/reference/pro-api.ipcb_primitivecomponent.html)、[器件焊盘](https://prodocs.lceda.cn/cn/api/reference/pro-api.pcb_primitivecomponent.getallpinsbyprimitiveid.html)和[焊盘属性](https://prodocs.lceda.cn/cn/api/reference/pro-api.ipcb_primitivepad.html)。社区端核对了本机 `easyeda --version`、`pcb` 及相关子命令帮助和 v1.25.2 的 [CLI](https://github.com/zhoushoujianwork/easyeda-agent/blob/v1.25.2/internal/app/cmd_pcb.go)、[虚拟组](https://github.com/zhoushoujianwork/easyeda-agent/blob/v1.25.2/internal/app/cmd_pcb_group.go)、[连接器](https://github.com/zhoushoujianwork/easyeda-agent/blob/v1.25.2/extension/src/actions.ts)。本节未连接现场编辑器验证。受管安装版本可能不同，以实际路径的帮助和本机 API 签名为准。
