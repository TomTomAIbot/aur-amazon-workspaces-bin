#!/usr/bin/env python3
"""Resolve the newest signed WorkSpaces client from Amazon's Ubuntu 24.04 apt repository."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

REPO = 'https://d3nt0h4h6pmmc4.cloudfront.net/ubuntu'
SUITE = 'noble'
KEY = Path(__file__).resolve().parent.parent / 'amazon-workspaces-key.asc'
# Amazon WorkSpaces Master Key, as published with Amazon's Linux client install guide.
PRIMARY_FPR = 'A6BF651A1797E7C4A825CA2FBEB35010ADB332E7'
# Hash of the upstream copyright file; a change stops automation for manual review.
LICENSE_SHA256 = '27de3037ec87553cefdcd8fb90a4e1320fd2eb70150ad9376a9cdc1bd01d06cb'
FIELDS = {
    'pkgver': r'\d+\.\d+\.\d+',
    '_debrel': r'\d+',
    'pkgrel': r'\d+',
    '_debsha256': r'[a-f0-9]{64}',
}


def fetch(url):
    return urllib.request.urlopen(url, timeout=120)


def metadata(recipe):
    values = {}
    for key, pattern in FIELDS.items():
        matches = re.findall(rf'^{key}=({pattern})$', recipe, re.M)
        if len(matches) != 1:
            raise ValueError(f'Invalid or duplicate {key}')
        values[key] = matches[0]
    return values


def version_key(pkgver, debrel):
    return tuple(map(int, pkgver.split('.'))) + (int(debrel),)


def verified_release(signed):
    """Return the cleartext of InRelease only if the pinned Amazon key signed it."""
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, GNUPGHOME=home)
        subprocess.run(['gpg', '--batch', '--quiet', '--import', str(KEY)], env=env, check=True)
        result = subprocess.run(['gpg', '--batch', '--status-fd', '2', '--decrypt'], input=signed,
                                env=env, capture_output=True, check=True)
    status = result.stderr.decode()
    sigs = re.findall(r'^\[GNUPG:\] VALIDSIG \S+ \S+ \S+ \S+ \S+ \S+ \S+ \S+ \S+ ([0-9A-F]{40})$', status, re.M)
    if sigs != [PRIMARY_FPR] or '[GNUPG:] GOODSIG ' not in status:
        raise ValueError('InRelease is not signed by the pinned Amazon WorkSpaces key')
    return result.stdout.decode()


def packages_entry(release, packages):
    if not re.search(rf'^Codename: {SUITE}$', release, re.M):
        raise ValueError('Unexpected repository suite')
    wanted = re.findall(r'^ ([a-f0-9]{64}) +\d+ main/binary-amd64/Packages$', release, re.M)
    if len(wanted) != 1 or hashlib.sha256(packages).hexdigest() != wanted[0]:
        raise ValueError('Packages index does not match signed InRelease')
    best = None
    for stanza in packages.decode().split('\n\n'):
        fields = dict(re.findall(r'^([A-Za-z0-9-]+): (.*)$', stanza, re.M))
        if fields.get('Package') != 'workspacesclient':
            continue
        match = re.fullmatch(r'(\d+\.\d+\.\d+)-(\d+)', fields.get('Version', ''))
        if not match or fields.get('Architecture') != 'amd64':
            raise ValueError('Unexpected workspacesclient entry')
        filename = f'dists/{SUITE}/main/binary-amd64/workspacesclient_{match[0]}_amd64.ubuntu2404.deb'
        if fields.get('Filename') != filename or not re.fullmatch(FIELDS['_debsha256'], fields.get('SHA256', '')):
            raise ValueError('Unexpected deb location or checksum; manual review required')
        entry = dict(pkgver=match[1], _debrel=match[2], _debsha256=fields['SHA256'], filename=filename)
        if best is None or version_key(match[1], match[2]) > version_key(best['pkgver'], best['_debrel']):
            best = entry
    if best is None:
        raise ValueError('workspacesclient missing from Packages index')
    return best


def download(url, path):
    digest = hashlib.sha256()
    with fetch(url) as response, path.open('wb') as output:
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
            output.write(chunk)
    return digest.hexdigest()


def check_deb(path, entry):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['dpkg-deb', '-e', str(path), tmp], check=True)
        control = (Path(tmp) / 'control').read_text()
        subprocess.run(['dpkg-deb', '--fsys-tarfile', str(path)], stdout=open(Path(tmp) / 'data.tar', 'wb'), check=True)
        subprocess.run(['tar', '-xf', 'data.tar', './usr/share/doc/workspacesclient/copyright'], cwd=tmp, check=True)
        copyright_hash = hashlib.sha256((Path(tmp) / 'usr/share/doc/workspacesclient/copyright').read_bytes()).hexdigest()
    version = f"{entry['pkgver']}-{entry['_debrel']}"
    for field, expected in [('Package', 'workspacesclient'), ('Version', version), ('Architecture', 'amd64')]:
        if re.findall(rf'^{field}: (.+)$', control, re.M) != [expected]:
            raise ValueError(f'Unexpected deb {field}')
    return copyright_hash


def update_recipe(current, values):
    old = metadata(current)
    before = version_key(old['pkgver'], old['_debrel'])
    after = version_key(values['pkgver'], values['_debrel'])
    if after < before:
        raise ValueError('Refusing a downgrade')
    if after == before:
        values['pkgrel'] = old['pkgrel']
        if values != old:
            raise ValueError('Release deb changed without a version bump')
    for key, value in values.items():
        if key not in FIELDS or not re.fullmatch(FIELDS[key], value):
            raise ValueError(f'Invalid metadata {key}')
        current = re.sub(rf'^{key}={FIELDS[key]}$', lambda _: key + '=' + value, current, flags=re.M)
    metadata(current)
    return current


def self_test():
    current = Path('PKGBUILD').read_text()
    old = metadata(current)
    future = dict(old, pkgver='9999.0.1', _debrel='1', pkgrel='1')
    assert metadata(update_recipe(current, future))['pkgver'] == '9999.0.1'
    assert update_recipe(current, dict(old)) == current
    for bad in [dict(old, pkgver='0.0.1'), dict(old, _debsha256='0' * 64),
                dict(future, pkgver='$(id)'), dict(future, _debsha256='bad')]:
        try:
            update_recipe(current, bad)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted invalid release metadata')
    sha = 'a' * 64
    deb = 'dists/noble/main/binary-amd64/workspacesclient_{}_amd64.ubuntu2404.deb'
    packages = '\n\n'.join(
        f'Package: workspacesclient\nVersion: {v}\nArchitecture: amd64\nFilename: {deb.format(v)}\nSHA256: {sha}'
        for v in ['2026.1.5766-1', '2026.10.1-2', '2026.2.1-1']).encode()
    release = f'Codename: noble\nSHA256:\n {hashlib.sha256(packages).hexdigest()} 9 main/binary-amd64/Packages\n'
    assert packages_entry(release, packages)['pkgver'] == '2026.10.1'
    for bad_release, bad_packages in [(release, packages + b'\n'), (release.replace('noble', 'jammy'), packages),
                                      (release, packages.replace(b'binary-amd64/work', b'../evil/work'))]:
        try:
            packages_entry(bad_release, bad_packages)
        except ValueError:
            pass
        else:
            raise AssertionError('Accepted unsafe repository metadata')
    print('PASS version ordering, signed-index hash, deb location, downgrade and same-version mutation checks')


def main():
    if sys.argv[1:] == ['--self-test']:
        return self_test()
    with fetch(f'{REPO}/dists/{SUITE}/InRelease') as response:
        release = verified_release(response.read())
    with fetch(f'{REPO}/dists/{SUITE}/main/binary-amd64/Packages') as response:
        entry = packages_entry(release, response.read())
    path = Path('PKGBUILD')
    current = path.read_text()
    old = metadata(current)
    values = dict(pkgver=entry['pkgver'], _debrel=entry['_debrel'], pkgrel='1', _debsha256=entry['_debsha256'])
    if version_key(values['pkgver'], values['_debrel']) == version_key(old['pkgver'], old['_debrel']):
        update_recipe(current, values)  # Rejects a replaced deb without a version bump.
        print(f"Signed apt repository: {entry['pkgver']}-{entry['_debrel']}; recipe already current")
        return
    update_recipe(current, values)  # Reject downgrades before downloading.
    with tempfile.TemporaryDirectory() as tmp:
        deb = Path(tmp) / 'workspacesclient.deb'
        if download(f"{REPO}/{entry['filename']}", deb) != entry['_debsha256']:
            raise ValueError('Downloaded deb does not match signed Packages index')
        if check_deb(deb, entry) != LICENSE_SHA256:
            raise ValueError('Upstream copyright file changed; manual review required')
    path.write_text(update_recipe(current, values))
    Path('.SRCINFO').write_bytes(subprocess.check_output(['makepkg', '--printsrcinfo']))
    print(f"Verified signed release {entry['pkgver']}-{entry['_debrel']}; build must pass before publication")


if __name__ == '__main__':
    main()
