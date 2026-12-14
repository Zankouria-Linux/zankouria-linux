iso_name="aion-linux"
iso_label="AION_0_1"
iso_publisher="AION Linux Project"
iso_application="AION Linux 0.1 Live"
iso_version="0.1.0"
install_dir="aion"
buildmodes=('iso')
bootmodes=('uefi.grub' 'uefi.systemd-boot' 'bios.syslinux.mbr' 'bios.syslinux.eltorito')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M')
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--auto-threads=logical' '--long' '-19')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/etc/gshadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/root/customize_airootfs.sh"]="0:0:700"
)
