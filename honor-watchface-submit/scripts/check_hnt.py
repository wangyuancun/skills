#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""荣耀表盘包（.hnt）上传前体检。只依赖 Python 3 标准库。

用法:
    python3 check_hnt.py 你的包.hnt

退出码:
    0  通过（可能带告警）
    1  不通过（会列出每一条具体原因）
    2  用法错误或文件读不出来

判据来源:
    包结构   —— 实测 20 个 .hnt，顶层恒为 com.honor.watchface + description.xml + preview/三图
    XML 规格 —— developer.honor.com 表盘主题规范（dial1）与表盘制作工具指南（tooldial）
    体积     —— 中文规范 60M 以内，海外规范 <50MB，本脚本按 50MB 卡（保守）
"""

import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

MAX_PKG_BYTES = 50 * 1024 * 1024          # 保守上限（官方中文规范 60M，海外 <50MB）
MAX_PREVIEW_BYTES = 1 * 1024 * 1024       # preview 单图 ≤1M
MAX_VIDEO_BYTES = 10 * 1024 * 1024        # 预览视频 ≤10M，最多一个
MAX_BINARY_HINT = 10 * 1024               # 二进制过小的提示阈值

ROOT_TAG = "HnTheme"
OFFICIAL_ORDER = ("title", "designer", "screen", "briefInfo", "version", "extra")
REQUIRED_FIELDS = ("title", "designer", "briefInfo", "version")
REQUIRED_PREVIEW = ("preview/cover.jpg", "preview/icon_small.jpg")

SCREENS = {
    "HNHD01": "466×466",
    "HNHD02": "194×368",
    "HNHD03": "390×450",
    "HNHD04": "454×454",
    "HNHD05": "256×402",
    "HNHD06": "286×482",
    "HNHD07": "410×502",
}

TITLE_FORBIDDEN = set('/$*\\<>|+）')
DESIGNER_RE = re.compile(r"^[\u4e00-\u9fffA-Za-z0-9_()（）\- ]+$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SCREEN_RE = re.compile(r"^[A-Z0-9]{1,10}$")
NAME_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+)")

PASS, WARN, FAIL = "通过", "告警", "不通过"


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, text):
        self.items.append((level, text))

    def count(self, level):
        return sum(1 for lv, _ in self.items if lv == level)

    def dump(self):
        for level, text in self.items:
            print("[%s] %s" % (level, text))


def cn_len(text, weight_han):
    """中文按 weight_han 计，其余字符按 1 计（官方 title 按 3、designer 按 2）。"""
    return sum(weight_han if "\u4e00" <= ch <= "\u9fff" else 1 for ch in text)


def norm(name):
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    return name


def check_entries(zf, rep):
    names = [norm(n) for n in zf.namelist()]
    files = [n for n in names if not n.endswith("/")]

    rep.add(PASS, "ZIP 可读，共 %d 个条目（%d 个文件）" % (len(names), len(files)))

    tops = {n.split("/")[0] for n in files}
    wrapped = (
        "description.xml" not in files
        and len(tops) == 1
        and any(n.endswith("/description.xml") for n in files)
    )
    if wrapped:
        rep.add(
            FAIL,
            "所有条目都套在一个顶层目录 %r 里；hnt 的 description.xml 必须在包根，"
            "请用工具导出，不要手工重打包" % sorted(tops)[0],
        )
        return files

    for required in ("description.xml", "com.honor.watchface"):
        if required in files:
            rep.add(PASS, "条目存在：%s" % required)
        else:
            rep.add(FAIL, "缺少必需条目：%s" % required)

    for extra_dir in ("watchface/", "res/"):
        if any(n.startswith(extra_dir) for n in files):
            rep.add(
                FAIL,
                "包内出现 %s：说明不是工具导出的成品（导出后 watchface/ 会变成 "
                "com.honor.watchface 二进制）" % extra_dir,
            )

    lower = {n.lower(): n for n in files}
    missing_preview = []
    for required in REQUIRED_PREVIEW:
        if required in files:
            rep.add(PASS, "条目存在：%s" % required)
        elif required in lower:
            rep.add(WARN, "条目 %s 大小写不规范（实际 %s）" % (required, lower[required]))
        else:
            missing_preview.append(required)
    if missing_preview:
        rep.add(FAIL, "preview 缺件：%s" % "、".join(missing_preview))

    if "preview/aod.jpg" in files or "preview/aod.jpg" in lower:
        rep.add(PASS, "条目存在：preview/aod.jpg（选填）")
    else:
        rep.add(WARN, "未发现 preview/aod.jpg（选填；有 AOD 设计就应带上）")

    videos = [n for n in files if n.lower().startswith("preview/") and n.lower().endswith(".mp4")]
    if len(videos) > 1:
        rep.add(FAIL, "preview 下有 %d 个 mp4，规范只允许一个" % len(videos))
    return files


def check_sizes(path, zf, rep, files):
    total = os.path.getsize(path)
    mb = total / 1024.0 / 1024.0
    if total > MAX_PKG_BYTES:
        rep.add(FAIL, "整包 %.2f MB，超过 50 MB 上限（中文规范 60M 也不该踩）" % mb)
    elif total > MAX_PKG_BYTES * 0.9:
        rep.add(WARN, "整包 %.2f MB，接近 50 MB 上限" % mb)
    else:
        rep.add(PASS, "整包 %d 字节 = %.2f MB（上限 50 MB）" % (total, mb))

    for name in files:
        low = name.lower()
        if low.startswith("preview/") and low.endswith((".jpg", ".jpeg", ".png", ".webp")):
            size = zf.getinfo(name).file_size
            if size > MAX_PREVIEW_BYTES:
                rep.add(FAIL, "%s 为 %.2f MB，超过 preview 单图 1 MB 上限" % (name, size / 1048576.0))
            else:
                rep.add(PASS, "%s %.1f KB（≤1 MB）" % (name, size / 1024.0))
        if low.startswith("preview/") and low.endswith(".mp4"):
            size = zf.getinfo(name).file_size
            if size > MAX_VIDEO_BYTES:
                rep.add(FAIL, "%s 为 %.2f MB，超过预览视频 10 MB 上限" % (name, size / 1048576.0))
            else:
                rep.add(PASS, "%s %.2f MB（≤10 MB）" % (name, size / 1048576.0))

    if "com.honor.watchface" in files:
        size = zf.getinfo("com.honor.watchface").file_size
        if size <= 0:
            rep.add(FAIL, "com.honor.watchface 是空文件")
        elif size < MAX_BINARY_HINT:
            rep.add(WARN, "com.honor.watchface 只有 %d 字节，异常偏小" % size)
        else:
            rep.add(PASS, "com.honor.watchface %d 字节" % size)


def check_xml(xml_text, rep):
    if xml_text.startswith("\ufeff"):
        xml_text = xml_text.lstrip("\ufeff")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        rep.add(FAIL, "description.xml 不是合法 XML：%s" % exc)
        return None

    if root.tag == ROOT_TAG:
        rep.add(PASS, "根标签 <HnTheme>")
    else:
        hint = "（大小写敏感，<hTheme> 会触发上传「系统错误」）" if root.tag.lower() == "hntheme" else ""
        rep.add(FAIL, "根标签是 <%s>，必须是 <%s>%s" % (root.tag, ROOT_TAG, hint))

    tags = [child.tag for child in root]
    unknown = [t for t in tags if t not in OFFICIAL_ORDER]
    if unknown:
        rep.add(WARN, "存在规范外字段：%s" % "、".join(unknown))

    missing = [f for f in REQUIRED_FIELDS if f not in tags]
    if missing:
        rep.add(FAIL, "缺少必需字段：%s" % "、".join(missing))
    else:
        rep.add(PASS, "必需字段齐全：%s" % "、".join(REQUIRED_FIELDS))

    present_order = tuple(t for t in tags if t in OFFICIAL_ORDER)
    expected_order = tuple(t for t in OFFICIAL_ORDER if t in present_order)
    if present_order != expected_order:
        rep.add(
            WARN,
            "字段顺序 %s 与官方模板 %s 不一致；实测上传不卡顺序，但规范要求严格按模板"
            % (" → ".join(present_order), " → ".join(OFFICIAL_ORDER)),
        )
    else:
        rep.add(PASS, "字段顺序符合官方模板")

    values = {child.tag: (child.text or "").strip() for child in root}

    title = values.get("title", "")
    if not title:
        rep.add(FAIL, "title 为空")
    else:
        used = cn_len(title, 3)
        bad = sorted(set(title) & TITLE_FORBIDDEN)
        if used > 19:
            rep.add(FAIL, "title「%s」折合 %d 个字符，超过 19" % (title, used))
        elif bad:
            rep.add(FAIL, "title 含禁用字符：%s" % " ".join(bad))
        else:
            rep.add(PASS, "title「%s」折合 %d 个字符（≤19）" % (title, used))

    brief = values.get("briefInfo", "")
    if not brief:
        rep.add(FAIL, "briefInfo 为空")
    elif not 20 <= len(brief) <= 1000:
        rep.add(FAIL, "briefInfo %d 个字符，要求 20~1000" % len(brief))
    else:
        rep.add(PASS, "briefInfo %d 个字符（20~1000）" % len(brief))

    version = values.get("version", "")
    if not version:
        rep.add(FAIL, "version 为空")
    elif not VERSION_RE.match(version):
        rep.add(FAIL, "version「%s」不是 X.Y.Z 形式" % version)
    else:
        rep.add(PASS, "version %s（X.Y.Z）" % version)

    screen = values.get("screen", "")
    if not screen:
        rep.add(WARN, "缺少 screen；HNHD01 = 466×466，规范要求填写，建议补上")
    elif not SCREEN_RE.match(screen):
        rep.add(FAIL, "screen「%s」只允许大写字母与数字，且不超过 10 个字符" % screen)
    elif screen in SCREENS:
        rep.add(PASS, "screen %s（%s）" % (screen, SCREENS[screen]))
    else:
        rep.add(WARN, "screen「%s」不是已知代号（%s）" % (screen, "、".join(sorted(SCREENS))))

    designer = values.get("designer", "")
    if not designer:
        rep.add(FAIL, "designer 为空")
    elif not DESIGNER_RE.match(designer):
        rep.add(FAIL, "designer「%s」含不允许的字符（只允许中文/字母/数字/下划线/括号/短横线/空格）" % designer)
    elif not 1 <= cn_len(designer, 2) <= 30:
        rep.add(FAIL, "designer「%s」折合 %d 个字符，要求 1~30" % (designer, cn_len(designer, 2)))
    else:
        rep.add(
            PASS,
            "designer「%s」字符合规；**仍需与账号里当前设计师名逐字比对**，"
            "不一致会报「designer名字需要和当前设计师保持一致」" % designer,
        )

    extra = values.get("extra", "")
    if extra:
        try:
            json.loads(extra)
            rep.add(PASS, "extra 是合法 JSON")
        except ValueError as exc:
            rep.add(WARN, "extra 不是合法 JSON：%s" % exc)
    return values


def main(argv):
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print("用法: python3 check_hnt.py 你的包.hnt")
        return 2

    path = argv[1]
    if not os.path.isfile(path):
        print("[不通过] 文件不存在：%s" % path)
        return 2

    rep = Report()
    print("== 表盘包体检: %s" % os.path.basename(path))
    print("   %s" % os.path.abspath(path))

    if os.path.getsize(path) < 200:
        print("[不通过] 文件只有 %d 字节，不是完整 zip（导出中断或被截断）" % os.path.getsize(path))
        print("\n结论: 不通过")
        return 1

    try:
        with zipfile.ZipFile(path) as zf:
            files = check_entries(zf, rep)
            check_sizes(path, zf, rep, files)
            if "description.xml" in files:
                xml_text = zf.read("description.xml").decode("utf-8-sig", "replace")
                values = check_xml(xml_text, rep)
                if values:
                    base_version = NAME_VERSION_RE.search(os.path.basename(path))
                    if base_version and values.get("version") and base_version.group(1) != values["version"]:
                        rep.add(
                            WARN,
                            "包名里的版本 %s 与 description.xml 的 version %s 不一致；"
                            "平台按包内 version 识别，出包前请改成一致" % (base_version.group(1), values["version"]),
                        )
            else:
                rep.add(FAIL, "读不到 description.xml，无法继续校验字段")
    except zipfile.BadZipFile as exc:
        print("[不通过] 不是合法 zip：%s" % exc)
        print("\n结论: 不通过")
        return 1

    rep.dump()
    fails, warns = rep.count(FAIL), rep.count(WARN)
    print("\n结论: %s（不通过 %d 条，告警 %d 条）" % ("不通过" if fails else "通过", fails, warns))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
