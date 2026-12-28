# 同一块板上，哪些地方值得改

从一条具体的改板建议出发，把预期收益写在对应的网络旁边。先在同一版板图里找能否决它的证据，再比较剩下的方案。以下为公开工程中的几何观察和设计推演，没有改动作者的板，也没有这些实物的测试结果。尺寸均为 mm。

## VESC 电调 · 三相重复，先分清哪些可以复制

资料来自 Benjamin Vedder 的 [VESC 公开硬件](https://github.com/vedderb/bldc-hardware/tree/f1c65014d0caab5d99d888fc3025377861ac6ae2)。在这次提交中，[PCB](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb) 标题仍写 4.6，[网表](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.net) 标题写 4.11、修订为 4.12。下面按两个文件中一致的位号、引脚和网名交叉定位。PCB 中的网号只在该文件内使用。不可仅按文件名、网号或标题认定与某台成品相同。

### 先看层名会漏掉什么

板的四个铜层依次是 F.Cu、GND、GND2、B.Cu。在两内层分别查 [H3_VS](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L9345-L9388)、[H2_VS](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L9447-L9542)、[H1_VS](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L9589-L9687) 的 `zone`，六个组合均有已存 `filled_polygon`。例如在 GND 层，点 (110.147, 90.719) 落在 H1_VS 填充内。该网接 Q1.S、Q2.D、P9.1、U3.46 和 C28.1，正是桥臂中点。

**用到双层电调时**，先在一相标出母线高频旁路、上下管、低侧返回和相线出口。对照另一面，若准备让采样线从相铜下方直穿，先画出沿途的实际参考。对比挪动采样入口、调整桥臂朝向、让出连续返回带这几种做法。保留功率铜的有效截面与散热条件，控制相铜向敏感区的扩展。把开关沿耦合到采样端、人手可触碰的金属和线束的可能路径分别列出，按[EMC 对照试验](emc.md)验证。四层样板所用的内层通道在双层板上需重新分配。

### 三颗自举电容是否应该排成一条线

从 U3（DRV8302）的三个 BST 脚沿[顶层线段](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L4860-L4869)追到电容的 2 脚。只累加该段各条 `segment` 的平面中心线，电容 1 脚的路径单独检查。

| 自举支路 | 电容 2 脚坐标 | 直段数与合计长度 | 电容 1 脚回到 |
|---|---|---|---|
| U3.48 → C28.2 | (98.679, 108.204) | 3 段，3.817 | H1_VS，U3.46 |
| U3.43 → C29.2 | (100.965, 105.410) | 3 段，6.701 | H2_VS，U3.41 |
| U3.38 → C30.2 | (103.378, 108.077) | 4 段，4.070 | H3_VS，U3.36 |

中间一路更长，适合先试摆。把 C29 往另外两颗的行列方向试移，同时画出 BST 与对应 SH 两端、相邻栅线及回流。若只缩短第一段却让返回绕行、迫使另一相换层或增加与相邻开关铜的耦合，保留错位。自举电容两端都随桥臂浮动，测压要跨 BST 和对应 SH，并核对探头的共模范围、带宽和安全等级。[普通电源轨的压降算例](power-integrity.md)不能直接套给自举回路。还要按实际驱动器复核栅极电荷、有效容量、漏电、刷新时间以及最不利占空比。

### 同一排滤波电阻，采样源端却不能直接镜像

[R53、R54 的焊盘定义](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L518-L565)将载流和检测分开。R54.3、R54.4 分别接 SH1_A、SH1_B，对应 R48.1、R49.1。R53.4、R53.3 分别接 SH2_A、SH2_B，对应 R50.1、R51.1。两组的 3、4 脚顺序反过来。原生焊盘编号也不能证明实物电阻有四个独立端子。

可迁移的做法是将目标端按功能排齐。R48 至 R51 的器件中心 y 均为 106.680，x 依次为 106.807、108.331、109.855、111.379。再看 [SH1_A、SH1_B 在 GND2 层的共同水平段](https://github.com/vedderb/bldc-hardware/blob/f1c65014d0caab5d99d888fc3025377861ac6ae2/design/BLDC_4.kicad_pcb#L5802-L5816)，x 从 90.424 到 101.346，中心距 0.762，等宽 0.3048，局部净距 0.4572。两线进入斜段后另量法向净距。把源端引脚、正负极性、采样首次共用功率铜的位置和相邻参考面逐相查完，再复制电阻排布。取点细节见[开尔文取样](power-sensing.md)。

## CrowerFOC 的三相节距与背面取样

对照 Xiaowuya666 的 [CrowerFOC_GAN 硬件快照](https://github.com/Xiaowuya666/CrowerFOC_GAN/tree/35decae7df62ab8ce3fa7fd126fee892c7dc15c0/Hardware)。主板 PCB1 的 UUID 为 `12d4b03842a4eb2d`。按位号和脚号合并重复焊盘、排除空网后，主板网表和 PCB 的 272 个联网逻辑脚、62 个非空网吻合。下文从顶面透视，Y 向上。长度按各层 LINE 中心线相加，含进入焊盘的部分，不计孔深。铺铜只取与当前 POUR 标识匹配的已存 POURED。未重铺或运行原生 DRC。

### 两种节距如何共用一列出口

约 54 × 54 的圆弧板框中心留给底面 U13，主控 U1 偏右，左侧三颗 ISG3204LA 同向旋转 −90°。从右到左依次为控制脚、功率焊盘、分流器和相线出口。对照[原理图第二页](https://github.com/Xiaowuya666/CrowerFOC_GAN/blob/35decae7df62ab8ce3fa7fd126fee892c7dc15c0/Hardware/schematics/mainboard-page2.png)与[固件相序](https://github.com/Xiaowuya666/CrowerFOC_GAN/blob/35decae7df62ab8ce3fa7fd126fee892c7dc15c0/Software/MotorTest_cmake/phase_test.c#L1316-L1318)。

| 从上到下 | 半桥 → 分流器 → 相线焊盘 | 半桥 / 分流器锚点 Y | 背面放大器 → MCU | IN+ / IN− 长度 |
| --- | --- | --- | --- | --- |
| B | U3 → R9 → U11 | 7.738 / 5.828 | U8 → PA5 | 4.643 / 5.116 |
| C | U4 → R10 → U12 | −0.136 / −0.141 | U9 → PA6 | 4.770 / 4.989 |
| A | U2 → R8 → U10 | −7.883 / −6.110 | U7 → PA4 | 4.551 / 4.989 |

**重复引脚朝向，分别定每列的节距。** 半桥纵向节距 7.874、7.747，分流器和相线焊盘均为 5.969。上、下两相靠顶面 SW 宽铜承接错位。新板先用错位最大的外相与中相试排，同时放入背面放大器和紧固件。比较 SW 焊盘入口、分流器两端电流扩散、相间避空与返修空间。若偏移挤窄铜颈，先调相邻列的位置或朝向。

**把取样孔和背面的输入脚一起摆。** R8.1 与 U2.9 同网，R8.2 接 U10.1。两条 0.254 宽的线从焊盘相向的一侧引入约 1.90 的焊盘间隙，各经一个孔进入底面 U7.2、U7.3。底面水平段中心距约 0.650，最终顺序由放大器极性决定。合适的双面装配可省去绕过分流器本体的引线。换封装时复核独立取点、焊盘内共用的载流段、同网实铜、过孔与焊盘净距及背面热环境。仅凭两孔成对不能确认取样精度。见 [TI INA240 图 9-7 与第 11 节](https://www.ti.com/lit/ds/symlink/ina240.pdf#page=23)。

### 区分驱动电容、母线旁路和孔列

- R16～R21 分别接 HG/HGP、LG/LGP，12 条支路都在顶面，单条约 1.20～1.31。C18～C20 接 **5 V 与 GND**，靠近各相 29 脚。芯片内置自举电容，25 脚外接可选。见 [ISG3204LA 的引脚说明与图 28](https://www.innoscience.com/uploads/ISG3204LA_Datasheet_Rev_1.0.pdf#page=16)。
- VIN 上查到功率区两端的 C25、C26 各 100 µF，以及靠近降压器 U5 的 C11 10 µF。中相 U4.3 到 C25、C26 正焊盘的平面边缘最短距离约 12.42、13.02，不能当作换流路径全长。按[同型号原厂板设计要点](https://www.innoscience.com/uploads/DB043-INNDMD48V22A1-48V%2022A%20Motor%20Drive%20%20Featuring%20ISG3204LA%20Demo%20Manual%20Rev1.0-ch.pdf#page=7)，新板优先试放就近的 VIN–PGND 输入旁路，比较中相和两端的回路面积及实测尖峰。
- GND 在 X = −550、−520 mil 处各有连续 27 孔，VIN 在 X = −490、−460 mil 处每相各有两列六孔。孔环与 L2、L3、L4 同网填充均有几何交叠。部分孔落在功率焊盘上。复用前另核盘中孔处理、钢网、铜厚和温升。不要按图照抄孔数或将作者的 2 秒脉冲测试当作持续额定值。

### 走线整齐之后看哪一层

L2、L3 都只在局部有 GND 和 VIN 填充。L2 的直线只分配给 3V3、5V。L3 的直线只承载 ISENSE_1～3、TEMP_SENSE1、VIN_SENSE。左下水平段从下到上为 A、C、B、温度，线宽 10 mil，节距约 14.016 mil。三相放大后至 ADC 的平面线长按 A、B、C 为 54.95、65.92、61.02。将 B 相 L3 中心线投影到顶层，经过 U11、U12、U10 所在三块出口填充约 13.98，重叠段缺少 L2 地填充覆盖。另一处可查底层三根高侧 PWM，它们穿过中心编码器两排焊盘之间。

**整组对照的办法。** 复制线序和转角前，叠加相铜、相邻层实铜与两面焊盘。比较让放大器输出改从连续地旁经过的方案，同时保住输入对和主功率铜。投影只能定位疑点。台架对照 PWM 边沿、放大器输出、ADC 原始码和有效相掩码。这版[注入采样](https://github.com/Xiaowuya666/CrowerFOC_GAN/blob/35decae7df62ab8ce3fa7fd126fee892c7dc15c0/Software/MotorTest_cmake/phase_test.c#L2146-L2179)由 TIM1 TRGO2 触发，[调制代码](https://github.com/Xiaowuya666/CrowerFOC_GAN/blob/35decae7df62ab8ce3fa7fd126fee892c7dc15c0/Software/MotorTest_cmake/foc_limits.h#L145-L220)还依据三个转换时刻挑选有效相。滤波或重构后的电流曲线无法单独验证板上噪声。

## Glasgow revD1 的两颗过孔

在 [Glasgow 的六层板](https://github.com/GlasgowEmbedded/glasgow/blob/dea426cd629db21d567ed5848f4a2f2320ba2c26/hardware/boards/glasgow/revD1/glasgow.kicad_pcb)上，F.Cu 与 In1.Cu、B.Cu 与 In4.Cu 之间的设计介质厚度均为 0.0994。从板图正面透视到底面，保持文件坐标方向。

![DQS0 的底层段与五条顶层异网相交的投影，旁边另标出两个地孔](../assets/dqs-projection.svg)

1. **先问几何上能不能移。** 两孔间的 DQS0 是六条 0.09 宽的底层直线。图示五个不同网络会与原位投影相交，足以否决这一个移层方案。其他候选仍可以从整组扇出入手。[查看逐段定位与嘉立创投影工具](routing-aesthetics.md)。
2. **再问换层后回流怎么走。** A、B 附近的 GND 孔分别在 (169.475, 111.810)、(172.220, 109.340)。按孔径 0.20、外径 0.30，在半径 0.125 的环上等角取 32 点，与 `Great Plains` 的 In1.Cu、In4.Cu 已存填充做点包含检查。两孔在每层均有 32 点落在地铜中。这支持存在局部接铜，但无法给出整个返回环的电感。孔距也不是布孔上限。
3. **最后看同一片 BGA 背面的电源孔。** C72 和 C73 都标 1 µF。两颗 +1V8 孔为 (166.275, 110.210) 和 (166.275, 109.410)，在 [In2.Cu 有一段 0.4 宽的连接](https://github.com/GlasgowEmbedded/glasgow/blob/dea426cd629db21d567ed5848f4a2f2320ba2c26/hardware/boards/glasgow/revD1/glasgow.kicad_pcb#L259224-L259230)。B.Cu 两地端可经 (166.995, 109.770) 汇向 (166.740, 109.770) 的 GND 孔。用上述孔环采样法，两电源孔在 In3.Cu 的 +1V8 填充、地孔在 In4.Cu 的 GND 填充均为 32/32。实铜还可能提供并联路径，不能只凭这段线断定所有电流共用一个孔。若要重排，比较各自供回孔、平面深度、公共电感与邻近反焊盘，复核负载端波形。

图中局部按 [Glasgow Interface Explorer contributors 的公开设计](https://github.com/GlasgowEmbedded/glasgow/blob/dea426cd629db21d567ed5848f4a2f2320ba2c26/LICENSE-0BSD.txt)重绘。孔环采样仅用于交叉检查已有填充，不验证孔壁、实物加工、连通性或时序。
