---
name: "video-frame-review"
display_name: "视频分镜接触表"
description: "把渲染完成的视频按镜头摊成带连续编号的接触表，让用户按格号指认问题帧，再定位到帧修改并重新对齐。当用户说「把帧摊开」「标号」「哪些帧不行」「对齐」时使用。"
description_zh: "每一镜出一张 4 列 × 3 行、共 12 格的接触表，格号跨全片连续编号，格底通栏黑条标签，另出全场总览；交付 zip + 单张，用户按格号指认（如「#151 不行」），定位到帧修改后重出接触表再对齐。用于渲染完成后的逐帧审校。"
description_en: "Turns a rendered video into numbered contact sheets per shot (4 × 3 = 12 cells, globally continuous frame numbers, full-width label bar at the bottom of each cell) plus a whole-film overview, shipped as a zip and loose images. The user points at a cell (e.g. \"#151 is wrong\"), the frame is located and fixed, then the sheets are regenerated and re-aligned. Use for frame-by-frame review of a finished render."
version: "0.1.0"
tags:
  - video
  - review
  - contact-sheet
  - ffmpeg
  - qa
author: "wangyuancun"
license: "MIT"
---

# 视频分镜接触表与逐帧对齐

渲完的视频不能靠「看着还行」交付。把每一镜摊成带编号的接触表，用连续格号做沟通语言：用户指认哪一格不行，就改那一帧，改完重新对齐，再往下走。

## 适用场景

- ✅ 渲染完成的视频需要逐帧审校
- ✅ 由用户指认问题帧（「这一格不对」「哪几帧不行」）
- ❌ 还没渲出成片、只想看分镜脚本 —— 直接看脚本，不用出接触表

触发词：「把帧摊开」「标号」「哪些帧不行」「对齐」。

## 流程

1. **每镜出一张接触表**：4 列 × 3 行 = 12 格，按镜内时间等分取帧，第 k 格取 `(k+0.5)/12` 位置（k 从 1 到 12）。
2. **格号跨全片连续**：从 1 开始，不按镜头重头数。每格另加绝对时间（`mm:ss.ff`）作副标。
3. **标签位置**：放每格底部通栏黑条（占格高约 5%），不放图角。字号保证整表缩到手机宽度仍可辨认。
4. **表头**写：`镜号 + 镜名 | #起–#止 | 绝对起止时间`。另出一张全场总览，用每镜中间那一格（第 6 格）的号。
5. **交付** zip + 单张。用户按格号指认，例如「#151 不行」。
6. **定位到该帧后再改**。改完重出接触表、重新对齐。
7. **顺序不可跳**：帧对齐 → 修 → 再对齐 → 才进字幕 / 编码 / 发布。

## 验收与常见错误

以下都是踩过的坑：

- 抽帧验收必须数像素或与含/不含对照源逐像素比，不能拿日志「N events loaded」或区域对比度当证据。
- libass 的 `Style:` 行必须写在 `[V4+ Styles]` 段内，写到 `[Events]` 之后会让全部事件被静默丢弃。
- 同一镜头内 12 格是均匀取样，中间瞬间未覆盖；用户指认某格有问题时，把那一秒按 60 帧全摊开单独出一张。
