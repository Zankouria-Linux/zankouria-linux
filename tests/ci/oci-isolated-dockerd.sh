#!/usr/bin/env bash
# Start an ephemeral rootless Docker daemon in its own user/mount/net/pid
# namespaces with a private vfs data-root and run CMD inside that environment.
# Never touches the host Docker daemon socket or host images.
set -euo pipefail

BASE="${1:?usage: $0 BASE CMD}"
CMD="${2:?usage: $0 BASE CMD}"
for tool in dockerd docker unshare newuidmap newgidmap; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "STOP: falta $tool" >&2
        exit 2
    }
done

UID_HOST="$(id -u)"
GID_HOST="$(id -g)"
USER_NAME="$(id -un)"
read -r SUBUID_START SUBUID_COUNT < <(
    awk -F: -v u="$USER_NAME" '$1 == u { print $2, $3; exit }' /etc/subuid
) || true
read -r SUBGID_START SUBGID_COUNT < <(
    awk -F: -v u="$USER_NAME" '$1 == u { print $2, $3; exit }' /etc/subgid
) || true
SUBUID_START="${SUBUID_START:-100000}"
SUBUID_COUNT="${SUBUID_COUNT:-65536}"
SUBGID_START="${SUBGID_START:-100000}"
SUBGID_COUNT="${SUBGID_COUNT:-65536}"
# User namespaces cannot map a full 65536 range without a subordinate ID that
# covers it; fall back to count=1 for the secondary range if the file is short.
if [ "$SUBUID_COUNT" -lt 65536 ]; then SUBUID_COUNT=1; fi
if [ "$SUBGID_COUNT" -lt 65536 ]; then SUBGID_COUNT=1; fi

CGROUP_HOST="${ZANKOURIA_OCI_CGROUP_HOST:-}"
if [ -z "$CGROUP_HOST" ]; then
    cgroup_rel="$(awk -F: '$1 == "0" { print $3; exit }' /proc/self/cgroup)"
    cgroup_root="${cgroup_rel%%.service*}.service"
    if [ -n "$cgroup_rel" ] && [ -d "/sys/fs/cgroup$cgroup_root" ]; then
        CGROUP_HOST="/sys/fs/cgroup$cgroup_root"
    else
        CGROUP_HOST="/sys/fs/cgroup/user.slice/user-${UID_HOST}.slice/user@${UID_HOST}.service"
    fi
fi
[ -d "$CGROUP_HOST" ] || {
    echo "STOP: cgroup host no encontrado: $CGROUP_HOST" >&2
    exit 2
}
export CGROUP_HOST

mkdir -p "$BASE/data" "$BASE/exec" "$BASE/run"
cat > "$BASE/daemon.json" <<JSON
{
  "data-root": "$BASE/data",
  "exec-root": "$BASE/exec",
  "pidfile": "$BASE/run/dockerd.pid",
  "hosts": ["unix://$BASE/run/docker.sock"],
  "storage-driver": "vfs",
  "group": "root",
  "bridge": "none",
  "iptables": false,
  "ip6tables": false,
  "ip-forward": false,
  "ip-masq": false,
  "log-level": "error"
}
JSON

cat > "$BASE/daemon-runner.sh" <<'INNER'
#!/usr/bin/env bash
set -euo pipefail
BASE="$1"
CMD="$2"
mount --make-rprivate /
mount -t tmpfs tmpfs /run
mkdir -p /run/docker
mount --bind "$CGROUP_HOST" /sys/fs/cgroup
dockerd --config-file "$BASE/daemon.json" >"$BASE/run/dockerd.log" 2>&1 &
dockerd_pid=$!
cleanup() {
    kill "$dockerd_pid" >/dev/null 2>&1 || true
    wait "$dockerd_pid" >/dev/null 2>&1 || true
    # Remove daemon storage as namespace root: layer files may be owned by
    # subordinate IDs the outer host user cannot traverse directly.
    rm -rf "$BASE/data" "$BASE/exec" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM HUP
export DOCKER_HOST="unix://$BASE/run/docker.sock"
ready=0
for _ in $(seq 1 200); do
    if docker info >/dev/null 2>&1; then ready=1; break; fi
    if ! kill -0 "$dockerd_pid" 2>/dev/null; then
        echo "STOP: dockerd aislado terminó antes de estar listo" >&2
        tail -n 80 "$BASE/run/dockerd.log" >&2
        exit 1
    fi
    sleep 0.2
done
if [ "$ready" -ne 1 ]; then
    echo "STOP: dockerd aislado no respondió" >&2
    tail -n 80 "$BASE/run/dockerd.log" >&2
    exit 1
fi
export TRANSFER_BASE="$BASE"
bash "$CMD"
INNER
chmod +x "$BASE/daemon-runner.sh"

cat > "$BASE/userns-inner.sh" <<'INNER'
#!/usr/bin/env bash
set -euo pipefail
FIFO="$1"
BASE="$2"
CMD="$3"
read -r _ < "$FIFO" || true
exec unshare --mount --net --pid --fork --mount-proc bash "$BASE/daemon-runner.sh" "$BASE" "$CMD"
INNER
chmod +x "$BASE/userns-inner.sh"

FIFO="$BASE/map-fifo"
rm -f "$FIFO"
mkfifo -m 666 "$FIFO"
unshare -U bash "$BASE/userns-inner.sh" "$FIFO" "$BASE" "$CMD" &
child=$!
for _ in $(seq 1 100); do
    [ -p "$FIFO" ] || break
    sleep 0.05
done
sleep 0.2
newuidmap "$child" 0 "$UID_HOST" 1 1 "$SUBUID_START" "$SUBUID_COUNT"
newgidmap "$child" 0 "$GID_HOST" 1 1 "$SUBGID_START" "$SUBGID_COUNT"
echo go > "$FIFO"
rc=0
wait "$child" || rc=$?
rm -f "$FIFO"
find "$CGROUP_HOST/docker" -depth -type d -empty -delete 2>/dev/null || true
exit "$rc"
