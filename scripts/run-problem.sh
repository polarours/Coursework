#!/usr/bin/env bash
# Run the reference tests for one problem, or for all of them.
#
#   bash scripts/run-problem.sh --list        # what can be run, and what cannot
#   bash scripts/run-problem.sh 019           # one problem, by its number
#   bash scripts/run-problem.sh               # every problem that has tests
#
# A learner who has just finished an implementation wants one thing: an
# objective verdict. Every problem in this repository is therefore reachable
# through this single command, whichever language it is written in —
# tests/run.sh, tests/test_*.py, and Go/C++ suites are all detected here.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROBLEMS="$ROOT/problems"
TIMEOUT="${PROBLEM_TIMEOUT:-180}"

list_problems() {
    printf '%-46s %-8s %s\n' "problem" "lang" "tests"
    local found=0 runnable=0
    for d in "$PROBLEMS"/*/; do
        [ -d "$d" ] || continue
        local name lang tests
        name="$(basename "$d")"
        tests=""
        if [ -f "$d/tests/run.sh" ]; then
            tests="./tests/run.sh"
        else
            local py
            py="$(find "$d/tests" -maxdepth 1 -name 'test_*.py' 2>/dev/null | sort)"
            if [ -n "$py" ]; then
                tests="$(echo "$py" | while IFS= read -r f; do printf 'tests/%s ' "$(basename "$f")"; done)"
            fi
        fi
        if [ -n "$(find "$d/solution" -maxdepth 2 -name '*.go' -print -quit 2>/dev/null)" ]; then
            lang="go"
        elif [ -n "$(find "$d/solution" -maxdepth 2 \( -name '*.cpp' -o -name '*.cc' -o -name '*.c' -o -name '*.h' -o -name '*.hpp' \) -print -quit 2>/dev/null)" ]; then
            lang="c++"
        elif [ -n "$(find "$d/solution" -maxdepth 2 -name '*.py' -print -quit 2>/dev/null)" ]; then
            lang="python"
        else
            lang="?"
        fi
        found=$((found + 1))
        if [ -n "$tests" ]; then
            runnable=$((runnable + 1))
            printf '%-46s %-8s %s\n' "$name" "$lang" "$tests"
        else
            printf '%-46s %-8s %s\n' "$name" "$lang" "(no automated tests)"
        fi
    done
    echo
    echo "$runnable of $found problems have an automated suite"
}

run_one() {
    local dir="$1"
    local name
    name="$(basename "$dir")"

    if [ -f "$dir/tests/run.sh" ]; then
        printf '%-46s ' "$name"
        if ( cd "$dir" && timeout "$TIMEOUT" bash tests/run.sh ) >/tmp/rp.$$.log 2>&1; then
            echo "PASS"
            return 0
        else
            echo "FAIL (log: /tmp/rp.$$.log)"
            tail -4 /tmp/rp.$$.log | sed 's/^/    /'
            return 1
        fi
    fi

    local py
    py="$(find "$dir/tests" -maxdepth 1 -name 'test_*.py' 2>/dev/null | sort)"
    if [ -z "$py" ]; then
        printf '%-46s ' "$name"
        echo "SKIP (no tests)"
        return 0
    fi

    local rc=0
    while IFS= read -r f; do
        if ! ( cd "$dir" && timeout "$TIMEOUT" python3 "${f#"$dir"/}" ) >/tmp/rp.$$.log 2>&1; then
            printf '%-46s ' "$name"
            echo "FAIL in $(basename "$f")"
            tail -4 /tmp/rp.$$.log | sed 's/^/    /'
            rc=1
        fi
    done <<< "$py"
    if [ "$rc" -eq 0 ]; then
        printf '%-46s ' "$name"
        echo "PASS"
    fi
    return "$rc"
}

resolve() {
    local arg="$1"
    local match
    match="$(find "$PROBLEMS" -maxdepth 1 -type d -name "$arg*" | sort | head -1)"
    if [ -z "$match" ]; then
        echo "no problem matches '$arg'" >&2
        return 1
    fi
    printf '%s\n' "$match"
}

case "${1:-}" in
    --list|-l)
        list_problems
        ;;
    "" )
        pass=0; fail=0; skip=0
        for d in "$PROBLEMS"/*/; do
            [ -d "$d" ] || continue
            # command substitution, not a pipe: with `set -o pipefail`, `find -quit`
            # exits early, gets SIGPIPE, and the pipe reports failure even when a
            # test file exists.
            if [ -f "$d/tests/run.sh" ] || [ -n "$(find "$d/tests" -maxdepth 1 -name 'test_*.py' -print -quit 2>/dev/null)" ]; then
                if run_one "${d%/}"; then pass=$((pass+1)); else fail=$((fail+1)); fi
            else
                skip=$((skip+1))
            fi
        done
        echo
        echo "passed $pass, failed $fail, skipped $skip"
        [ "$fail" -eq 0 ]
        ;;
    * )
        dir="$(resolve "$1")" || exit 2
        run_one "$dir"
        ;;
esac
