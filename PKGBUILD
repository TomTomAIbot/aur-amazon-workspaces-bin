# Maintainer: Snoopey <thomas dot h dot f dot wright at gmail dot com>
# Contributor: janek
# Repacks Amazon's signed Ubuntu 24.04 apt build; vendored libs that clash with Arch are dropped.
pkgname=amazon-workspaces-bin
pkgver=2026.1.5766
_debrel=1
pkgrel=1
pkgdesc='Amazon WorkSpaces client'
arch=('x86_64')
url='https://clients.amazonworkspaces.com/'
license=('LicenseRef-Amazon-WorkSpaces-Client')
depends=(
  'gtk3' 'gtk4' 'webkit2gtk-4.1' 'glib2' 'dconf' 'pango' 'gdk-pixbuf2' 'librsvg'
  'libtiff' 'harfbuzz-icu' 'fontconfig' 'libsoup3' 'json-glib' 'libproxy'
  'gstreamer' 'gst-plugins-base-libs' 'gst-plugins-bad-libs'
  'icu' 'openssl' 'nss' 'libva' 'libvdpau' 'libpulse' 'alsa-lib'
  'libfido2' 'pcsclite' 'desktop-file-utils' 'hicolor-icon-theme'
)
optdepends=(
  'opensc: smart card sign-in'
  'sssd: smart card sign-in'
)
options=('!strip' '!debug')
_deb="workspacesclient_${pkgver}-${_debrel}_amd64.ubuntu2404.deb"
source=("${_deb}::https://d3nt0h4h6pmmc4.cloudfront.net/ubuntu/dists/noble/main/binary-amd64/${_deb}"
        'workspacesclient-wrapper')
_debsha256=fe6c460136661eca39d4681ce3c02aec16c84163c306cf3e67ca23df42e89da1
sha256sums=("${_debsha256}"
            'b1077ca22274cf1ba247f399f21794a7b24add78f8b33d72ffd35311de3a4896')
noextract=("${_deb}")

prepare() {
  rm -rf deb && mkdir deb
  bsdtar -xOf "${_deb}" 'data.tar.*' | bsdtar -xf - -C deb
  local lib=deb/usr/lib/x86_64-linux-gnu/workspacesclient

  # Ubuntu sonames (libselinux.so.1, libxml2.so.2, libicuuc.so.74, libjbig, libLerc)
  # and symbol-version clashes with system GStreamer: use Arch's copies instead.
  local drop
  for drop in \
      libglib-2.0.so.0 libgio-2.0.so.0 libgobject-2.0.so.0 libgmodule-2.0.so.0 \
      libgthread-2.0.so.0 libpcre2-8.so.0 libgtk-4.so.1 \
      libpango-1.0.so.0 libpangocairo-1.0.so.0 libpangoft2-1.0.so.0 libpangoxft-1.0.so.0 \
      libgdk_pixbuf-2.0.so.0 librsvg-2.so.2 libtiff.so.6 libharfbuzz-icu.so.0 \
      libfontconfig.so.1 libsoup-3.0.so.0 libjson-glib-1.0.so.0 libproxy.so.1 libpxbackend-1.0.so \
      'libgst*.so*'; do
    rm -f "$lib"/$drop
  done

  # Mirror the Debian postinst.
  ln -sf /usr/lib/gio/modules/libdconfsettings.so "$lib/gio/modules/libdconfsettings.so"
  sed -i 's/workspacesclientdcv/workspacesclient/g' \
    deb/usr/share/workspacesclient/extensions/com.amazon.dcv.webrtc.extension.manifest.json 2>/dev/null || true
  glib-compile-schemas deb/usr/share/workspacesclient/schemas
  # As in the postinst: list loaders explicitly (gdk-pixbuf 2.44 ignores GDK_PIXBUF_MODULEDIR
  # here) and expose bundled libs such as libjpeg.so.62 so every loader registers.
  local pixbuf="$lib/gdk-pixbuf-2.0/2.10.0"
  LD_LIBRARY_PATH="$lib" gdk-pixbuf-query-loaders "$pixbuf"/loaders/*.so \
    | sed "s|${srcdir}/deb||" > "$pixbuf/loaders.cache"

  sed -i 's/^Exec=workspacesclient/Exec=workspacesclient-wrapper/' \
    deb/usr/share/applications/com.amazon.workspacesclient.desktop
}

package() {
  # Upstream ships cef/chrome-sandbox setuid root; extraction drops that on purpose.
  # Arch permits unprivileged user namespaces, which CEF uses for its sandbox instead.
  cp -a deb/usr "$pkgdir/"
  install -Dm755 workspacesclient-wrapper "$pkgdir/usr/bin/workspacesclient-wrapper"
  install -Dm644 deb/usr/share/doc/workspacesclient/copyright \
    "$pkgdir/usr/share/licenses/$pkgname/copyright"
}
