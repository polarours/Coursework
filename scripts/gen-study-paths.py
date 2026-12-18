"""Generate book/start-here.qmd from the repository's real measurements.

Study paths are built from measured facts, not from a feeling about difficulty:
lines of reference code, whether an automated suite exists, and how many
walkthrough chapters were written. The generator reads problems/ directly, so
the page can never drift from the repository.

Run: python3 scripts/gen-study-paths.py
"""

import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROBLEMS = ROOT / "problems"
OUT = ROOT / "book" / "start-here.qmd"

EXTS = {".py", ".go", ".h", ".hpp", ".cpp", ".cc", ".java", ".rs", ".js", ".c"}


def language(d: pathlib.Path) -> str:
    sol = d / "solution"
    def any_of(*suffixes):
        return any(p.is_file() and p.suffix in suffixes for p in sol.rglob("*"))
    if sol.exists():
        if any_of(".go"):
            return "Go"
        if any_of(".cpp", ".cc", ".c", ".h", ".hpp"):
            return "C++"
        if any_of(".py"):
            return "Python"
        if any_of(".java"):
            return "Java"
    # header-only handouts sitting at the problem root
    if any(p.is_file() and p.suffix in {".h", ".hpp", ".cpp", ".c"} for p in d.glob("*")):
        return "C++"
    return "—"


def measure(d: pathlib.Path) -> dict:
    sol = d / "solution"
    loc = 0
    if sol.exists():
        for p in sol.rglob("*"):
            if p.is_file() and p.suffix in EXTS:
                loc += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
    if loc == 0:
        for p in d.glob("*"):
            if p.is_file() and p.suffix in EXTS:
                loc += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())

    tests = []
    if (d / "tests" / "run.sh").exists():
        tests.append("run.sh")
    tests.extend(sorted(p.name for p in (d / "tests").glob("test_*.py"))) if (d / "tests").exists() else None
    docs = len(list(d.glob("0[1-7]-*.md")))

    # human-facing title from the README's first heading
    title = d.name
    readme = d / "README.md"
    if readme.exists():
        m = re.search(r"^#\s+(.+)$", readme.read_text(encoding="utf-8", errors="ignore"), re.M)
        if m:
            title = m.group(1).strip()

    return {
        "slug": d.name,
        "num": d.name.split("-")[0],
        "title": title,
        "lang": language(d),
        "loc": loc,
        "tests": tests,
        "docs": docs,
    }


def short_title(t: str, limit: int = 46) -> str:
    """READMEs read "# 019 · Georgia Tech — 布隆过滤器"; keep the last part."""
    t = t.lstrip("#").strip()
    if "—" in t:
        t = t.split("—")[-1].strip()
    elif "·" in t:
        t = t.split("·")[-1].strip()
    t = re.sub(r"（真实高校作业）|\(real course assignment\)", "", t).strip()
    return t if len(t) <= limit else t[: limit - 1] + "…"


def table(rows, with_lang=True) -> str:
    head = "| # | 题目 / Problem | 参考代码 | 自动测试 |" if with_lang else "| # | 题目 / Problem | 参考代码 | 测试 |"
    sep = "|---|---|---|---|"
    body = []
    for r in rows:
        test = "有" if r["tests"] else "无"
        title = short_title(r["title"])
        link = f"[{r['num']}](problems/{r['slug']}.html)"
        body.append(f"| {link} | {title} | {r['loc']} 行 | {test} |")
    return "\n".join([head, sep] + body)


def suite_status():
    """Run every suite and report what actually happened, not what we hope."""
    try:
        out = subprocess.run(
            ["bash", str(ROOT / "scripts" / "run-problem.sh")],
            capture_output=True, text=True, timeout=900, cwd=ROOT,
        ).stdout
    except Exception as exc:  # noqa: BLE001 - the page must still build
        return None, str(exc)
    m = re.search(r"passed (\d+), failed (\d+), skipped (\d+)", out)
    if not m:
        return None, "no summary line"
    return tuple(int(g) for g in m.groups()), None


def main() -> None:
    rows = [measure(d) for d in sorted(PROBLEMS.iterdir()) if d.is_dir()]
    coded = [r for r in rows if r["loc"] > 0]
    coded.sort(key=lambda r: r["loc"])

    small = [r for r in coded if r["loc"] <= 70]
    medium = [r for r in coded if 70 < r["loc"] <= 200]
    large = [r for r in coded if r["loc"] > 200]

    # path one promises four *passing* implementations, so it may only use
    # problems that actually ship a suite
    afternoon = [r for r in small if r["tests"]][:4]
    small_loc = sum(r["loc"] for r in afternoon)
    med_median = sorted(r["loc"] for r in medium)[len(medium) // 2]
    total_loc = sum(r["loc"] for r in coded)

    # thematic tracks, grouped by what the problem actually teaches
    tracks = {
        "数据结构与抽象 / Data structures and abstractions": [
            "018-mit-6602-lru-cache", "026-uci-ics46-bst-avl", "025-uci-ecs36c-linkedlist",
            "029-ucb-cs61b-deque61b",
        ],
        "系统 / Systems": [
            "012-ucb-cs61c-cache", "016-mit-shell", "008-cmu-15445-buffer-pool",
            "005-mit-6.1810-xv6",
        ],
        "网络与分布式 / Networks and distribution": [
            "002-stanford-cs144-tcp", "001-mit-6.824-raft",
        ],
        "智能系统 / Intelligent systems": [
            "014-princeton-cos226-8puzzle", "011-stanford-cs231n-neuralnet",
        ],
        "密码与编码 / Cryptography and encoding": [
            "009-stanford-cs155-crypto", "020-cornell-enigma",
        ],
    }
    by_slug = {r["slug"]: r for r in rows}

    track_md = []
    for name, slugs in tracks.items():
        present = [by_slug[s] for s in slugs if s in by_slug]
        if not present:
            continue
        track_md.append(f"**{name}**\n")
        track_md.append(table(present))
        track_md.append("")

    counts, err = suite_status()
    if counts:
        passed, failed, skipped = counts
        health = (
            f"最后一次真实运行：**{passed} 个套件通过，{failed} 个失败，{skipped} 个题没有自动化测试**"
            f"（`bash scripts/run-problem.sh`）。这个数字由本页的生成脚本实际执行得出，不是声明。"
        )
        health_en = (
            f"Last real run: **{passed} suites passed, {failed} failed, {skipped} without a suite** "
            f"(`bash scripts/run-problem.sh`). Measured by this page's generator, not asserted."
        )
    else:
        health = f"（未能运行测试套件：{err}）"
        health_en = f"(suite run unavailable: {err})"

    page = f"""---
title: "Start Here <span class='zh-inline'>(从这里开始)</span>"
---

> 34 道题、四卷正文、{total_loc:,} 行参考代码。这个页面回答一个很实际的问题：**你手上有多少时间，就该从哪一道开始。**
>
> This page answers one practical question: given the time you actually have, which problem should you open first?

## 这个页面上的数字是怎么来的 / Where the numbers come from

所有"参考代码"行数由 `scripts/gen-study-paths.py` 扫描 `problems/` 统计得出，不是印象。自动化测试一栏指该题是否有可一键运行的测试套件——这是"做完了没有"的客观标准，不是自我感觉。

Every line count below is produced by scanning the repository; no estimate is typed by hand. The "automated tests" column tells you whether the problem ships a suite you can run — that is the objective definition of *finished*.

## 你可能需要的三种路径 / Three paths, by how much time you have

| 你有 / You have | 走这条 / Take this | 你会得到 / You end up with |
|---|---|---|
| 一个下午 / An afternoon | 下面四道小体量题（共 {small_loc} 行，全部带测试） | 四个能跑过测试的实现 / four passing implementations |
| 一个周末 / A weekend | 一道中等题，读完它的 7 章（中位 {med_median} 行） | 一道完整走完的题 / one problem, start to finish |
| 一个学期 / A semester | 按主题轨道逐条推进（见下） | 跨领域的完整覆盖 / full coverage across areas |

::: {{.callout-note}}
按每小时 40–60 行**新写**代码的学习速度估算，第一行那条路径约需 2–4 小时。这是估算，不是测量——你的实际速度取决于对语言的熟悉程度。真正需要测量的只有一件事：测试有没有通过。

At 40–60 new lines of code per hour, path one is roughly 2–4 hours of work. This is an estimate, not a measurement — your actual pace depends on how well you know the language. The only measured thing is whether the tests pass.
:::

## 这个仓库现在是健康的吗 / Is any of this actually verified

{health}

{health_en}

> Every number in this project is supposed to come from a real run. That includes this sentence.

## 路径一：一个下午 / Path one — an afternoon

这四道题的参考实现加起来只有 {small_loc} 行，每一道都能在几分钟内读完代码、理解它要解决的问题：

{table(afternoon)}

做完之后，用一条命令验证：

```bash
bash scripts/run-problem.sh 019
```

把 `019` 换成任意题目编号都可以。`bash scripts/run-problem.sh --list` 会列出全部 34 道题以及它们有没有测试。

## 路径二：一个周末 / Path two — a weekend

挑一道中等体量的题，**不要只看代码**：它的七章覆盖题目解读、设计思路、逐步实现、正确性与复杂度、调试与测试、踩坑清单、延伸练习。完整走一遍，比快速看完三道题有用。

{table(medium[:8])}

## 路径三：按主题轨道 / Path three — thematic tracks

如果你的目标是某个具体领域而不是"做完几道题"，按轨道走。轨道内的顺序按代码体量从小到大，先建立概念再处理复杂实现：

{chr(10).join(track_md).rstrip()}

## 全部 34 道题的体量 / Every problem, measured

| # | 题目 / Problem | 语言 | 参考代码 | 自动测试 | 解析章节 |
|---|---|---|---|---|---|
""" + "\n".join(
        f"| {r['num']} | {short_title(r['title'])} | {r['lang']} | {r['loc']} 行 | {'有' if r['tests'] else '无'} | {r['docs']}/7 |"
        for r in sorted(coded, key=lambda x: x["loc"])
    ) + f"""

规模跨度是真实的：最小的题 {coded[0]['loc']} 行，最大的题 {coded[-1]['loc']} 行——**相差 {coded[-1]['loc'] // max(1, coded[0]['loc'])} 倍**。这就是为什么需要分级，而不是把所有题当成同一件事。

## 一道题该怎么用 / How to actually work through one problem

七章不是装饰，它们对应一个具体的循环：

1. **读 03-逐步实现**，但先别抄。合上文档，自己写。
2. **跑测试**：`bash scripts/run-problem.sh <编号>`。失败是正常的。
3. **卡住时读 06-踩坑清单**，那里记录的是真实踩过的坑，不是想象出来的。
4. **做完后读 04-正确性与复杂度**，检查你的复杂度和边界条件是否一致。
5. **最后读 07-延伸练习**，那才是真正拉开差距的部分。

> **English:** Read the walkthrough with the document closed and write the code yourself; run the suite to get an objective verdict; read the pitfalls only when stuck; check complexity last; and treat the extension exercises as the part that actually separates levels.

## 做完之后 / After you finish

如果你做出了一道题的实现而它通过了测试，那它的价值就已经兑现了——参考实现放在仓库里，不是给读者抄的，是给出题人留的记录。所有数字（包括本页的行数）都可以用 `scripts/` 下的脚本重新算出来。
"""

    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"  {len(rows)} problems, {len(coded)} with code, total {total_loc} LOC")
    print(f"  small(<=70)={len(small)} medium={len(medium)} large={len(large)}")


if __name__ == "__main__":
    main()
