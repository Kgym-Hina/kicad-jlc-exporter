# KiCad JLC Exporter

KiCad 10 PCB Editor 外部插件：使用当前电路板的 Gerber/钻孔设置，一键生成嘉立创可用的制造文件 ZIP。

插件在本地完成导出和转换，不上传电路板、工程文件或制造文件。

## 功能

- 支持 KiCad 10，首发支持 macOS。
- 通过 KiCad 官方 PCM（Plugin and Content Manager）归档安装。
- 也支持手动安装为 PCB Editor 的 External Action Plugin。
- 从当前 PCB 编辑器状态创建临时电路板副本，不修改原始工程。
- 使用 KiCad 10 的 `kicad-cli` 导出 Gerber 和 Excellon 钻孔文件。
- Gerber 使用电路板中保存的绘图参数，包括层选择、X2、负片、镜像、焊盘/文字等设置。
- 钻孔转换为嘉立创常用的公制、小数坐标、PTH/NPTH 分离格式，并保留槽孔。
- 自动映射 KiCad 层名为嘉立创文件名，校验板框、铜箔和阻焊层。
- 选择输出目录后生成类似 `板名-Ki-L4.zip` 的最终文件。
- 最终 ZIP 只包含转换后的嘉立创文件和下单说明，不包含 `.kicad_pcb`、`.kicad_pro`、临时 Gerber 或临时钻孔文件。

## 系统要求

- macOS
- KiCad 10.0 或更高的 KiCad 10.x 版本
- `kicad-cli`：标准安装路径为：

  `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`

如果 KiCad 安装在其他位置，可以在启动 KiCad 的环境中设置 `KICAD_CLI`，指向实际的 `kicad-cli` 文件。

## 安装方式一：KiCad 插件和内容管理器

1. 运行 `scripts/package_macos.sh` 生成 `dist/kicad-jlc-exporter-0.1.0-pcm.zip`。
2. 打开 KiCad 主窗口，选择 `工具 → 插件和内容管理器`。
3. 点击 `从文件安装…`，选择 `dist/kicad-jlc-exporter-0.1.0-pcm.zip`。
4. 应用安装变更，然后重新打开 PCB 编辑器。
5. 在 PCB 编辑器中打开 `工具 → 外部插件`，即可看到 `NeXTJLC：一键导出嘉立创文件`。

PCM 归档根目录必须保持为：

```text
metadata.json
plugins/
  __init__.py
  action.py
  archive.py
  converter.py
  drill.py
  exporter.py
  gerber.py
```

不要把 PCM ZIP 解压后直接当作手动脚本目录使用。

## 安装方式二：手动 External Plugin

1. 运行 `scripts/package_macos.sh` 生成 `dist/kicad-jlc-exporter-0.1.0-external.zip`。
2. 关闭 KiCad PCB 编辑器。
3. 将归档中的 `plugin/nextjlc_kicad` 文件夹复制到：

   `~/Documents/KiCad/10.0/scripting/plugins/`

   如果使用了自定义脚本目录，可以在 KiCad Python 控制台查看 `pcbnew.PLUGIN_DIRECTORIES_SEARCH`。
4. 重新打开 PCB 编辑器，进入 `工具 → 外部插件`。

## 使用

1. 打开并保存 `.kicad_pcb` 文件。
2. 在 KiCad 中按平时的方式设置 Gerber 和钻孔选项，并保存电路板。
3. 选择 `工具 → 外部插件 → NeXTJLC：一键导出嘉立创文件`。
4. 选择输出目录。
5. 插件完成转换后，会在选择的目录中生成 ZIP 文件。

插件会将当前编辑状态保存到系统临时目录中的副本，然后调用 KiCad 自带的 `kicad-cli`。原始工程文件不会被覆盖，也不会写入最终 ZIP。

## 输出转换规则

Gerber 层名会映射为嘉立创常用名称，例如：

| KiCad 层 | 输出文件 |
| --- | --- |
| `Edge_Cuts` | `Gerber_BoardOutlineLayer.GKO` |
| `F_Cu` | `Gerber_TopLayer.GTL` |
| `F_Mask` | `Gerber_TopSolderMaskLayer.GTS` |
| `B_Cu` | `Gerber_BottomLayer.GBL` |
| `B_Mask` | `Gerber_BottomSolderMaskLayer.GBS` |
| `In1_Cu` 至 `In6_Cu` | `Gerber_InnerLayer1.G1` 至 `Gerber_InnerLayer6.G6` |

钻孔文件会合并同直径刀具，并分别输出：

- `Drill_PTH_Through.DRL`
- `Drill_NPTH_Through.DRL`

盲孔/埋孔文件会跳过，因为本版本目标是嘉立创通孔制造文件。钻孔原点跟随 Gerber 绘图设置中的辅助原点选项。

## 项目结构

```text
.
├── metadata.json
├── plugin/
│   └── nextjlc_kicad/
│       ├── __init__.py       # KiCad 插件注册入口
│       ├── action.py         # PCB Editor 菜单动作与用户交互
│       ├── exporter.py       # KiCad CLI 导出
│       ├── converter.py      # Gerber/钻孔转换流程
│       ├── gerber.py         # Gerber 层映射、校验和兼容处理
│       ├── drill.py          # Excellon 解析和嘉立创钻孔输出
│       └── archive.py        # 只写入转换结果的 ZIP 归档
├── scripts/
│   └── package_macos.sh      # 生成 PCM 包和手动安装包
├── LICENSE
└── LICENSES/
```

## 开发与打包

在 macOS 上执行：

```bash
./scripts/package_macos.sh
```

生成文件：

```text
dist/kicad-jlc-exporter-0.1.0-pcm.zip
dist/kicad-jlc-exporter-0.1.0-external.zip
```

源码按导出、转换、钻孔、Gerber、归档和 KiCad UI 入口拆分，便于后续增加 Windows/Linux 支持或替换 KiCad IPC API。

## 当前限制

- 当前版本只声明支持 KiCad 10.x macOS。
- 需要 PCB 已保存，并且 KiCad 能找到 `kicad-cli`。
- 需要至少存在板框、顶层铜箔和顶层阻焊层；否则插件会在生成 ZIP 前提示错误。
- 由于 KiCad 11 将移除 SWIG Python 绑定，后续版本需要迁移到 KiCad IPC API；本版本为了支持 KiCad 10 使用 SWIG Action Plugin。

## 来源与许可证

Gerber、Excellon 和文件命名转换逻辑基于 [nextjlc/nextjlc](https://github.com/nextjlc/nextjlc) 的开源实现进行适配。许可证文本见 `LICENSE` 和 `LICENSES/`。
