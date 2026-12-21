# ink-motion-pipeline（水墨动画工程管线）

一套用纯代码做中国水墨风动画的方法与配方。核心主张：**能用代码控制的全部用代码**——画面由媒介层逐笔重画，人物来自帧库，姿态过渡用算法形变，雨与雨声程序化合成。可复现、可逐帧替换、零外部音素材。

> **先读边界（2026-12-21 实测复评）**：本管线适合**单帧 / 特写 / 海报**类的水墨质感，**不适合替换已有「剪影 + IK 运动系统」的叙事镜头**——实测与 v8 剪纸水墨成片同镜对比后，AI 帧库 + 程序化笔触被判为两套视觉语言，且静态帧库会使走路滑步、姿态切换硬切。对比与复盘：`juliren-code-motion/n05_probe/out/compare_v8_vs_n05probe.jpg`、`n05_probe/LESSONS.md` 顶部「归档结论」。技法片段（diffuseWet、三层雨、morph、WebP 体积预算、帧差验收）仍可单独复用。

## 解决什么问题

- 纯代码剪影 / 示意图感太重，不像"墨"；用生成模型又不控、改一处要重生成。
- 关键姿态之间靠 AI 补帧或插值，"一帧一帧跳"且没法逐帧指认。
- 雨景做了却看不见，环境音找不到合适素材。
- 帧库大了之后 dataURL 撑爆浏览器，渲染中途崩溃。

## 怎么装

```bash
npx skills add wangyuancun/skills/ink-motion-pipeline
```

触发词：「水墨动画」「水墨短片」「墨迹洇染」「转身不丝滑」「程序化雨声」。

## 怎么跑

技能本身只给方法与配方，不复制源码。可直接运行的参考实现在：

- 仓库：<https://github.com/wangyuancun/juliren-code-motion> → `n05_probe/`
- 复盘：`n05_probe/LESSONS.md`（现象 → 根因 → 解法 → 验收 + 复用参数表）

```bash
cd n05_probe
python3 render.py                  # 5 张审片静帧
python3 render_clip.py             # 72 帧 @24fps 短片 → out/n05_clip_4-7s.mp4
python3 rain_audio.py --dur 3.0    # 程序化雨声 → out/rain_3s.wav
python3 build_turn_seq.py          # 用 morph 重建 13 帧转身序列（需要 alpha PNG 原帧）
python3 to_webp.py                 # alpha PNG → WebP（帧库瘦身）
```

依赖：Python 3.10+、`playwright`（含 chromium）、`opencv-python`、`numpy`、`Pillow`、`ffmpeg`。

## 关键约定

- **时间**：位移/下落/扩散用连续 `t`；`PAINT_FPS` 只管笔触重画频率，量化 `tq = floor(t·FPS+1e-6)/FPS`。
- **洇染**：轴向采样、`|dot|³ + 0.2·(1-|dot|³)`、5 遍、半分辨率缓冲、只取超出本体部分、整张铺回。
- **帧库**：键统一 `角色名 + 动作名`；PNG 转 WebP，注入页面总量 ≤ ~10MB。
- **动作过渡**：均匀网格 LK 光流 + Delaunay 仿射；**禁止交叉淡化**，`t<.5` 用 A 形变、`t≥.5` 用 B 形变；每段 3 个中间帧，序列帧独立入库。
- **雨**：三层（近粗快虚焦 / 中 / 远细慢），冷灰压暖底，`Path2D` 分桶；**雨声**：门外三层带通噪声左右展开 + 门内闷雨居中，48k/24bit，ffmpeg `-c:v copy -c:a aac` 混入。
- **验收**：静态区帧差 ≤ 0.5；全画面帧差峰值须对应剧情；放大拼条查无重影/破面/拉丝。

## 已知限制

- morph 对 >90° 大转角或肢体遮挡需拆更多关键帧；不处理换人/换服装。
- 无 GPU 加速，逐帧回传 JPEG，分钟级出 3 秒短片；4K 需调参并评估耗时。
- 生图→帧库的尺寸对齐仍是手工步骤；整片多镜头编排不在本技能范围。
