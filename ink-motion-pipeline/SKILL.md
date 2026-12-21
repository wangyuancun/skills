---
name: "ink-motion-pipeline"
display_name: "水墨动画工程管线"
display_name_en: "Ink Motion Pipeline"
description: "用纯代码管线做中国水墨风动画：媒介层（笔触重画+各向异性洇染）+ 帧库人物 + 网格 morph 动作轨 + 三层雨与程序化雨声。当用户要做水墨动画/国风短视频/代码驱动的水墨镜头，或遇到笔触平涂不像墨、转身一帧一帧跳、雨看不见、帧库撑爆页面、没有环境音素材时使用。触发词：「水墨动画」「水墨短片」「墨迹洇染」「转身不丝滑」「程序化雨声」。"
description_zh: "水墨动画工程管线：场景只交出颜色图/区域号图/方向场，MEDIA.ink 逐笔重画并用各向异性 diffuseWet 洇染；人物用 AI 设定稿→动作帧→抠透明→带前缀的帧库；姿态过渡用均匀网格 LK 光流 + Delaunay 仿射形变生成独立序列帧（不做交叉淡化）；雨用三层连续位移绘制（移植 XKrain），雨声用三层带通噪声程序化合成后 ffmpeg 混流。附现象→根因→解法踩坑清单与验收指标。"
description_en: "A code-only pipeline for Chinese ink-wash animation: a media layer that repaints every scene with stable hash-based brush strokes plus anisotropic diffuseWet bleed; characters rendered from AI-generated pose frames matted to alpha and keyed by role prefix; pose transitions produced by grid+LK optical-flow correspondence and Delaunay affine morphing into independently stored sequence frames (never cross-fade); three-layer drifting rain (ported from XKrain) and procedurally synthesized three-band rain audio muxed with ffmpeg. Includes a symptom-to-root-cause pitfall table and acceptance metrics."
version: "0.1.0"
tags:
  - animation
  - ink
  - canvas
  - stroke-based-rendering
  - image-morphing
  - procedural-audio
  - ffmpeg
author: "wangyuancun"
license: "MIT"
---

# 水墨动画工程管线（Ink Motion Pipeline）

做水墨风动画时，最容易走偏的是把整段交给生成模型：结果不可控、不能逐帧指认、改一处要重生成。这条管线反过来——**能用代码控制的全部用代码**：画面由媒介层逐笔重画，人物来自帧库，姿态过渡由算法形变，雨和雨声纯程序化合成。全程可复现、可逐帧替换、零外部音素材。

参考实现（可运行代码不复制进本技能，见「代码归属」）：[`wangyuancun/juliren-code-motion` → `n05_probe/`](https://github.com/wangyuancun/juliren-code-motion/tree/main/n05_probe)，完整复盘见其中 `LESSONS.md`。

> **适用边界（2026-12-21 实测复评，先读这条）**：本管线适合做**单帧 / 特写 / 海报**类的水墨质感，**不适合用来替换已有「剪影 + IK 运动系统」的叙事镜头**。n05 单镜与 v8 剪纸水墨成片同镜同时刻并排对比后的结论是：AI 水彩插画人物 + 程序化笔触背景是两套视觉语言；静态帧库会让走路退化为单姿势平移、姿态切换变硬切。帧库 + morph 只是给静态帧补运动，而叙事镜头的运动连续性应来自步频表 / IK / 转身窗口。对比图与复盘见 `n05_probe/out/compare_v8_vs_n05probe.jpg` 与 `LESSONS.md` 顶部「归档结论」；其中 diffuseWet、三层雨、morph、WebP 预算、帧差验收等技术片段仍然有效。

## 适用场景

- ✅ 水墨 / 写意 / 国风短视频、分镜单镜质感验证、需要"笔触感而非剪影感"的代码动画
- ✅ 需要雨/雾等氛围层与对应环境声，但不想引入外部音频素材
- ❌ **整片叙事镜头的替换方案**（已有剪影/IK 动画系统时，换成本管线会丢运动与统一性）
- ❌ 要求照片级写实的镜头；❌ 纯二维扁平信息动画（直接用普通 SVG/Canvas 动效即可）

## 管线分层

```
场景层   Scene：只交出 颜色图 + 区域号图(region id) + 方向场(flow) + 角色 sprite
   ↓
媒介层   MEDIA.ink：纸底 + 湿墨缓冲 diffuseWet 洇染 + 粗→细三遍逐笔重画
                    + 角色原帧叠回(KEEP) + 可见轮廓 + 钤印
   ↓
人物层   设定稿定稿 → 动作帧 → make_alpha 抠透明 → to_webp 压缩 → 帧库（键 = 角色名+动作名）
   ↓
动作层   动作轨按时间取帧；关键姿态之间用 morph_turn 生成中间序列帧入库（24fps）
   ↓
氛围层   drawRain(g, t) 三层雨（连续 t） → 画面；rain_audio.py 三层雨声 → ffmpeg 混入
```

## 流程（单镜验证顺序，不可跳）

1. **先对齐方案再动手**：帧率、时长、镜头范围、静帧时刻、交付形态（静帧 / 短片）逐项确认。
2. **出静帧**：`render.py` 出 5 张审片静帧（t=0/2/5/8/11），确认画风统一、人物不像贴纸、跨帧无整幅重洗。
3. **出短片**：`render_clip.py` 渲染 t=4–7s、72 帧@24fps，ffmpeg libx264 crf18 yuv420p。
4. **帧差验收**：全画面 MAD + 静态区（门洞/地面）MAD。静态区 ≤ 0.5 为噪声级；峰值必须对应剧情，否则查硬切/破面。
5. **修过渡**：相邻姿态不连续 → 见下方「姿态过渡」。
6. **补氛围**：雨/声 → 见下方「雨与雨声」。
7. **复验**：接触表按格号指认（配合 `video-frame-review` 技能），改完重出再对齐。

## 关键配方

### 1. 洇染 diffuseWet（`film.js`）

- 半分辨率湿墨缓冲 `WET_SCALE = 0.5`；先把淡墨笔触写进缓冲（门洞上浓下淡：`a = .10 + .22·(1 - y归一)`）。
- 5 遍各向异性扩散，**轴向采样** `(±k,0)/(0,±k)`，`k = 1..3`，权重 `|dot|³ + 0.2·(1-|dot|³)`。
- **不要跳过 `cur <= 0` 的格子**——否则扩散越不出笔触本体、没有墨晕；用包围盒外扩 `M = 24` 缓冲像素控制计算量。
- 只取超出本体的部分：`d = max(0, cur - A·0.55)`，`a = min(.55, d·0.95)`，色 `(26,28,32)`。
- 叠回：`multiply`、α.85，**整张缓冲铺回整张画布** `drawImage(bleed, 0,0,WW,WH, 0,0,W,H)`，不能挤进区域矩形。
- 方向场按构图常量初始化时算一次（门洞竖向、其余 45°），全程复用 `Float32Array`。

### 2. 笔触与跨帧稳定

- 随机数由 `hash(格子, 遍数, 种子)` 驱动，不依赖帧序号 → 跨帧稳定。
- 粗→细三遍（w 26/13/6，detail 阈值 0/.12/.30），细遍只落高 detail 区（边缘/五官）。
- 角色区域笔宽更小、色彩保留原色，媒介层画完后再把原帧以 KEEP α≈0.82 叠回保五官。
- 帧时间量化：`tq = floor(t·PAINT_FPS + 1e-6)/PAINT_FPS`，`+1e-6` 防浮点边界掉档。

### 3. 姿态过渡 = 纯算法 morph（`morph_turn.py` + `build_turn_seq.py`）

- 对应点：**均匀网格**（`grid=20`，xs 20 列 / ys 40 行）只保留落在 alpha 人物内或 30px 邻域的点；`calcOpticalFlowPyrLK(winSize=(41,41), maxLevel=5)`，`err < 30` 有效。角点法在水墨画上只得十几点，不可用。
- 跟丢点：**内部丢弃、外部保留作静止锚点**；另补四角+四边中点 8 锚点；覆盖空洞 `inpaint(TELEA, r=3)`。
- 形变：`ptsM = (1-t)·ptsA + t·ptsB` → `Subdiv2D` Delaunay → 逐三角形 `getAffineTransform` + `warpAffine` + `fillConvexPoly`。
- **禁止交叉淡化**（双脸重影）：`t < 0.5` 用 `warpA`，`t ≥ 0.5` 用 `warpB`。
- 序列：关键帧 A0..A3（如 回头/转身一/转身二/背身），每段取 3 个中间点 `t = 1/4, 2/4, 3/4` → 13 帧，按 00..12 命名独立入库；24fps 播放约 0.54s，逐帧可替换。
- 动作轨按时间落在序列区间内就取 `转身序_NN`，其余时间按普通动作取帧。

### 4. 三层雨（移植 `XKrain`）

| 层 | 占比 | 速度 ×980 px/s | 线宽 | alpha | 长倍率 | 虚焦 |
|---|---|---|---|---|---|---|
| 近 | .20 | 1.25 | 4–6 | .42 | 1.35 | 宽 2.6× / α.30 打底 |
| 中 | .36 | 1.00 | 2–3 | .32 | 1.00 | — |
| 远 | .44 | .62 | 1 | .22 | .72 | — |

总 300 条；冷灰 `rgb(216,224,226)` 压暖纸底；`slant = -16`、`wind = 120`；起点 `mod(idx·233 + seed·631 + t·wind·sp, WD)`、`mod(idx·397 + seed·149 + li·271 + t·speed, HD)` 用**连续 t**；`Path2D` 按线宽分 3 桶批量描边。绘制在钤印之后、grain 之前。

### 5. 雨声（`rain_audio.py`，纯 numpy）

- `ffilt(x, lo, hi, slope=2)` FFT 软带通；`white(n, seed)`；`norm(x)`。
- 门外雨：near `1200–9000`（带 `0–12Hz` 慢幅调制，权重 .50）/ mid `500–3200`（.42）/ far `220–1100`（.38）。
- 门内闷雨：base `700–5200`(.6) + spray `2600–9500`(.55) + rumble `120–420`(.30)。
- 声像：门外左右展开带延迟，门内居中——`L = rain·.115 + roll(rain,331)·.075 + rain_in·.075`，`R` 对称。
- 80ms 淡入出、峰值归一 0.85、48kHz/24bit 立体声；`ffmpeg -c:v copy -c:a aac -b:a 192k -shortest` 混入。

### 6. 帧库体积

- alpha PNG 动辄 5–6MB/张；19 张 86MB 以 dataURL 注入页面会 `TargetClosedError`。
- `to_webp.py`（PIL，`quality=86, method=6, exact=True`）→ 约 1/17 体积；渲染脚本优先读 WebP，回退 PNG。**注入页面的 dataURL 总量控制在 ~10MB 内**。

## 验收指标

| 项 | 通过标准 |
|---|---|
| 跨帧稳定 | 静态区（门洞/地面）相邻帧 MAD ≤ 0.5（噪声级） |
| 动作连续 | 全画面 MAD 无尖刺；峰值能对应真实大动作（如大角度转身） |
| 形变质量 | 放大拼条逐帧看：无重影、无破面、无拉丝、人物全程在画 |
| 雨 | 静帧可读不压人物；雨区帧间差均值 ≈ 0.6 无跳变 |
| 状态自检 | `FILM.debug(t)` 中 `regions[].sprite === true`，动作名与时间一致 |
| 声音 | 无爆音（首尾淡入出）、峰值 < 1、时长与片段一致 |

## 常见错误（现象 → 根因 → 做法）

- **移植后像没生效** → 采样轴向与方向场不匹配（对角线采样把 5:1 压成 2.4:1）→ 改轴向采样，单测已知方向场。
- **没有墨晕** → 扩散被 `cur <= 0` 截断 → 去掉截断，用包围盒边距限计算。
- **墨晕错位/缩小** → `drawImage` 源/目标比例不一致 → 整张对整张铺回。
- **一帧一帧跳** → 位置用了量化时间，或关键姿态离散 → 位移用连续 t；关键姿态间用 morph 序列帧，帧率提到 24。
- **双脸重影** → 两帧交叉淡化 → 单边形变按 0.5 切换。
- **人物某段消失** → 帧库键缺角色前缀（如 `'角色名' + act` 漏写）→ 统一前缀，用 `debug(t).regions` 查 `sprite`。
- **页面中途崩溃** → dataURL 过大 → 转 WebP，控总量。
- **雨闪不落** → 起点对时间取整 → 起点 = 常量 + t×速度 取模。
- **雨看不见** → 颜色与底同明度/线细/透明低 → 冷灰压暖底 + 近层粗且虚焦 + 三层速度差。
- **zsh 批量脚本参数错乱** → `set -- $pair` 不拆空格 → 分次调用或用数组 `${=p}`。

## 代码归属

本技能只放方法、配方与验收口径，**不复制实现源码**（遵守 skills 合集约定 5）。可运行实现与完整复盘见：

- 实现：[`juliren-code-motion/n05_probe/`](https://github.com/wangyuancun/juliren-code-motion/tree/main/n05_probe)
- 复盘：[`n05_probe/LESSONS.md`](https://github.com/wangyuancun/juliren-code-motion/blob/main/n05_probe/LESSONS.md)

## 已知限制

- 依赖 Python（playwright、opencv-python、numpy、Pillow）与 ffmpeg；无 GPU 加速，逐帧 `toDataURL` + JPEG 回传，PC 上 72 帧短片分钟级。
- morph 是两帧之间的近似形变，大幅度转动（>90°）或肢体被遮挡时需拆更多关键帧；不适用于换人、换服装。
- diffuseWet 仅用于半分辨率缓冲，4K 输出需按比例调 `M` 与 `iters` 并评估耗时。
- 生图→帧库的尺寸对齐（裁切、缩放、脚底对齐）目前仍是手工步骤，见 LESSONS.md「仍未解决」。
- 管线验证范围是单镜；整片的多镜头、转场、字幕编排不在本技能内。
