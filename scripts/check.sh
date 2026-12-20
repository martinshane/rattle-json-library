#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0

set -euo pipefail
cd "$(dirname "$0")/.."

test "$PWD" = /opt/site
test "$(cat /opt/rattle-revision)" = 3237c1496bb7566637d2bacf51c67d8c984d4e56
test "$RATTLE_HOME" = /opt/rattle/rattle
test -x "$RATTLE_HOME/build/rattle"
test "$(bazel --version)" = "bazel 9.3.1"

echo "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0  $RATTLE_HOME/build/rattle" | sha256sum -c -

# A proved binary is published as an exact copy of its verdict.
# rattle/bazel/rules.bzl:204-214,235-252
# rattle/bazel/proofs.bzl:160-169,287-291
#
# Check both the intermediate verdict and the executable that users run.

check_verdict() {
    local exe="$1"
    test -x "$exe"
    test -s "$exe.verdict"
    cmp "$exe" "$exe.verdict"
    test ! -e "$exe.verdict.axioms"
    test ! -L "$exe.verdict.axioms"
    sha256sum "$exe.verdict"
}

flags=(--config=recheck --jobs=4)

case "$1" in
    project)
        bazel --batch build "${flags[@]}" \
            //coilson:coilson \
            //json_checked:json_checked \
            //cli:coilson_cli \
            //examples/result_cli:result_cli

        check_verdict bazel-bin/examples/result_cli/result_cli
        check_verdict bazel-bin/cli/coilson_cli

        python3 -IB tests/coilson_differential.py bazel-bin/cli/coilson_cli
        python3 -IB tests/result_cli.py bazel-bin/examples/result_cli/result_cli

        bazel --batch test "${flags[@]}" --nocache_test_results \
            //coilson:coilson_test \
            //json_checked:json_checked_test \
            //examples/result_cli:result_cli_test
        ;;

    downstream)
        # This is a genuinely separate root module.
        mkdir /opt/probe
        cp -R tests/downstream/. /opt/probe/
        cd /opt/probe

        bazel --batch build "${flags[@]}" //:probe
        check_verdict bazel-bin/probe
        bazel-bin/probe
        ;;

    *)
        echo "usage: bash scripts/check.sh project|downstream" >&2
        exit 64
        ;;
esac

if [[ -r /sys/fs/cgroup/memory.peak ]]; then
    printf 'Peak cgroup bytes '
    cat /sys/fs/cgroup/memory.peak
fi
