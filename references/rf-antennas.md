# 射频馈线、板载天线与卫星定位

先读实装料号后缀、封装版本、天线位置与整机朝向，再决定哪里要挖空、哪里要保留参考地。把天线辐射区、模组接地区、馈线、匹配网络、连接器过渡分开标。各自按原厂图核对层、尺寸和起止位置。仅有封装外框时，不据其推定天线边界。

## 1. 先选对结构

| 实装对象 | 先固定什么 | 容易做反的地方 |
|---|---|---|
| ESP32-S3-WROOM-1 板载 PCB 天线 | 确认天线端、馈点左右及可利用的板边 | 辐射区留空，同时保留靠模组主体一侧的地铜和接地孔 |
| ESP32-S3-WROOM-1U 外接天线 | 核实模组自带同轴座、对配插头及电缆出口 | 不沿用 -1 的天线禁区。天线移到线缆末端，需核实实际安装处 |
| ESP32-S3 独立芯片加板上射频电路 | 从 LNA_IN 脚到匹配网络、馈线、天线或板上同轴座 | 直通馈线要有连续参考，局部调谐支节或座下挖空另按图处理 |
| u-blox SAM-M10Q 内置陶瓷贴片天线 | 先为模块留出居中的实际地平面及朝天视野 | 模块下保留实地、避开信号线。不能套用板边 PCB 天线的挖空方法 |

## 2. ESP32-S3 模组怎么靠板边

按[模组手册 v1.8 图 3-1](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=10)辨认后缀。再看[乐鑫硬件设计指南图 24–26](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf#page=33)。实操时按当前版本图名复核，尤其注意馈点在左或右。

1. 先试天线端伸出底板、馈点靠板边的方向。叠加外壳、电池、屏幕排线、紧固件和邻板，比较两种允许朝向。天线下方即使没有元件，也要逐层检查走线、地铜和金属结构。
2. 天线无法伸出时，仍优先让馈点靠边。按图 26 评估从天线两侧和下方移去底板材料，避免把模块摆在板心再四面开槽。切板涉及机械基线，未获授权时仅标冲突与可选方案。该版指南另建议整机壳内为天线向各方向留至少 15 mm 空间。底板切口按图确定，不能直接把 15 mm 当成切口宽度或其他模组通用规则。
3. 换为 -1U 时，按[图 10-2、10-3](https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=42)核对座的位置、扣合方向及插头高度。按实际线缆规格留弯曲半径、压接工具与拆卸空间。固定线缆后再检查天线靠近金属壳、电池和线束的位置。不要在底板上给模组另拉一根并不存在的射频引脚。

**公开板反例。** [实战派 ESP32-S3 快照](https://github.com/zhoushoujianwork/easyeda-agent/blob/87bc690563209ef0f53366357198d89409ce2d79/internal/app/testdata/boards/lckfb-szpi-esp32s3.json)中 U1 为 ESP32-S3-WROOM-1-N16R8。按顶视 mil 坐标，U1.1、U1.2 位于 (533.5,1121.8)、(533.5,1071.8)。可用两脚和另一侧引脚对齐封装图。器件外框上沿约 1422.12，板框外包矩形上沿约 1421.26。两值相减不能得到天线伸出量。该快照报告 14 条候选轮廓，缺真实切口与实铜证据，须回读板框和内层。

## 3. 独立芯片与同轴座之间怎么走

按[乐鑫图 7](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf#page=15)追 LNA_IN、芯片侧 CLC 和天线侧调谐位置。[该版第 1.4.4 节](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf#page=29)要求芯片侧 0201 匹配器件靠近引脚，两只并联电容错向摆放。这里不能为了整齐把它们改成同向。逐只核对接地路径。天线侧匹配靠近天线。实际网络按原理图和装配选项逐段确认，不能把不同板上的调谐值直接抄过来。

- 对照[四层参考图 17–20](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf#page=28)。本例主馈线目标为单端 50 Ω。按实际叠层、介质厚度、铜厚、阻焊及侧地间距核算线宽。该例主馈线走外层，保持线宽连续、不打换层孔、不留测试分叉，必要时用斜切或相切弧。检查地孔列、参考面、焊盘过渡和邻近时钟，避免 UART、USB 与馈线交叠。
- 图 19 的特定四层调谐支节采用第三层参考，第二层局部避空。按该版说明，0402 及更大封装无需此支节。图 20 的 IPEX 座按该图检查座下各层净空。两者都不能扩大成整段馈线挖地。若选择另一同轴座，改查其推荐焊盘、中心触点和屏蔽焊脚回流。不要拿独立板端座的避空去改带座模组的底板。

## 4. SAM-M10Q 的地平面和净空分别怎么查

[u-blox UBX-22020019 R02 图 20–22 与 §4.4](https://content.u-blox.com/sites/default/files/documents/SAM-M10Q_IntegrationManual_UBX-22020019.pdf#page=60)以 50 × 50 mm 地平面居中布置为参考。小于 40 × 40 mm 时性能可能明显下降。量的是连续有效地，而非整板外形。孔槽、分割及密集信号会破坏有效面积。结合实装朝向检查每边建议 10 mm 的周围留空和天线到外壳至少 5 mm 的距离。这些数据仅适用于该型号及对应版本。

对照图 21，在模块下方保留实地和地过孔，禁止信号从下方穿过。按[第 61–62 页](https://content.u-blox.com/sites/default/files/documents/SAM-M10Q_IntegrationManual_UBX-22020019.pdf#page=61)，信号确需从顶层换至其他层时，换层处离模块边缘至少 20 mm。这是对信号换层位置的要求，区别于 10 mm 的周围器件留空，不适用于模块下用于接地的过孔。检查该区域的实际可用长度，避免近旁的高速时钟、开关电源和发射天线。若底板太小，明确列出达不到的距离，先比较改变位置、分板或另一种天线方案。未经确认不换型、不改板框。

## 5. 在嘉立创复核

按[专业版禁止区域](https://prodocs.lceda.cn/cn/pcb/place-prohibited-region/)分别核对导线、元件、填充、铺铜和内电层的选项及生效层。只禁止铺铜不会自动禁止走线。另查过孔、封装内图元和板背。对 GNSS 模块下方，仅按要求限制信号，避免误挖必要地铜。修改后按授权重铺，逐层复核实际填充。只审查时使用已有实铜，过期或不可读则注明缺口。

保留同一视角的板边、馈线参考层与装配叠图。把几何、阻抗计算、匹配及整机测试分列。Wi-Fi 装壳后比较吞吐和距离，GNSS 在相同视野与安装姿态下比较载噪密度比和跟踪稳定性，分别切换邻近发射机或噪声源定位干扰。未经测量不得从 DRC 推断接收灵敏度或天线效率。
