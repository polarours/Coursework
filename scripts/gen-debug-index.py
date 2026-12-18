"""Build book/debug-index.qmd from the real pitfall lists.

152 pitfall entries live in thirty-three `06-踩坑清单.md` files. They are the
most valuable debugging asset in the repository and the least reachable: a
learner who is stuck thinks "my output is off by one", not "let me open problem
034's chapter six".

This groups them by the symptom you would actually search for. The groups are
heuristics over the headings, so a single entry can appear in more than one, and
anything that matches nothing is listed at the end rather than quietly dropped —
the unclassified count is printed every time the page is generated, because a
grouping that silently loses half its input is worse than no grouping.

Run: python3 scripts/gen-debug-index.py
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROBLEMS = ROOT / "problems"
OUT = ROOT / "book" / "debug-index.qmd"
REPO = "https://github.com/polarours/Coursework/blob/master/problems"

# Symptom groups. Each pattern is matched against the raw heading, which is
# bilingual, so patterns include both the Chinese and English wording that
# actually appears in the files.
GROUPS = [
    (
        "崩溃、越界与生命周期 / Crashes, bounds and lifetimes",
        r"越界|段错误|segfault|double free|UB|未定义|空指针|nullptr|未初始|悬挂|dangling|loiter|"
        r"泄漏|leak|生命周期|lifetime|free|realloc|浅拷贝|shallow|置空|哨兵|sentinel|对齐|"
        r"footer|header|双重|收尾|coalescing|伙伴",
    ),
    (
        "并发、卡住与不终止 / Concurrency, hangs and non-termination",
        r"死锁|deadlock|无限|infinite|超时|timeout|不终止|terminat|活锁|starvation|"
        r"零窗口|zero-window|阻塞|竞争|race|并发|concurren|原子|atomic",
    ),
    (
        "结果不可复现 / Non-reproducible results",
        r"不可复现|non-reproducible|随机|random|种子|seed|时间戳|timestamp|"
        r"顺序|order|依赖.*顺序|nondetermin|抖动|thrash|重复初始化|initializ.*twice|"
        r"失效窗口|stale|缓存.*失效",
    ),
    (
        "差一点：边界、回绕与 off-by-one / Off by one, wrapping and edges",
        r"边界|boundary|edge|回绕|wrap|下溢|underflow|溢出|overflow|off-by|"
        r"差一|小一|大.*一|first|last|空容器|empty|0-based|1-based|索引|index|"
        r"截断|truncat|SYN|FIN|序列号|seqno|等长|row width|左半边|half|"
        r"浮点|float|容差|tolerance|小数|small-number|精度|precision",
    ),
    (
        "测试骗了你 / When the test lies",
        r"测试.*错|test.*wrong|断言|assert|oracle|样例|sample|注释态|commented|"
        r"官方测试|official test|没有测试|no test|重复链接|double-link|"
        r"错误目录|wrong directory|自身|sleep|gtest|答案仓库|answer-repo|"
        r"stderr|退出码|exit code|标准输出.*stdout|版本代差|generation gap",
    ),
    (
        "语义、接口与约定 / Semantics, interfaces and conventions",
        r"语义|semantic|接口|interface|约定|convention|合同|contract|"
        r"大小写|case|方向|direction|参数顺序|order of|返回|return value|"
        r"字段|field|`=.*==`|不一致|inconsistent|混淆|confus|"
        r"前缀|prefix|与 HEAD|HEAD 脱节|HEAD out of sync|同步|sync|属性|attribute|special form|闭包|closure|"
        r"静默|silent|抛错|throw|模板|template|optional|类外|out-of-class|"
        r"相对路径|relative|starter|泛型|generic|package|JUnit|非字母|letter|"
        r"命名|naming|签名|signature|协议|protocol",
    ),
    (
        "解析与输入 / Parsing and input",
        r"引号|quote|转义|escape|解析|parse|token|词法|lex|分号|semicolon|"
        r"fgets|line by line|换行|newline|管道符|pipe|重定向|redirect|"
        r"空格|space|JSON|docstring|EOF|flush|注释|comment|标点|punct|"
        r"词法状态|有限状态|fsm|识别|recogni|single star|扫描器|scanner",
    ),
    (
        "算法与数据结构逻辑 / Algorithm and data-structure logic",
        r"启发式|heuristic|可采纳|admissible|剪枝|prun|α-β|alpha-beta|minimax|"
        r"visited|closed set|路径压缩|path compression|环|cycle|并查集|union-find|"
        r"LRU|淘汰|evict|哈希|hash|维度|dimension|梯度|gradient|"
        r"局部.*全局|local.*global|不可解|unsolv|贪心|greedy|"
        r"选票|vote|γ|discount|Q-learning|探索|explor|时间片|quantum|"
        r"负根|negative root|对角|diagonal|叉积|cross|共线|collinear|凸包|convex|"
        r"命中|hit|假阴|假阳|false|转子|rotor|不连通|disconnect|预填|prefill|"
        r"is_valid|board|死亡|death|snake|计数|count|重复计数|double-count|"
        r"脏位|dirty|writeback|旧 term|old-term|陈旧|stale.*term|提交.*旧|"
        r"回填|backpatch|栈不平|stack imbalance|法线|normal|负根|negative root|"
        r"着色|shading|raytrac|背景.*物体|background",
    ),
]


def entries():
    out = []
    for f in sorted(PROBLEMS.glob("*/06-踩坑清单.md")):
        slug = f.parent.name
        num = slug.split("-")[0]
        text = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"^##\s+(?:\d+\.\s*)?(.+)$", text, re.M):
            out.append(
                {
                    "num": num,
                    "slug": slug,
                    "title": m.group(1).strip(),
                    "url": f"{REPO}/{slug}/06-%E8%B8%A9%E5%9D%91%E6%B8%85%E5%8D%95.md",
                }
            )
    return out


def short(t: str, limit: int = 74) -> str:
    return t if len(t) <= limit else t[: limit - 1] + "…"


def main() -> None:
    items = entries()
    classified = set()
    sections = []

    for name, pattern in GROUPS:
        rx = re.compile(pattern, re.I)
        hits = [e for e in items if rx.search(e["title"])]
        if not hits:
            continue
        classified.update(id(e) for e in hits)
        rows = [
            f"| [{e['num']}]({e['url']}) | {short(e['title'])} |"
            for e in hits
        ]
        sections.append(
            f"### {name}（{len(hits)} 条）\n\n| 题 | 症状 |\n|---|---|\n" + "\n".join(rows) + "\n"
        )

    leftover = [e for e in items if id(e) not in classified]
    if leftover:
        rows = [f"| [{e['num']}]({e['url']}) | {short(e['title'])} |" for e in leftover]
        sections.append(
            f"### 未归类的条目（{len(leftover)} 条）\n\n这些条目的标题里没有出现任何一组的特征词。保留在这里，而不是丢掉。\n\n"
            "| 题 | 症状 |\n|---|---|\n" + "\n".join(rows) + "\n"
        )

    covered = len(items) - len(leftover)
    page = f"""---
title: "Debugging Index <span class='zh-inline'>(调试索引)</span>"
number-sections: false
---

> 这一页不是按题号组织的，而是按**你此刻看到的现象**组织。卡住的时候，没人会想"我去翻 034 的第六章"，人会想"我的输出多了个换行"。
>
> Organized by the symptom you are staring at, not by problem number.

{len(items)} 条踩坑记录来自 {len(set(e['slug'] for e in items))} 道题的 `06-踩坑清单.md`，全部是参考实现在开发过程中真实遇到并修掉的问题。分组是按标题里的关键词做的启发式分类，**同一条可能出现在多组**（一个越界既是崩溃也是边界问题），共有 {covered} 条至少落进一组。

These are real bugs met while writing the reference implementations, grouped by
keyword heuristics over their headings. One entry may appear in several groups,
because a bounds bug is both a crash and an edge case. {covered} of {len(items)}
entries fall into at least one group.

## 怎么用这一页 / How to use it

1. 找到和你症状最接近的一组，扫一眼条目标题。
2. 命中之后打开那条记录的原始文件——它给你的不只是现象，还有**当时怎么发现的**和**怎么验证修好了**。
3. 如果你的症状不在任何一组里，说明这个坑我们还没踩过。那不是你的问题。

## 分组

{chr(10).join(sections)}

## 没有被索引到的部分

每道题的 `05-调试与测试.md` 记录的是**完整运行输出**，`04-正确性与复杂度.md` 记录的是为什么这样写是对的。这一页只索引了踩坑清单——因为只有它是"症状 → 原因 → 修法"的形式。

> **English:** The other chapters answer different questions: chapter five shows full run transcripts, chapter four argues correctness. Only the pitfall list is shaped like *symptom → cause → fix*, which is what a stuck person needs.

所有链接指向 GitHub 上的原始文件；页面本身由 `scripts/gen-debug-index.py` 从仓库生成，条目数每次都会重新统计。
"""

    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"  {len(items)} entries, {covered} classified ({covered / len(items) * 100:.0f}%), {len(leftover)} unclassified")


if __name__ == "__main__":
    main()
