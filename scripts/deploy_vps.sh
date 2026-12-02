#!/usr/bin/env bash
set -Eeuo pipefail

state=/opt/kopi-webgis-deploy
releases=$state/releases
repository=$state/source.git
backend=/opt/kopi-webgis
public=/var/www/kopi-webgis
api=kopi-webgis.service
branch=refs/heads/main
public_ip=43.134.97.58
repo_https=https://github.com/slabkim/GIS_Kopi_Lampung.git
repo_ssh=git@github.com:slabkim/GIS_Kopi_Lampung.git

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

repo_git() {
    local ssh_command='ssh -o BatchMode=yes'
    if [[ -f /home/ubuntu/.ssh/id_ed25519_kopi_github ]]; then
        ssh_command+=' -o IdentitiesOnly=yes -i /home/ubuntu/.ssh/id_ed25519_kopi_github'
    fi
    runuser -u ubuntu -- env GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="$ssh_command" \
        git -C "$repository" "$@"
}

activate_release() {
    ln -sfn "$1" "$state/.current-$$"
    mv -Tf "$state/.current-$$" "$state/current"
}

check_public_page() {
    if curl -fsS --max-time 5 -H "Host: $public_ip" http://127.0.0.1/index.html |
        cmp -s "$public/index.html" -; then
        return
    fi
    curl -fsS --max-time 5 --resolve "$public_ip:443:127.0.0.1" "https://$public_ip/index.html" |
        cmp -s "$public/index.html" -
}

rollback_on_failure() {
    local status=$?
    local rejected
    if (( status == 0 )); then return; fi
    set +e
    if (( switched )); then
        if [[ -n $previous ]]; then
            activate_release "$previous"
        else
            unlink "$state/current"
            if [[ -L $public ]]; then unlink "$public"; fi
            if [[ -L $backend ]]; then unlink "$backend"; fi
            if [[ -d $backup/site ]]; then mv "$backup/site" "$public"; fi
            if [[ -d $backup/backend ]]; then mv "$backup/backend" "$backend"; fi
        fi
        if systemctl restart "$api" && [[ -n $previous ]]; then
            rejected=${candidate##*/}
            printf '%s\n' "${rejected%%.*}" > "$state/rejected-commit"
        fi
    fi
    if [[ $(readlink "$state/current" 2>/dev/null) != "$candidate" ]]; then
        rm -rf -- "$candidate"
    fi
    printf 'Deploy gagal (kode %s). Cek log layanan kopi-webgis.\n' "$status" >&2
    exit "$status"
}

deploy() {
    local revision nginx_config
    previous=$(readlink "$state/current" 2>/dev/null || true)
    if [[ -n $previous ]]; then
        [[ $(readlink "$backend") == "$state/current" &&
           $(readlink "$public") == "$state/current/site" ]] ||
            fail 'Tautan folder WebGIS berubah. Periksa konfigurasi sebelum deploy.'
    else
        [[ -d $backend && ! -L $backend && -d $public && ! -L $public ]] ||
            fail 'Folder dari setup awal WebGIS belum ditemukan.'
    fi

    repo_git fetch --depth=1 --no-tags origin "+$branch:$branch"
    revision=$(repo_git rev-parse --verify "$branch")
    if [[ $previous == "$releases/$revision."* ]]; then
        printf 'WebGIS sudah memakai commit %s.\n' "$revision"
        return
    fi
    if [[ ${1:-} == automatic && -f $state/rejected-commit &&
          $(<"$state/rejected-commit") == "$revision" ]]; then
        printf 'Commit %s sudah dikembalikan. Menunggu commit berikutnya.\n' "$revision"
        return
    fi

    nginx_config=$(nginx -T 2>&1)
    grep -Eq "^[[:space:]]*root[[:space:]]+$public[[:space:]]*;" <<<"$nginx_config" ||
        fail "Nginx belum memakai root $public."
    [[ $(systemctl show "$api" --property=ExecStart --value) == *"$backend/web/server.py"* ]] ||
        fail "Layanan $api belum menunjuk ke $backend/web/server.py."
    /usr/bin/python3 -c 'from osgeo import gdal; import numpy'

    local -a files=(
        web
        data_processed/dem_utm48s_100m.tif
        data_processed/chirps_utm48s_100m.tif
        data_processed/soil_utm48s_100m.tif
        data_processed/kesesuaian_kopi_weighted_overlay.tif
        data_processed/indeks_kesesuaian_relatif.tif
        data_raw/admin/batas_kabupaten_lampung.shp
        data_raw/admin/batas_kabupaten_lampung.shx
        data_raw/admin/batas_kabupaten_lampung.dbf
        data_raw/admin/batas_kabupaten_lampung.prj
    )
    switched=0
    backup=
    candidate=$(mktemp -d "$releases/$revision.XXXXXXXX")
    trap rollback_on_failure EXIT
    repo_git archive "$revision" -- "${files[@]}" |
        tar --no-same-owner --no-same-permissions -xf - -C "$candidate"
    [[ -z $(find "$candidate" -type l -print -quit) ]] ||
        fail 'Arsip rilis berisi symbolic link yang tidak diharapkan.'

    mv "$candidate/web" "$candidate/site"
    mkdir "$candidate/web"
    mv "$candidate/site/server.py" "$candidate/web/server.py"
    sed -i 's/TCPServer(("", PORT)/TCPServer(("127.0.0.1", PORT)/' "$candidate/web/server.py"
    grep -Fq 'TCPServer(("127.0.0.1", PORT)' "$candidate/web/server.py" ||
        fail 'Tidak bisa mengatur API agar mendengarkan pada 127.0.0.1.'
    ln -sT "$state/.well-known" "$candidate/site/.well-known"
    chmod 755 "$candidate"

    if [[ -z $previous ]]; then
        backup=$(mktemp -d "$state/initial-backup.XXXXXXXX")
        if [[ -d $public/.well-known ]]; then
            cp -a "$public/.well-known/." "$state/.well-known/"
        fi
    fi

    switched=1
    activate_release "$candidate"
    if [[ -n $backup ]]; then
        mv "$backend" "$backup/backend"
        mv "$public" "$backup/site"
        ln -s "$state/current" "$backend"
        ln -s "$state/current/site" "$public"
    fi
    systemctl restart "$api"
    curl -fsS --retry 8 --retry-connrefused --retry-delay 1 --max-time 4 \
        'http://127.0.0.1:8085/api/identify?lat=-5.016&lon=104.083' |
        /usr/bin/python3 -c 'import json, sys; assert json.load(sys.stdin).get("valid") is True'
    check_public_page || fail 'Nginx belum menyajikan index.html dari rilis baru.'
    trap - EXIT
    rm -f "$state/rejected-commit"
    printf 'Deploy berhasil untuk commit %s. API raster 100 m terverifikasi.\n' "$revision"

    # Pertahankan rilis aktif dan satu rilis sebelumnya.
    local release
    for release in "$releases/"*; do
        if [[ ${release##*/} =~ ^[0-9a-f]{40}\.[a-zA-Z0-9]{8}$ &&
              -d $release && ! -L $release && $release != "$candidate" && $release != "$previous" ]]; then
            rm -rf -- "$release"
        fi
    done
}

install_sync() {
    local repo_url=${1:-$repo_https}
    [[ $repo_url == "$repo_https" || $repo_url == "$repo_ssh" ]] ||
        fail 'Gunakan URL HTTPS atau SSH repo slabkim/GIS_Kopi_Lampung.'

    install -d -m 755 -o ubuntu -g ubuntu "$repository"
    repo_git init --bare --quiet
    if ! repo_git ls-remote --exit-code "$repo_url" "$branch" >/dev/null; then
        fail 'VPS belum bisa membaca branch main di GitHub. Untuk repo private, gunakan Deploy Key baca saja.'
    fi
    repo_git config remote.origin.url "$repo_url"
    deploy

    if [[ $(realpath "$0") != /usr/local/sbin/kopi-webgis-deploy ]]; then
        install -m 755 "$0" /usr/local/sbin/kopi-webgis-deploy
    fi
    cat > /etc/systemd/system/kopi-webgis-sync.service <<'EOF'
[Unit]
Description=Deploy WebGIS Kopi Lampung dari GitHub
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/kopi-webgis-deploy sync automatic
EOF
    cat > /etc/systemd/system/kopi-webgis-sync.timer <<'EOF'
[Unit]
Description=Periksa pembaruan WebGIS Kopi Lampung di GitHub

[Timer]
OnCalendar=minutely
AccuracySec=5s

[Install]
WantedBy=timers.target
EOF
    systemctl daemon-reload
    systemctl enable --now kopi-webgis-sync.timer
}

[[ $EUID == 0 ]] || fail 'Jalankan skrip dengan sudo di VPS.'
install -d -m 755 "$state" "$releases" "$state/.well-known"
exec 9>/run/lock/kopi-webgis-deploy.lock
flock 9

case ${1:-} in
    install) install_sync "${2:-}" ;;
    sync) deploy "${2:-}" ;;
    *) fail 'Pemakaian: sudo bash deploy_vps.sh install [URL_REPO]' ;;
esac
