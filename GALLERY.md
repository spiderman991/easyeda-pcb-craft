# PCB 与原理图图册

[返回首页复制指令](README.md) · [FOC 电调](#六层-foc-电调) · [扩展坞](#portable-dock-扩展坞) · [四层圆板](#mp6540-四层圆板) · [FOC 原理图](#foc-原理图)

点击图片查看大图。这里展示的是设计过程中的布局、布线和 3D 预览，实物装配和电气性能还需单独验证。

## 六层 FOC 电调

对照正反面，可以看到电机三相输出、供电焊盘和调试接口分别放在了哪里。

| 正面 · 3D 预览 | 背面 · 3D 预览 |
|:---:|:---:|
| [![FOC 电调正面的三相功率级和主控](assets/foc-front-3d.png)](assets/foc-front-3d.png) | [![FOC 电调背面的接口和母线电容](assets/foc-back-3d.png)](assets/foc-back-3d.png) |
| 沿板顶的 U、V、W 焊盘向下看，三组功率器件横向排列。主控下方是 BOOT 和 RST 按键。 | 板顶连接器旁排着六颗电容。左侧 UART 和 SWD 插座旁标出了引脚顺序。 |

| 顶层走线 | 内层铺铜 | 六层对照 |
|:---:|:---:|:---:|
| [![FOC 顶层的功率焊盘和驱动走线](assets/foc-top-layer.png)](assets/foc-top-layer.png) | [![FOC 内层的三组相线铜区和过孔](assets/foc-inner-layer.png)](assets/foc-inner-layer.png) | [![六层电调逐层布线图](assets/foc-6-layer-pcb.png)](assets/foc-6-layer-pcb.png) |
| 左侧是电池输入焊盘。三组功率器件下方的走线向中间汇集，接到主控。 | 上半部三块斜向铜区分别连接两排过孔。对照顶层，可以看清三相电流的换层位置。 | 六层统一按正面视角排列，方便沿同一过孔追踪功率、采样和控制信号。 |

## Portable Dock 扩展坞

| PCB 布局与走线 | 3D 装配预览 |
|:---:|:---:|
| [![Portable Dock 的接口和四组重复电路](assets/dock-layout.png)](assets/dock-layout.png) | [![Portable Dock 的四个 USB-C 插座及安装孔](assets/dock-3d.png)](assets/dock-3d.png) |
| 左侧可见 HOST 和辅助电源标识。右侧四组电路纵向排列，每组都有一颗标注 20 mΩ 的电阻。 | 四个 USB-C 插座分布在左、上、下三条板边。这个角度方便查看插拔方向、安装孔和右侧连接器的位置。 |

## MP6540 四层圆板

这次改版把电机驱动、电源和主控分布在圆板两面，给安装孔和顶部的长槽留出空间。

| 正面 · 3D 预览 | 背面 · 3D 预览 |
|:---:|:---:|
| [![圆板的 USB-C、按键和电机接线焊盘](assets/mp6540-front-3d.png)](assets/mp6540-front-3d.png) | [![圆板背面的电源区、主控和电容](assets/mp6540-back-3d.png)](assets/mp6540-back-3d.png) |
| 左侧是 USB-C 插座，上方两颗按键分列长槽两边。下方的 MP6540 靠近三相输出焊盘。 | 左侧电感和周边器件构成电源区。主控和晶振靠近右上方，下方六颗电容分成三组。 |

| PCB · 四层布线 | 原理图 · 三相功率级 |
|:---:|:---:|
| [![四层圆板布线过程中的正反面和两个内层](assets/mp6540-pcb.png)](assets/mp6540-pcb.png) | [![MP6540 的母线去耦和三相功率级原理图](assets/mp6540-schematic.png)](assets/mp6540-schematic.png) |
| 上排是顶层和底层，下排是两个内层。沿板底三只彩色焊盘向上看，可以找到通往驱动芯片的三相走线。 | 上半部分是母线去耦。下方芯片左侧接三相输出，右侧是 PWM 控制和电流检测信号。 |

## FOC 原理图

下面两页来自另一版 FOC 设计。可以先在主控图上找到 `GH_U`、`GL_U` 和 `BT_U`，再去逆变桥图的 U 相区找同名信号。

| STSPIN32G4 主控与栅极驱动 | 三相逆变桥 |
|:---:|:---:|
| [![STSPIN32G4 主控、时钟、复位和栅极驱动](assets/stspin32g4-schematic.png)](assets/stspin32g4-schematic.png) | [![U、V、W 三组半桥与自举电路](assets/three-phase-bridge.png)](assets/three-phase-bridge.png) |
| 左侧是电源、时钟和复位电路。右侧主控第 40 脚旁的 `GH_V` 与电感前的 `SW` 标签紧挨着，分别属于两个网络。 | 从左到右是 U、V、W 三组半桥。每组都画出了上下桥臂 MOS 管、栅极电阻和自举电容。 |

[返回首页复制安装和画板指令](README.md)
