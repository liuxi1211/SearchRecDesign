# -*- coding: utf-8 -*-
"""文档工程脚本：目录骨架 / 章节索引 / 导航页脚 / 任务单 / 一致性检查。

用法:
    python _plans/gen.py scaffold    # 建目录
    python _plans/gen.py index       # 生成 docs/README.md 与各章 README.md
    python _plans/gen.py footer      # 给正文补统一的导航页脚（幂等）
    python _plans/gen.py tasks       # 生成 _plans/tasks/*.md 任务单
    python _plans/gen.py check       # 一致性检查
"""
import io
import os
import re
import sys
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
MANIFEST = os.path.join(ROOT, "_plans", "manifest.txt")

BATCHES = [
    ["1.1", "1.2", "1.3"],
    ["2.1.1", "2.1.2", "2.1.3", "2.1.4"],
    ["2.2.1", "2.2.2", "2.2.3"],
    ["3.1", "3.2", "3.3", "3.4"],
    ["4.1", "4.2", "4.3.1", "4.3.2", "4.3.3", "4.4"],
    ["5.1", "5.2", "5.3"],
    ["5.4", "5.5", "5.6"],
    ["6.1", "6.2", "6.3"],
    ["6.4", "6.5", "6.6"],
    ["7.1.1", "7.1.2", "7.1.3"],
    ["7.2.1", "7.2.2", "7.2.3"],
    ["7.3", "7.4", "8.1", "8.2", "8.3"],
    ["9.1", "9.2.1", "9.2.2", "9.2.3"],
    ["9.3", "9.4", "9.5", "10.1", "10.2"],
    ["10.3", "10.4", "10.5", "11.1", "11.2"],
    ["11.3", "11.4", "11.5", "11.6", "11.7"],
    ["12.1.1", "12.1.2", "12.1.3", "12.2.1", "12.2.2"],
    ["12.3", "12.4", "12.5", "12.6"],
    ["12.7", "12.8", "13.1", "13.2", "13.3"],
    ["13.4", "13.5", "13.6", "14.1", "14.2"],
    ["14.3.1", "14.3.2", "14.3.3", "14.4", "14.5"],
    ["14.6", "14.7", "15.1", "15.2", "15.3", "15.4"],
    ["16.1", "16.2", "16.3", "16.4"],
    ["16.5", "16.6", "16.7", "16.8", "18.1", "18.2.1"],
    ["17.1", "17.2", "17.3"],
    ["17.4", "17.5", "19.1", "19.2"],
    ["18.2.2", "18.2.3", "18.3", "18.4"],
]


SCALE = 0.78  # 统一压缩目标篇幅：45k 行总量过大，按 0.78 折算后约 3.5 万行仍保持密度


class Doc(object):
    def __init__(self, code, title, level, lines, focus, chapter, sec_dir, path):
        self.code = code
        self.title = title
        self.level = level
        self.lines = int(round(int(lines) * SCALE / 20.0)) * 20
        self.focus = focus
        self.chapter = chapter          # (code, dirname, title)
        self.sec_dir = sec_dir          # 拆分小节所在目录名，或 None
        self.path = path                # 相对仓库根
        self.abs = os.path.join(ROOT, path)

    @property
    def heading(self):
        return "# %s %s" % (self.code, self.title)

    @property
    def rel_to_docs(self):
        return os.path.relpath(self.abs, DOCS).replace("\\", "/")


def load():
    chapters = []
    cur_ch = None
    cur_dir = None
    with io.open(MANIFEST, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            kind = parts[0]
            if kind == "CH":
                cur_ch = (parts[1], parts[2], parts[3])
                chapters.append({"meta": cur_ch, "sections": [], "dirs": []})
                cur_dir = None
            elif kind == "DIR":
                cur_dir = (parts[1], "%s-%s" % (parts[1], parts[2]), parts[2])
                chapters[-1]["dirs"].append(cur_dir)
                chapters[-1]["sections"].append({"dir": cur_dir, "docs": []})
            elif kind == "SEC":
                code, title, level, lines, focus = parts[1], parts[2], parts[3], parts[4], parts[5]
                if cur_dir is not None and code.startswith(cur_dir[0] + "."):
                    base = os.path.join(chapters[-1]["meta"][1], cur_dir[1])
                    path = os.path.join("docs", base, "%s-%s.md" % (code, title))
                    sec_dir = cur_dir[1]
                else:
                    if cur_dir is not None:
                        cur_dir = None
                    path = os.path.join("docs", chapters[-1]["meta"][1], "%s-%s.md" % (code, title))
                    sec_dir = None
                d = Doc(code, title, level, lines, focus, chapters[-1]["meta"], sec_dir, path)
                if sec_dir is not None:
                    chapters[-1]["sections"][-1]["docs"].append(d)
                else:
                    chapters[-1]["sections"].append({"dir": None, "docs": [d]})
    return chapters


def all_docs(chapters):
    out = []
    for ch in chapters:
        for sec in ch["sections"]:
            out.extend(sec["docs"])
    return out


def dirname_of(doc):
    return os.path.dirname(doc.abs)


def scaffold(chapters):
    os.makedirs(DOCS, exist_ok=True)
    for ch in chapters:
        os.makedirs(os.path.join(DOCS, ch["meta"][1]), exist_ok=True)
        for d in ch["dirs"]:
            os.makedirs(os.path.join(DOCS, ch["meta"][1], d[1]), exist_ok=True)
    print("目录骨架已建立：%d 章" % len(chapters))


def rel_link(from_doc, to_path_abs):
    return os.path.relpath(to_path_abs, os.path.dirname(from_doc.abs)).replace("\\", "/")


def nav_footer(doc, prev_doc, next_doc):
    chap_readme = os.path.join(DOCS, doc.chapter[1], "README.md")
    parts = []
    if prev_doc:
        label = "%s %s" % (prev_doc.code, prev_doc.title)
        parts.append("**上一节**：[%s](%s)" % (label, rel_link(doc, prev_doc.abs)))
    else:
        parts.append("**上一节**：—")
    parts.append("**本章目录**：[%s](%s)" % (doc.chapter[2], rel_link(doc, chap_readme)))
    if next_doc:
        label = "%s %s" % (next_doc.code, next_doc.title)
        parts.append("**下一节**：[%s](%s)" % (label, rel_link(doc, next_doc.abs)))
    else:
        parts.append("**下一节**：—")
    return "\n---\n\n" + "　|　".join(parts) + "\n"


def footer(chapters):
    docs = all_docs(chapters)
    done = 0
    for i, d in enumerate(docs):
        if not os.path.exists(d.abs):
            continue
        prev_d = docs[i - 1] if i > 0 else None
        next_d = docs[i + 1] if i < len(docs) - 1 else None
        # 只有同章或相邻章才有标题意义，保持全局顺序即可
        with io.open(d.abs, encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"\n---\n\n\*\*上一节\*\*.*\Z", "", text, flags=re.S).rstrip() + "\n"
        text += nav_footer(d, prev_d, next_d)
        with io.open(d.abs, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        done += 1
    print("已补导航页脚：%d 篇" % done)


def chapter_index(ch, docs_in_chapter):
    code, dirname, title = ch["meta"]
    out = ["# %s" % title, ""]
    out.append("> 本章共 %d 篇细化文档。文档编号与大纲小节一一对应；拆分的小节以独立子目录承载。" % len(docs_in_chapter))
    out.append("")
    out.append("**章内导航**：[返回总目录](../README.md)")
    out.append("")
    for sec in ch["sections"]:
        if sec["dir"] is None:
            for d in sec["docs"]:
                ok = "✅" if os.path.exists(d.abs) else "⬜"
                out.append("- %s [%s %s](%s)" % (ok, d.code, d.title, os.path.basename(d.path)))
        else:
            dcode, ddir, dtitle = sec["dir"]
            out.append("")
            out.append("### %s %s" % (dcode, dtitle))
            out.append("")
            for d in sec["docs"]:
                ok = "✅" if os.path.exists(d.abs) else "⬜"
                out.append("- %s [%s %s](%s/%s)" % (ok, d.code, d.title, ddir, os.path.basename(d.path)))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def total_stats(chapters):
    docs = all_docs(chapters)
    exists = [d for d in docs if os.path.exists(d.abs)]
    lines = 0
    for d in exists:
        with io.open(d.abs, encoding="utf-8") as f:
            lines += sum(1 for _ in f)
    return len(docs), len(exists), lines


def index(chapters):
    docs = all_docs(chapters)
    n_total, n_done, n_lines = total_stats(chapters)
    out = []
    out.append("# 搜索与推荐技术 · 细化学习文档库")
    out.append("")
    out.append("> 本目录是《搜索与推荐技术系统学习大纲（修订版 v2.0）》的逐节细化版：**目录层级与大纲完全一致**（章 → 节），"
               "个别重点小节拆分为独立子目录继续展开。每篇文档可单独阅读、单独验收，合起来覆盖大纲全部 19 章。")
    out.append("")
    out.append("| 项目 | 数值 |")
    out.append("| :--- | :--- |")
    out.append("| 章数 | %d |" % len(chapters))
    out.append("| 文档数 | %d |" % n_total)
    out.append("| 已完成 | %d |" % n_done)
    out.append("| 正文行数 | 约 %s 行 |" % format(n_lines, ","))
    out.append("")
    out.append("## 怎么用这套文档")
    out.append("")
    out.append("1. **按章推进**：每章先读该章 README 的文档清单，再按编号顺序读；编号顺序即学习顺序（个别小节另有建议顺序，见该章 README 的提示）。")
    out.append("2. **每篇先看三件事**：开头的「结论先行」、文末的「掌握标志自检」与「练习」。读不进去时先看结论，读完立刻做自检。")
    out.append("3. **以产出验收**：每篇文档的练习都对应一个可交付物（一张表、一份报告、一段代码）。产出物攒够，就是大纲说的「掌握标志」。")
    out.append("4. **配合实战**：第 17 章四个项目是主线，其他章节的练习尽量挂着项目做，避免只读不练。")
    out.append("5. **卡住就回退**：某篇读不懂，通常是前置没打牢，文档开头的「前置」会指出该回看哪一篇。")
    out.append("")
    out.append("## 章节索引")
    out.append("")
    out.append("| 章 | 标题 | 文档数 | 完成度 |")
    out.append("| :--- | :--- | :--- | :--- |")
    for ch in chapters:
        cd = [d for s in ch["sections"] for d in s["docs"]]
        ok = sum(1 for d in cd if os.path.exists(d.abs))
        out.append("| [%s](%s/README.md) | %s | %d | %d/%d |" % (ch["meta"][0], ch["meta"][1], ch["meta"][2], len(cd), ok, len(cd)))
    out.append("")
    out.append("## 章节目录明细")
    out.append("")
    for ch in chapters:
        out.append("### [%s](%s/README.md)" % (ch["meta"][2], ch["meta"][1]))
        out.append("")
        for sec in ch["sections"]:
            if sec["dir"] is None:
                for d in sec["docs"]:
                    ok = "✅" if os.path.exists(d.abs) else "⬜"
                    out.append("- %s [%s %s](%s)" % (ok, d.code, d.title, d.rel_to_docs))
            else:
                out.append("- **%s %s**" % (sec["dir"][0], sec["dir"][2]))
                for d in sec["docs"]:
                    ok = "✅" if os.path.exists(d.abs) else "⬜"
                    out.append("  - %s [%s %s](%s)" % (ok, d.code, d.title, d.rel_to_docs))
        out.append("")
    out.append("## 文档写作约定")
    out.append("")
    out.append("- **层级**：`#` 用「编号 + 小节标题」，`##` 用中文序号 + 主题（如「## 三、核心原理」），`###` 用具体要点。")
    out.append("- **每篇固定栏目**：结论先行 → 问题与边界 → 核心原理 → 方案对比与选型 → 工程落地 → 度量验收 → 常见坑 → 掌握标志自检 → 练习 → 延伸阅读。")
    out.append("- **数字口径**：文中出现的量化数字，凡非公开基准的一律标注「示例」或「估算」，避免被当成结论引用。")
    out.append("- **交叉引用**：跨节引用只写编号与标题（如「见 9.2.2」），不写相对链接，链接统一由脚本生成，避免死链。")
    out.append("")
    with io.open(os.path.join(DOCS, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out).rstrip() + "\n")
    for ch in chapters:
        cd = [d for s in ch["sections"] for d in s["docs"]]
        with io.open(os.path.join(DOCS, ch["meta"][1], "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(chapter_index(ch, cd))
    print("索引已生成：docs/README.md + %d 个章目录 README" % len(chapters))


TASK_HEAD = """# 任务单 {bid}：{n} 篇细化文档

## 必读（开始前先读完，再动笔）
1. `_写作规范与文档模板.md` —— 写作规范与结构模板，逐条遵守。
2. 范文：`docs/02-前置基础层-IR与机器学习/2.1-信息检索核心基础/2.1.2-经典检索模型与BM25推导.md` —— 目标质量与密度以此为基准。
3. 大纲原文对应章节：`搜索与推荐技术系统学习大纲.md`（每篇文档的「大纲要点」已摘录，需要上下文时回原文）。

## 通用要求
- 每篇用 `write` 工具一次性创建，路径见下，**相对工作区根目录**。
- 第一行必须是指定标题行，一字不改。
- 篇幅为目标行数的 ±20%（markdown 源码行数，含空行）。宁深勿水：宁可少写一个次要子点，也不要用空话凑行数。
- 禁止写任何 markdown 相对链接、禁止写文末导航（脚本统一生成）、禁止写 `TODO`。
- 示例数字必须标注「示例」或「估算」，不要伪造基准测试结论。
- 中文与英文/数字之间加空格；标点用中文全角；公式与伪代码放代码块。
- 术语统一：Query / Item / 召回 / 粗排 / 精排 / 重排 / 混排 / 相关性 / 标注集 / 掌握标志。

## 待写文件
"""


def tasks(chapters):
    docs = {d.code: d for d in all_docs(chapters)}
    tdir = os.path.join(ROOT, "_plans", "tasks")
    os.makedirs(tdir, exist_ok=True)
    for i, batch in enumerate(BATCHES, 1):
        bid = "t%02d" % i
        out = [TASK_HEAD.format(bid=bid, n=len(batch))]
        for j, code in enumerate(batch, 1):
            d = docs[code]
            out.append("### %d. `%s`" % (j, d.path.replace("\\", "/")))
            out.append("- 标题行：`%s`" % d.heading)
            out.append("- 目标篇幅：**%d 行左右**" % d.lines)
            out.append("- 所属：%s" % d.chapter[2])
            if d.lines >= 440:
                out.append("- 深度：重点篇，要求有推导/代码/参数级细节，不能停留在概念罗列")
            out.append("- 大纲要点（必须覆盖，可扩展但不能遗漏）：%s" % d.focus)
            out.append("")
        out.append("## 完成标准")
        out.append("- [ ] 全部 %d 个文件已创建，首行标题与任务单一致" % len(batch))
        out.append("- [ ] 每篇都含「结论先行」「常见坑」「掌握标志自检」「练习」四个栏目")
        out.append("- [ ] 每篇有至少 2 个表格、1 段可运行或可执行的代码/配置/公式")
        out.append("- [ ] 无相对链接、无文末导航、无 TODO、无占位符")
        with io.open(os.path.join(tdir, bid + ".md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out).rstrip() + "\n")
    print("任务单已生成：%d 份 -> _plans/tasks/" % len(BATCHES))


LINK_RE = re.compile(r"\]\(([^)\s]+?\.md)(?:#[^)]*)?\)")


def check(chapters):
    docs = all_docs(chapters)
    problems = []
    missing = []
    for d in docs:
        if not os.path.exists(d.abs):
            missing.append(d)
            continue
        try:
            with io.open(d.abs, encoding="utf-8") as f:
                text = f.read()
        except UnicodeDecodeError:
            problems.append("%s: 非 UTF-8 编码（统一用 write 工具创建）" % d.path)
            continue
        lines = text.count("\n") + 1
        first = text.split("\n", 1)[0].strip()
        if first != d.heading:
            problems.append("%s: 首行标题不符 -> %r（应为 %r）" % (d.path, first, d.heading))
        if lines < int(d.lines * 0.7):
            problems.append("%s: 篇幅偏短 %d 行（目标 %d）" % (d.path, lines, d.lines))
        h2 = len(re.findall(r"^## ", text, flags=re.M))
        if h2 < 5:
            problems.append("%s: 二级标题仅 %d 个，结构可能不完整" % (d.path, h2))
        for must in ["结论", "常见坑", "掌握标志", "练习"]:
            if must not in text:
                problems.append("%s: 缺少栏目「%s」" % (d.path, must))
        if re.search(r"\*\*上一节\*\*", text) and text.count("**上一节**") > 1:
            problems.append("%s: 导航页脚重复" % d.path)
        for m in LINK_RE.finditer(text):
            target = m.group(1)
            if target.startswith("http"):
                continue
            p = os.path.normpath(os.path.join(os.path.dirname(d.abs), target))
            if not os.path.exists(p):
                problems.append("%s: 死链 -> %s" % (d.path, target))
            if target.endswith("README.md") and p != os.path.join(DOCS, "README.md"):
                # 章目录 README 也算合法
                pass
        if os.path.getsize(d.abs) < 2000:
            problems.append("%s: 文件过小" % d.path)
    print("总文档 %d 篇，已存在 %d 篇，缺失 %d 篇" % (len(docs), len(docs) - len(missing), len(missing)))
    if missing:
        print("缺失清单：")
        for d in missing:
            print("  - %s" % d.path.replace("\\", "/"))
    if problems:
        print("问题 %d 条：" % len(problems))
        for p in problems[:80]:
            print("  - " + p)
    else:
        print("校验通过：标题、篇幅、栏目、链接均无问题")
    return 0 if not problems and not missing else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    chapters = load()
    if cmd == "scaffold":
        scaffold(chapters)
    elif cmd == "index":
        index(chapters)
    elif cmd == "footer":
        footer(chapters)
    elif cmd == "tasks":
        tasks(chapters)
    elif cmd == "check":
        sys.exit(check(chapters))
    else:
        print("未知命令: %s" % cmd)
