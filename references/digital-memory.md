# FPGA、SoC 与外部存储器

先确认控制器型号与封装、存储器代际和位宽、颗粒数、片选与实装方案、接口速率和板厂叠层。按控制器手册确认每项预算从哪里量到哪里。缺少封装延迟或实际介质参数时可以核对引脚、出口和拓扑，时序保留待核。以下图号对应所引版本，参数不可移用到别的控制器。

## 1. 先确定球阵出口和电源通道

1. 把原理图球号、PCB 焊盘号和实际引脚约束并排核对。先找 A1，再用两个非对称引脚排除底视图镜像。FPGA 分别核实 Bank 的 VCCO、电平标准、参考电压、时钟和专用引脚。按 [AMD PG150 DDR4 引脚规则](https://docs.amd.com/r/en-US/pg150-ultrascale-memory-ip/DDR4-Pin-Rules)核实目标 IP 的 DQS 专用位置及其数据组。即使某些位允许互换，仍需设计变更授权，并同步原理图、网表、引脚约束和 IP 校验结果。不能仅凭飞线交叉换脚。
2. 在嘉立创高亮最内排需要逃出的信号、相邻电源球与地球，叠加各层的过孔环、反焊盘和背面去耦。先在最挤的一列计算通道。两只同径圆盘的中心距为 p、盘径为 d，直线通过最窄处至少需满足 `p − d ≥ 线宽 + 两侧所需净距之和`。再按真实斜向出脚、孔到线、阻焊和落孔位置检查。比较外排直出、内排短线接孔与板厂确认的盘中孔方案。普通通孔不能直接替代已按工艺填孔盖帽的盘中孔。[AMD UG1099 封装与扇出图](https://docs.amd.com/r/en-US/ug1099-bga-device-design-rules/Recommended-BGA-Ball-Pad-Via-and-Trace-Dimensions-for-1.0-mm-0.92-mm-0.8-mm-and-0.5-mm-Devices)
3. 获准走线后，使用[扇出布线](https://prodocs.lceda.cn/cn/pcb/route-fanout-routing/index.html)时只选试验区域内的焊盘。看孔列是否把内层供电割成窄颈、挤掉下一个字节组，或迫使去耦绕到远端。以 7 系列为例，分别追 VCCINT、VCCAUX 和各 Bank VCCO 从电源面到球的路径，再看去耦两端到相应电源及地平面的回路。背面器件离球近也可能因两过孔离得远而增加环路。按[UG483 第 2 章](https://docs.amd.com/api/khub/documents/6L8DUUei7ZCE78qwQafC3A/content#page=30)和[UG1099 电源通道](https://docs.amd.com/r/en-US/ug1099-bga-device-design-rules/Power-Delivery-to-the-FPGA)复查。信号已逃出仍要验证载流、压降和供电噪声。

## 2. 先排拓扑，再调 DDR 时序

对照 [TI SK-AM62B-P1 Rev B 顶视图 2-2](https://www.ti.com/lit/ug/spruj40f/spruj40f.pdf#page=6)与[存储子系统原理图示意](https://www.ti.com/lit/ug/spruj40f/spruj40f.pdf#page=32)。图中 DDR4、eMMC 与 OSPI 分属不同接口。试摆时先从 SoC 球阵标出各自出口，再比较存储器朝向，给 DQS、地址与邻组留通道。图示的一颗 x16 DDR4 有低、高两个字节组，不能因只有一颗存储器就把 16 根 DQ 都对同一根 DQS 调长。照片不提供内层走向或阻抗证据。

| 目标板条件 | 在板图上该追到哪里 |
|---|---|
| AM62x 接两颗 x8 DDR4 | [SPRAD06C 图 2-5 至 2-8](https://www.ti.com/lit/an/sprad06c/sprad06c.pdf#page=15)中，CK 和地址控制线采用飞越拓扑，沿同一顺序经过两颗器件，不分成平衡 T 形，末端按各自电路端接。分别记录引入段、颗粒之间、每颗短支路和端接尾段。逐颗比较地址控制相对 CK 到达时间。首颗超差时，在第二颗之后补长无助于首颗。单颗实现按单颗规则去掉颗粒间段 |
| 同系列改接 LPDDR4 | [图 3-4、3-5 及表 3-6、3-7](https://www.ti.com/lit/an/sprad06c/sprad06c.pdf#page=26)中 CK0 和地址控制采用点到点连接。重新核对终端、摆向及延迟基准，禁止直接沿用双颗 DDR4 分支和终端 |
| 每个数据组 | 对照实际映射高亮本组 DQ、DQS 正负和适用的 DM、DMI 或 DBI。先让 DQS 成对出脚，邻近数据位同行，逐段查跨层返回。分别检查 DQS 对内、数据对本组 DQS、组间及 CK 对 DQS 的适用限制。按控制器要求分开核实读写和训练条件 |

## 3. QSPI、OSPI 与 SDIO 按实际采样方式摆件

- **闪存。** 从实装 BOM 和启动配置确认位宽、采样源、串阻和备用封装。SK-AM62x 的 OSPI 与 QSPI 共用位置时，以高四位数据串阻是否装配为线索，再追实际支路。按 [AM625 手册图 8-1 至 8-3](https://www.ti.com/lit/ds/symlink/am625.pdf#page=238)区分内部回环、芯片外同一 PCB 上的回环与存储器返回 DQS。图 8-2 的 LBCLKO → DQS 以约两倍单程时钟延迟为目标，但若[O16 保持时间要求](https://www.ti.com/lit/ds/symlink/am625.pdf#page=239)超过闪存可提供的值，手册允许缩短这条回环以增加保持余量。图 8-3 的存储器返回 DQS 则按单程时钟核对。错把两者都拉成与 CLK 等长会破坏原设计意图。
- **SDIO。** 区分固定无线模块与可拔卡。分别追时钟源到负载、CMD 和 DAT 的双向路径以及接口供电。以 [AM625 系列 MMC2 连接检查](https://www.ti.com/lit/ug/sprado3b/sprado3b.pdf#page=61)为例，时钟串阻靠处理器输出脚，下拉靠负载输入。别为阻容排齐把两者堆到一起。卡座方案另查插拔保护、卡检测、电压切换与电平转换器方向，计入器件延迟，核对断开选装件后留下的支线。

## 4. 在嘉立创复核逻辑通路

获准设置规则时，跨串阻的信号在「设计 → [xNet](https://prodocs.lceda.cn/cn/pcb/design-xsignals/)」按源、目标和途经器件预览。排除测试支路，确认两侧实际网络仍各自独立。多负载逐端点核上游共用段，避免把整网总长当作到每颗器件的距离。只读检查时沿现有记录逐段统计，不新建组。

若版本支持[信号时间等长](https://prodocs.lceda.cn/cn/pcb/design-time-equal-length/)，按位号和球号核对引脚延迟表，查层叠介电常数、焊盘和过孔延迟，按需要用 ps 配置范围及公差。默认 0 ps 不能证明没有封装或过孔延迟。以 AM62x 的 LPDDR4 表 3-7 为例，预算从 SoC 裸片到 DRAM 引脚，已含 SoC 封装，勿重复计入或额外算到 DRAM 裸片。

**调长前先算方向。** 假设两路的封装延迟分别为 70、50 ps，板上传播分别为 200、215 ps，则总计 270、265 ps。只看板级会把第一路当成较快的一路。应先判断 5 ps 是否已满足本组要求，再考虑补偿。完成后逐层看蛇形自耦、参考铜和邻组出口，列出最差端点、预算、实值及未计项。原生 DRC、信号完整性仿真和目标速率实测分别报告。
