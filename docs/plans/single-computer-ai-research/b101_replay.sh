#!/usr/bin/env bash
# From the feature checkout, use trusted private archives and an empty work directory.
set -euo pipefail
work=$(realpath "$1")
archive=$(realpath "$2")
prior=$(realpath "$3")
current=$PWD
mkdir "$work/reports"
export CUDA_VISIBLE_DEVICES='' PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

compare_study() {
    local study=$1 copy=$2 stage=$3 source=$4
    local location="$archive/Steering $study" name="$work/reports/$stage-$study-$copy"
    local pin
    pin=$(awk -v path="$copy-scores/products.json" '$2 == path {print $1}' "$location/input-pins.sha256")
    local metrics=(near reverse equal_near equal_reverse)
    if [[ $study == priority ]]; then
        metrics=(order_near close_near order_reverse close_reverse)
    fi
    (
        cd "$source"
        export PYTHONPATH="$source"
        /usr/bin/time -f '%e %M' -o "$name.time" python -m tuldok_project compare-saved-seeds \
            "$work/$study/project" "$location/$copy-scores" "$study" --arms signal clock \
            --metrics "${metrics[@]}" --paired-change within-arm \
            --pair "${metrics[0]}" "${metrics[1]}" --pair "${metrics[2]}" "${metrics[3]}" \
            --case-prefix base- 2048 --paired-prefix fast- --expect-inventory "$pin" \
            --reading-limit 393216 --limit 5 --follow --json > "$name.json"
    )
}

for study in shift priority; do
    git clone -q -b "study/steering-$study" "$archive/Steering $study/project.bundle" "$work/$study"
done
for stage in before after; do
    source=$prior
    if [[ $stage == after ]]; then source=$current; fi
    for study in shift priority; do
        for copy in study replay; do
            compare_study "$study" "$copy" "$stage" "$source"
        done
    done
done
PYTHONPATH="$current" python docs/plans/single-computer-ai-research/b101_replay.py \
    "$work" "$archive" "$work/reports"
