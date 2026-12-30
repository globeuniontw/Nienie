# 捏捏yoo · 桌面小猫 (Nienie Desktop Pet)

**[双造型裸视 3D 互动视差预览](preview/Nienie-3D.html)**　·　[B 站主页](https://space.bilibili.com/3494353171384348)

参考 [`globeuniontw/Tsukimi`](https://github.com/globeuniontw/Tsukimi) 架构制作的 **捏捏yoo** 桌面宠物（非官方粉丝创作）。包含两套还原主播虚拟形象的 2-头身 Q 版造型与 **18 组裸视 3D 视差互动动作**，以及经典 2D 动作包与原创晚安音乐盒曲目《NienieLullaby》。

![猪鼻睡衣小猫与水手服 JK 小猫](docs/nienie.png)

## 造型说明

| 造型 | 说明 | 专属细节 |
| --- | --- | --- |
| **猪鼻睡衣小猫** (`pajama`) | 21:20–07:20 自动切换（对应深夜唱歌杂谈哄睡档） | 银白双马尾螺旋卷 + 绯红挑染、粉色猪鼻眼罩与红白铃铛流苏、白粉蕾丝睡衣、右手臂红丝带、红丝带猫尾、**大鲔鱼玩偶** |
| **水手服 JK 小猫** (`jk`) | 07:20–21:20 自动切换（参考 `BV1M6gmzoE3f`） | 银白长直发双马尾 + 粉青挑染与星星、金色波浪发卡、黑色小蝴蝶结、蓝白露肩水手服外套、黑百褶裙与条纹堆堆袜、**大鲔鱼玩偶** |

[双造型动作演示](docs/actions.gif) · [模型展示参考](https://www.bilibili.com/video/BV1M6gmzoE3f/) · [睡衣造型参考](https://www.bilibili.com/video/BV1Do2TzgEKK/)

两套造型各有 38 张透明关键帧，提供 256 和 448 像素两种尺寸。右键菜单可选择「乖乖跪坐」或「伸腿坐坐」。水手服版保留银白直发，睡衣版保留红色挑染螺旋卷。

## 启动方式

- **Windows 单文件版**：双击 `Nienie.exe` 即可运行（无需安装 Python，配置隔离保存于 `%LOCALAPPDATA%\NieniePet\settings.json`）。
- **网页 3D 预览**：用 Chrome 或 Edge 打开 [preview/Nienie-3D.html](preview/Nienie-3D.html)，按 `1`/`2` 切换造型，移动鼠标体验离轴 3D 视差。
- **从源码运行**：
  ```powershell
  pip install -r requirements.txt
  python src/main.py
  ```

## 互动与快捷键

- **点击部位**：额头/眼罩轻抚摸头、戳猫耳（`再摸我给你头打歪！`）、抓尾巴（`不许抓尾巴！我把他辞辞退！`）、抚双马尾、连戳脸颊害羞（3 下）→ **小猫发疯（5 下）！**、双击双手比心 ♥。
- **拖曳与停靠**：按住拖曳抛出带物理重力，支持 **Win32 窗口上缘自动停靠**、**自动检测 UI 横线**、按住 `Shift` 松开锁定任意高度、可选**全屏幕自由游走**。
- **快捷键**：`1`/`2` 切换造型、`C` 小猫发疯、`H` 比心、`D` 跳舞、`B` 逗猫蝴蝶、`F` 喂小鱼干、`P` 锁定高度、`Space` 暂停动作、`Esc` 回正视角。
- **日常陪伴**：亲密度 Lv.1～Lv.5、25 分钟番茄钟、每小时喝水提醒、整点报时、透明美照 PNG 快照、窗口透明度、开播提醒（21:20）。
