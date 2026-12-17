#!/usr/bin/env bash
# Invoke once per attempt with absolute paths. Run only on trusted local repos.
set -eu
umask 077
D=$1
source_repo=$2
revision=$3
route=$4
case $route in standalone|tuldok) ;; *) exit 2 ;; esac
mkdir "$D"
mkdir "$D"/{home,cache,config}
date +%s.%N > "$D/setup"
# A local clone would bring later answers, tags and unrelated objects.
commit=$(git -C "$source_repo" rev-parse --verify --end-of-options "$revision^{commit}")
git init -q -b trial "$D/work"
git -C "$D/work" fetch -q --no-tags --no-write-fetch-head --no-recurse-submodules "$source_repo" "$commit"
git -C "$D/work" switch -qc "attempt-$(basename "$D")" "$commit"
cp "$(dirname "$0")/brief.md" "$D/"
{
    for name in D CPU DATA APP TU_PYTHON; do
        printf 'export %s=%q\n' "$name" "${!name}"
    done
    printf 'export CARGO_HOME=%q RUSTUP_HOME=%q\n' "$HOME/.cargo" "$HOME/.rustup"
    cat <<'ENV'
export HOME="$D/home" XDG_CACHE_HOME="$D/cache" XDG_CONFIG_HOME="$D/config"
export TULDOK_SETTINGS="$D/config/settings.json" TULDOK_PROJECT_HOME="$D/products"
export PIP_NO_INDEX=1 UV_OFFLINE=1 CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
export GIT_AUTHOR_NAME=Participant GIT_AUTHOR_EMAIL=participant@localhost
export GIT_COMMITTER_NAME=Participant GIT_COMMITTER_EMAIL=participant@localhost
export PATH="$D:$CARGO_HOME/bin:/usr/lib/postgresql/16/bin:$PATH"
umask 077
cd "$D/work" || exit 1
mark() { date "+$1 %s.%N" | tee -a "$D/marks"; }
timed() {
    local phase=$1
    shift
    /usr/bin/time -a -o "$D/compute" -f "$phase %e %U %S %M %x" "$@"
}
ENV
} > "$D/env.sh"
# Tuldok passes PATH and HOME but filters other variables. Avoid invoking
# rustup in a fresh home, even if an author omits the build --env options.
if [[ -e "$D/work/probes/shear-wave-v2/Cargo.lock" ]]; then
    installed="$HOME/.rustup/toolchains/1.92.0-x86_64-unknown-linux-gnu/bin"
    test -x "$installed/cargo" && test -x "$installed/rustc" || exit 1
    {
        echo '#!/usr/bin/env bash'
        printf 'export CARGO_HOME=%q CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2\n' "$HOME/.cargo"
        printf 'export PATH=%q:"$PATH"\n' "$installed"
        printf 'exec %q "$@"\n' "$installed/cargo"
    } > "$D/cargo"
    chmod 700 "$D/cargo"
    env -i HOME="$D/home" PATH="$D:/usr/bin:/bin" cargo metadata --locked --format-version 1 \
        --manifest-path "$D/work/probes/shear-wave-v2/Cargo.toml" >/dev/null
fi
if [[ $route == tuldok ]]; then
    (
        source "$D/env.sh"
        "$TU_PYTHON" "$APP/scripts/local_postgres.py" init --directory "$D/pg" > "$D/init"
        "$TU_PYTHON" "$APP/scripts/local_postgres.py" env --directory "$D/pg" >> "$D/env.sh"
        cat > "$D/tu" <<'WRAPPER'
#!/bin/sh
# No arguments, paths, environment values or unknown command names in timing records.
case "$1" in
    trial|vary|sources|check-trials|build|script|connect|plan|runs|products|progress|evidence|handoff|resume|check|assess|--help) action=$1 ;;
    *) action=other ;;
esac
printf '%s %s\n' "$(date +%s.%N)" "$action" >> "$D/calls"
exec env PYTHONPATH="$APP" "$TU_PYTHON" -m tuldok_project "$@"
WRAPPER
        chmod 700 "$D/tu"
    )
fi
date +%s.%N >> "$D/setup"
