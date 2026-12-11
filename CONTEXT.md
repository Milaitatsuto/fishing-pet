# 项目上下文与交接说明（咸鱼摸鱼桌宠小组件）

本文档用于将原对话的开发上下文完整迁移至 `D:\workspaces_fishing` 工作区。新对话只需阅读本文件即可无缝继续开发。

## 1. 项目目录结构 (`D:\workspaces_fishing\fishing`)
- `fishing_pet.py`：主程序（Python + Tkinter，零第三方依赖），包含透明桌宠、动画状态机、Windows MCI 放歌、歌单管理及内置小游戏。
- `build_assets.ps1`：使用 Windows `.NET System.Drawing` 生成透明 PNG 动作帧的脚本。
- `assets/`：16 张透明 PNG 动作帧：
  - `fish_0.png` ~ `fish_7.png`：躺黄色沙发 + 咸鱼翻身翻转帧（源自用户上传的“痛饮一杯苦酒”咸鱼图，已抠除浅色外围背景并裁掉底部文字）。
  - `fish_stand_0.png` / `fish_stand_1.png`：站立高歌帧（带音符）。
  - `fish_salt_0.png` / `fish_salt_1.png`：生气摔盐帧（撒白盐粒子）。
  - `fish_sprint_r0.png` / `r1.png`、`fish_sprint_l0.png` / `l1.png`：左右朝向疾跑咸鱼帧（带速度线）。
- `launch_widget.vbs`：无黑框静默启动器（调用 `pythonw fishing_pet.py`）。
- `setup_autostart.ps1`：在 Windows 启动目录创建 `2048桌边组件.lnk` 快捷方式的脚本。
- `save_fishing.json`：运行时自动生成/更新的本地存档（最高分、功德、歌单列表、窗口位置、`sing_mode_enabled`、`next_sing_ts`）。
- `README.md`：使用说明。
- `conversation_history.jsonl`：原对话的完整原始记录备份。

## 2. 已实现的核心交互与机制

### 基础桌宠形态 (`idle`)
- 无边框、透明背景（`-transparentcolor "#010203"`）、支持置顶。
- **左键拖动**：自由移动位置并自动保存坐标。
- **左键双击**：触发「咸鱼翻身」动画并随机弹出摸鱼气泡；若处于生气/疾跑/缺歌状态，双击直接打开歌单喂歌面板。
- **开机问候语**：每次启动随机弹出气泡：
  - `"又上班呢？我先躺了"`（47.5%）
  - `"嗨👋"`（47.5%）
  - `" "` 沉默不弹窗（5%）

### 摸鱼小游戏与快捷切换
- **右键连点两下**（疾跑状态下支持单次右键）：弹出菜单，可选择：
  - `2048 方块`（方向键 / WASD / 按钮，支持撤回与最高分存档）
  - `贪吃蛇`（方向键 / WASD，支持最高分存档）
  - `电子木鱼`（点击积累功德）
  - `咸鱼歌单 / 喂歌`
  - `高歌一曲` / `咸鱼翻身` / `随机唱歌：开/关` / `开机自启：开/关` / `置顶：开/关` / `退出小组件`
- **连按两下 `Esc`**：在任意小游戏界面中快速关闭游戏，恢复成咸鱼挂件形态。

### 放歌、摔盐与疾跑状态机
1. **随机触发（2–3 天）**：`sing_mode_enabled` 开启时，每 2–3 天（`next_sing_ts` 持久化在 `save_fishing.json`，每分钟轮询）自动站起来高歌一曲。也可在菜单关闭该模式（关闭后会立即停歌并坐回沙发）。
2. **歌单为空 (`no_song`)**：站立催促喂歌；18 秒内不喂歌会暴走变成疾跑咸鱼。
3. **随机播放 (`singing`)**：通过 `winmm.dll` MCI (`MciPlayer`) 播放本地音频（`.mp3/.wav/.wma/.m4a/.aac/.mid`）。有 **20% 概率**嫌弃品味并停播。
4. **嫌弃品味摔盐 (`salt_angry`)**：站立摔盐，直到喂入新歌才会消气坐回沙发；15–22 秒不喂新歌会暴走。
5. **疾跑咸鱼 (`sprint`)**：满桌面高速乱跑并撞墙反弹，直到喂入一首新歌才会停下并坐回沙发。

## 3. 开机自启位置
- Windows 启动快捷方式路径：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\2048桌边组件.lnk`（目标为 `D:\workspaces_fishing\fishing\launch_widget.vbs`）。
