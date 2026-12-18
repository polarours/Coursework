"""Insert a "problems for this chapter" block at the end of each chapter.

Reads book/project-map.yml (hand-written pairings) and problems/ (measured
sizes), then writes one table into each mapped chapter. The block is fenced by
HTML comment markers so re-running replaces it instead of stacking duplicates.

Run: python3 scripts/link-chapters-problems.py
"""

import pathlib
import re

import tomllib   # stdlib from 3.11; avoids a dependency the repo does not need

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOOK = ROOT / "book"
PROBLEMS = ROOT / "problems"
MAP_FILE = BOOK / "project-map.toml"

BEGIN = "<!-- chapter-projects:begin -->"
END = "<!-- chapter-projects:end -->"

EXTS = {".py", ".go", ".h", ".hpp", ".cpp", ".cc", ".java", ".rs", ".js", ".c"}


def measure(slug: str) -> dict:
    d = PROBLEMS / slug
    if not d.exists():
        return {"slug": slug, "title": slug, "loc": 0, "tests": False}
    loc = 0
    sol = d / "solution"
    if sol.exists():
        for p in sol.rglob("*"):
            if p.is_file() and p.suffix in EXTS:
                loc += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
    if loc == 0:
        for p in d.glob("*"):
            if p.is_file() and p.suffix in EXTS:
                loc += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())

    title = slug.split("-", 1)[1].replace("-", " ")
    readme = d / "README.md"
    if readme.exists():
        m = re.search(r"^#\s+(.+)$", readme.read_text(encoding="utf-8", errors="ignore"), re.M)
        if m:
            t = m.group(1).lstrip("#").strip()
            if "—" in t:
                t = t.split("—")[-1].strip()
            title = re.sub(r"（真实高校作业）", "", t).strip()

    has_tests = (d / "tests" / "run.sh").exists() or any(
        p.name.startswith("test_") for p in (d / "tests").glob("*")
    ) if (d / "tests").exists() else False

    return {"slug": slug, "num": slug.split("-")[0], "title": title, "loc": loc, "tests": has_tests}


def render(chapter: str, spec: dict) -> str:
    slugs = spec.get("problems") or []
    why = (spec.get("why") or "").strip()
    vol = chapter.split("/")[0]
    rows = []
    for slug in slugs:
        m = measure(slug)
        link = f"[{m['num']}](../problems/{slug}.html)"
        test = "有" if m["tests"] else "无"
        rows.append(f"| {link} | {m['title']} | {m['loc']} 行 | {test} |")

    lines = [
        BEGIN,
        "## 对应题目 / Problems for this chapter",
        "",
        why if why else "本章的概念在下列题目里要亲手实现一遍。",
        "",
        "| # | 题目 / Problem | 参考代码 | 自动测试 |",
        "|---|---|---|---|",
    ]
    lines.extend(rows)
    lines += [
        "",
        "每道题的七章解析在 `problems/` 下；验证你的实现只需一条命令：",
        "",
        "```bash",
        f"bash scripts/run-problem.sh {slugs[0].split('-')[0] if slugs else '019'}",
        "```",
        "",
        END,
    ]
    return "\n".join(lines)


def main() -> None:
    mapping = tomllib.loads(MAP_FILE.read_text(encoding="utf-8"))
    touched = 0
    for chapter, spec in mapping.items():
        path = BOOK / chapter
        if not path.exists():
            print(f"MISSING chapter: {chapter}")
            continue
        text = path.read_text(encoding="utf-8")
        block = render(chapter, spec)

        if BEGIN in text and END in text:
            text = re.sub(
                re.escape(BEGIN) + r".*?" + re.escape(END), block, text, flags=re.S
            )
            action = "updated"
        else:
            # place it just before the sources section, otherwise at the end
            m = re.search(r"^## 参考来源 / Sources", text, re.M)
            if m:
                text = text[: m.start()] + block + "\n\n" + text[m.start():]
            else:
                text = text.rstrip() + "\n\n" + block + "\n"
            action = "inserted"
        path.write_text(text, encoding="utf-8")
        touched += 1
        print(f"{action:9s} {chapter}  ({len(spec.get('problems') or [])} problems)")

    print(f"\n{touched} chapters linked")
    mapped = sum(len(s.get("problems") or []) for s in mapping.values())
    print(f"{mapped} problem slots; {len(set(p for s in mapping.values() for p in (s.get('problems') or [])))} distinct problems")


if __name__ == "__main__":
    main()
