# -*- coding: utf-8 -*-
"""质量抽查：编码、代码围栏、标题层级、表格形态、栏目齐全度、篇幅区间。"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen

chapters = gen.load()
docs = gen.all_docs(chapters)

issues = []
stats = {"ok": 0}

for d in docs:
    if not os.path.exists(d.abs):
        continue
    raw = io.open(d.abs, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"):
        issues.append((d.code, "BOM", "文件带 BOM"))
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        issues.append((d.code, "ENCODING", str(e)))
        continue
    lines = text.split("\n")
    n = len(lines)
    if n < d.lines * 0.8:
        issues.append((d.code, "SHORT", "%d 行 / 目标 %d" % (n, d.lines)))
    if n > d.lines * 1.45:
        issues.append((d.code, "LONG", "%d 行 / 目标 %d" % (n, d.lines)))

    # 代码围栏配对
    fences = sum(1 for l in lines if l.strip().startswith("```"))
    if fences % 2:
        issues.append((d.code, "FENCE", "代码围栏 %d 个，未配对" % fences))

    # 二级标题编号风格
    h2 = [l[3:].strip() for l in lines if l.startswith("## ")]
    if h2:
        chinese = sum(1 for h in h2 if re.match(r"^[一二三四五六七八九十]+、", h))
        if chinese < len(h2) * 0.6:
            issues.append((d.code, "H2STYLE", "二级标题多用非中文序号：%s" % h2[:3]))

    # 栏目
    for keyword, label in [("结论先行", "结论先行"), ("常见坑", "常见坑"),
                           ("掌握标志", "掌握标志自检"), ("练习", "练习")]:
        if keyword not in text:
            issues.append((d.code, "SECTION", "缺栏目 %s" % label))

    # 表格分隔行旁边是否是表头
    for i, l in enumerate(lines):
        s = l.strip()
        if re.match(r"^\|[\s:\-|]+\|$", s) and "-" in s:
            if i == 0 or not lines[i - 1].strip().startswith("|"):
                issues.append((d.code, "TABLE", "第 %d 行表格分隔符上方不是表头" % (i + 1)))
                break

    # 导航重复
    if text.count("**上一节**") > 1:
        issues.append((d.code, "NAV", "导航页脚重复"))

    # 正文内的 markdown 链接（页脚除外）
    body = text.split("\n---\n\n**上一节**")[0]
    links = re.findall(r"\]\(([^)]+)\)", body)
    if links:
        issues.append((d.code, "LINK", "正文含链接 %s" % links[:2]))

    # 占位符
    for bad in ["TODO", "待补充", "TBD", "xxx", "XXX"]:
        if bad in text:
            issues.append((d.code, "PLACEHOLDER", "含占位符 %s" % bad))

    # 三级标题数量
    h3 = sum(1 for l in lines if l.startswith("### "))
    if h3 < 5:
        issues.append((d.code, "H3", "三级标题仅 %d 个，层次偏浅" % h3))

print("抽查 %d 篇" % len([d for d in docs if os.path.exists(d.abs)]))
by_kind = {}
for code, kind, msg in issues:
    by_kind.setdefault(kind, []).append((code, msg))
for kind in sorted(by_kind):
    print("\n[%s] %d 条" % (kind, len(by_kind[kind])))
    for code, msg in by_kind[kind][:40]:
        print("  %-7s %s" % (code, msg))
print("\n合计问题 %d 条" % len(issues))
