#!/bin/bash
# queue.sh <parallel> < cells ; each cell line: task arm label rep
# SUBJECT_L and SUBJECT_M name the model behind each neutral label.
: "${SUBJECT_L:?}" "${SUBJECT_M:?}"; export SUBJECT_L SUBJECT_M
cd "$(dirname "$0")/.."
xargs -P "$1" -L 1 bash -c 'm=$SUBJECT_L; [ "$2" = subject-m ] && m=$SUBJECT_M; python3 harness/run.py --task "$0" --arm "$1" --model "$m" --label "$2" --rep "$3" --budget 40 > "runs/$0-$1-$2-$3.log" 2>&1'
