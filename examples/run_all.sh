#!/bin/sh
if [ "$#" -lt 2 ]; then
    printf 'Usage: sh run_all.sh CORPUS_DIR COMMAND [ARG ...]\n' >&2
    exit 2
fi
corpus=$1
shift
if [ ! -f "$corpus/base.vcf" ]; then
    printf 'Missing clean base: %s/base.vcf\n' "$corpus" >&2
    exit 2
fi
for file in "$corpus/base.vcf" "$corpus"/defects/*.vcf; do
    [ -f "$file" ] || continue
    if "$@" "$file" >/dev/null 2>&1; then
        status=0
    else
        status=$?
    fi
    printf '%s\t%s\n' "$status" "$file"
done
