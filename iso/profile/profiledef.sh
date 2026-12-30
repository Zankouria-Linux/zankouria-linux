iso_name="zankouria-linux"
iso_label="ZANKOURIA_0_1"
iso_publisher="Zankouria Linux Project"
iso_application="Zankouria Linux 0.1 Live"
iso_version="0.1.0"
install_dir="zankouria"
buildmodes=('iso')
# El orden es deliberado: mkarchiso 92-1 compone los argumentos de xorriso
# recorriendo este array; BIOS debe definirse antes de -eltorito-alt-boot
# para generar la entrada El Torito UEFI.
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M')
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--auto-threads=logical' '--long' '-19')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/root/customize_airootfs.sh"]="0:0:700"
  ["/usr/local/bin/zankouria-install-calamares"]="0:0:755"
  ["/usr/local/bin/zankouria-archinstall"]="0:0:755"
  ["/usr/local/bin/zankouria-sanitize-installed-pacman"]="0:0:755"
  ["/usr/local/bin/zankouria-diagnose-bluetooth"]="0:0:755"
  ["/etc/skel/Desktop/zankouria-install-calamares.desktop"]="0:0:755"
  ["/etc/skel/Desktop/zankouria-archinstall.desktop"]="0:0:755"
)
