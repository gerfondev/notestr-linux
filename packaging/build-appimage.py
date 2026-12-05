#!/usr/bin/env python3
"""Build on Ubuntu 24.04 amd64 using an installed project venv and official runtime."""
import hashlib
import re
import csv
import base64
import ast
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if platform.machine() != 'x86_64' or sys.version_info[:2] != (3, 12):
    raise SystemExit('Build requires Linux amd64 and Python 3.12 (Ubuntu 24.04).')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('runtime', type=Path)
parser.add_argument('--native-debs', type=Path,
                    help='Directory of trusted Ubuntu updates downloaded with apt-get download')
parser.add_argument('--webkit-install', type=Path, required=True,
                    help='Reviewed WebKitGTK 2.54.4 DESTDIR built with build-webkit.py')
parser.add_argument('--webkit-runtime-root', type=Path, required=True, help='Reviewed Ubuntu build root for additional ELF dependencies')
parser.add_argument('--dependency-python', type=Path,
                    default=ROOT / '.venv/bin/python',
                    help='Python environment containing the pinned runtime dependencies')
args = parser.parse_args()
runtime = args.runtime.resolve()
header = runtime.read_bytes()[:20]
if header[:4] != b'\x7fELF' or header[8:11] != b'AI\x02' or header[18:20] != b'>\x00':
    raise SystemExit('Expected an official type-2 amd64 AppImage runtime.')
version = next(ast.literal_eval(node.value) for node in ast.parse(
    (ROOT / 'src/nostr_notes/__init__.py').read_text()).body
    if isinstance(node, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id == '__version__' for target in node.targets))
out = ROOT / 'dist'
out.mkdir(exist_ok=True)
image = out / f'Notestr-{version}-x86_64.AppImage'
# Never reuse a venv's launchers, editable paths, caches, or local configuration.
ignore = shutil.ignore_patterns('__pycache__', '*.pyc', '*.pth', 'direct_url.json',
                                '__editable__*', 'pip', 'pip-*', 'pytest', '_pytest',
                                'pytest-*', 'nostr_private_notes*', 'test', 'tests', 'SelfTest')
with tempfile.TemporaryDirectory(prefix='notestr-appimage-') as work:
    app = Path(work) / 'Notestr.AppDir'
    copied_system_paths = set()
    def copy(source, target=None):
        source = Path(source)
        dest = app / (target or str(source).lstrip('/'))
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, dest, dirs_exist_ok=True, ignore=ignore)
        else:
            shutil.copy2(source, dest)
        if str(source).startswith(('/usr/', '/lib/')):
            if source.is_dir():
                for item in source.rglob('*'):
                    if item.is_file() and (dest / item.relative_to(source)).exists():
                        copied_system_paths.add(str(item))
            else:
                copied_system_paths.add(str(source))
        return dest
    copy('/usr/bin/python3.12', 'usr/bin/python3')
    copy('/usr/lib/python3.12')
    site = 'usr/lib/python3.12/site-packages'
    for name in ('gi', 'cairo'):
        source = Path('/usr/lib/python3/dist-packages') / name
        if not source.exists():
            source = Path('/runtime/usr/lib/python3.12/site-packages') / name
        if source.exists():
            copy(source, f'{site}/{name}')
    # Resolve runtime requirements through the build venv, including packages
    # inherited from --system-site-packages (Markdown, Pillow, cryptography…).
    dependency_script = """
import importlib.metadata as md, json, tomllib
from packaging.requirements import Requirement
from pathlib import Path
pending = tomllib.loads(Path('pyproject.toml').read_text())['project']['dependencies']
seen, files = set(), []
while pending:
    req = Requirement(pending.pop())
    if req.marker and not req.marker.evaluate({'extra': ''}):
        continue
    dist = md.distribution(req.name)
    name = dist.metadata['Name'].lower()
    if name in seen:
        continue
    seen.add(name)
    pending.extend(dist.requires or [])
    if not dist.files:
        for name in (dist.read_text('top_level.txt') or '').splitlines():
            source = Path(dist.locate_file(name))
            if not source.exists():
                source = source.with_suffix('.py')
            if source.exists():
                files.append([str(source), source.name])
        metadata = Path(dist._path)
        files.append([str(metadata), metadata.name])
    for file in dist.files or []:
        source = Path(dist.locate_file(file))
        if '..' not in file.parts and not str(file).endswith(('.pyc', '.pth', 'direct_url.json')):
            files.append([str(source), str(file)])
print(json.dumps(files))
"""
    files = json.loads(subprocess.check_output(
        [str(args.dependency_python.absolute()), '-c', dependency_script], cwd=ROOT, text=True))
    for source, relative in files:
        if (Path(source).exists() and not relative.endswith('.pyc')
                and not {'__pycache__', 'tests', 'test', 'SelfTest'}.intersection(Path(relative).parts)):
            copy(source, f'{site}/{relative}')
    # Keep package submodules that are missing from some wheel RECORD manifests.
    # websockets.asyncio is used by relay.py and must be present in the AppImage.
    websockets_package = Path(subprocess.check_output(
        [str(args.dependency_python.absolute()), '-c',
         'import pathlib, websockets; print(pathlib.Path(websockets.__file__).parent)'],
        cwd=ROOT, text=True).strip())
    copy(websockets_package, f'{site}/websockets')
    # Omit private-key-shaped upstream documentation examples from distribution metadata.
    # This does not alter package code, dependency headers or separate licence files.
    for metadata in (app / site).glob('*.dist-info/METADATA'):
        original = metadata.read_text()
        cleaned = re.sub(r'nsec1[023456789acdefghjklmnpqrstuvwxyz]{58}',
                         '[upstream documentation example omitted]', original)
        if cleaned != original:
            metadata.write_text(cleaned)
            record = metadata.with_name('RECORD')
            if record.exists():
                with record.open(newline='') as stream:
                    rows = list(csv.reader(stream))
                digest = base64.urlsafe_b64encode(hashlib.sha256(metadata.read_bytes()).digest()).decode().rstrip('=')
                for row in rows:
                    if row[0] == str(metadata.relative_to(app / site)):
                        row[1:] = ['sha256=' + digest, str(metadata.stat().st_size)]
                with record.open('w', newline='') as stream:
                    csv.writer(stream).writerows(rows)
    copy(ROOT / 'src/nostr_notes', f'{site}/nostr_notes')
    lib = Path('/usr/lib/x86_64-linux-gnu')
    typelibs = ('Adw-1', 'Gtk-4.0', 'Gdk-4.0', 'Gsk-4.0', 'GLib-2.0',
                'GObject-2.0', 'Gio-2.0', 'GModule-2.0', 'Graphene-1.0',
                'Pango-1.0', 'PangoCairo-1.0', 'GdkPixbuf-2.0', 'cairo-1.0',
                'HarfBuzz-0.0', 'freetype2-2.0', 'WebKit-6.0', 'JavaScriptCore-6.0', 'Soup-3.0')
    for name in typelibs:
        copy(lib / 'girepository-1.0' / (name + '.typelib'))
    for name in ('webkitgtk-6.0', 'gio/modules', 'gdk-pixbuf-2.0'):
        copy(lib / name)
    schemas = app / 'usr/share/glib-2.0/schemas'
    for schema in Path('/usr/share/glib-2.0/schemas').glob('org.gtk.gtk4.*.gschema.xml'):
        copy(schema)
    subprocess.run(['glib-compile-schemas', str(schemas)], check=True)
    copy('/usr/share/icons/hicolor/index.theme')
    for name in ('icons/Adwaita', 'fonts/truetype/dejavu'):
        copy(Path('/usr/share') / name)
    # Libraries loaded via GI or dlopen are not visible in Python's ldd output.
    roots = ['libgtk-4.so.1', 'libadwaita-1.so.0', 'libwebkitgtk-6.0.so.4',
             'libgirepository-1.0.so.1', 'libgobject-2.0.so.0', 'libgio-2.0.so.0',
             'libpango-1.0.so.0', 'libpangocairo-1.0.so.0', 'libpangoft2-1.0.so.0',
             'libcairo.so.2', 'librsvg-2.so.2',
             'libsecret-1.so.0', 'libgdk_pixbuf-2.0.so.0', 'libgthread-2.0.so.0']
    for name in roots:
        copy(lib / name)
    # Extract verified distribution packages locally, without changing the host.
    native_updates = {}
    overlay = Path(work) / 'native-updates'
    if args.native_debs:
        debs = sorted(args.native_debs.glob('*.deb'))
        if not debs:
            raise SystemExit('No native update packages found.')
        for deb in debs:
            package, version, architecture = subprocess.check_output(
                ['dpkg-deb', '-f', str(deb), 'Package', 'Version', 'Architecture'],
                text=True).splitlines()
            package, version, architecture = (value.split(': ', 1)[1]
                                              for value in (package, version, architecture))
            if architecture not in ('amd64', 'all'):
                raise SystemExit('Native update architecture must be amd64 or all.')
            subprocess.run(['dpkg-deb', '-x', str(deb), str(overlay)], check=True)
            native_updates[package] = version
    # Keep glibc and the graphics driver stack supplied by the destination OS.
    excluded = re.compile(r'^(ld-linux|lib(c|m|pthread|dl|rt|resolv|nss_[^.]+)\.so)')
    pending = [p for p in app.rglob('*') if p.is_file() and ('.so' in p.name or p.parent.name in ('bin', 'webkitgtk-6.0'))]
    seen = set()
    while pending:
        binary = pending.pop()
        if binary in seen:
            continue
        seen.add(binary)
        result = subprocess.run(['ldd', str(binary)], capture_output=True, text=True)
        for dep in re.findall(r'=> (/\S+)', result.stdout):
            source = Path(dep)
            if excluded.match(source.name):
                continue
            dest = app / 'usr/lib/x86_64-linux-gnu' / source.name
            if not dest.exists():
                pending.append(copy(source, str(dest.relative_to(app))))
    # Include distribution copyright notices for redistributed native libraries.
    copyrights = app / 'usr/share/doc/bundled-copyright'
    copyrights.mkdir(parents=True)
    packages = set()
    paths = copied_system_paths | {p.removeprefix('/usr') for p in copied_system_paths if p.startswith('/usr/lib/')}
    paths |= {'/usr' + p for p in copied_system_paths if p.startswith('/lib/')}
    for listing in Path('/var/lib/dpkg/info').glob('*.list'):
        if paths.intersection(listing.read_text().splitlines()):
            packages.add(listing.name.removesuffix('.list').split(':')[0])
    for package in sorted(packages):
        notice = overlay / 'usr/share/doc' / package / 'copyright'
        if not notice.is_file():
            notice = Path('/usr/share/doc') / package / 'copyright'
        if not notice.is_file():
            raise SystemExit(f'Missing copyright notice for {package}')
        shutil.copyfile(notice, copyrights / (package + '.copyright'))
    # Replace only files already selected for the application, not entire debs.
    for item in overlay.rglob('*'):
        relative = item.relative_to(overlay)
        if relative.parts[0] == 'lib':
            relative = Path('usr') / relative
        target = app / relative
        if item.is_file() and target.is_file():
            shutil.copy2(item, target)
    if native_updates.keys() - packages:
        raise SystemExit('Update packages not bundled: ' + ', '.join(sorted(native_updates.keys() - packages)))
    versions = {}
    for package in sorted(packages):
        installed = subprocess.check_output(
            ['dpkg-query', '-W', '-f=${binary:Package} ${Version}\n', package], text=True)
        candidates = dict(line.split() for line in installed.splitlines())
        versions[package] = native_updates.get(package) or candidates.get(
            package + ':amd64', candidates.get(package))
        if not versions[package]:
            raise SystemExit(f'Cannot determine native version: {package}')
    (copyrights.parent / 'native-versions.json').write_text(
        json.dumps(versions, indent=2, sort_keys=True) + '\n')
    # Source-built security replacement; distribution versions above describe the baseline.
    subprocess.run([sys.executable, str(ROOT / 'packaging/overlay-webkit.py'),
                    str(app), str(args.webkit_install)], check=True)
    subprocess.run([sys.executable, str(ROOT / 'packaging/bundle-webkit-deps.py'),
                    str(app), str(args.webkit_runtime_root)], check=True)
    # Validate the final replacement against the libraries actually distributed.
    runtime_env = dict(os.environ, LD_LIBRARY_PATH=str(app / 'usr/lib/x86_64-linux-gnu'))
    for binary in app.rglob('*'):
        if not binary.is_file():
            continue
        with binary.open('rb') as stream:
            if stream.read(4) != b'\x7fELF':
                continue
        resolved = subprocess.run(['ldd', str(binary)], capture_output=True,
                                  text=True, env=runtime_env)
        if 'not found' in resolved.stdout + resolved.stderr:
            raise SystemExit(f'Unresolved runtime dependency: {binary.relative_to(app)}')
    copy(ROOT / 'packaging/AppRun', 'AppRun').chmod(0o755)
    copy(ROOT / 'packaging/fr.decentralia.NostrNotes.desktop', 'fr.decentralia.NostrNotes.desktop')
    icon = ROOT / 'src/nostr_notes/assets/fr.decentralia.NostrNotes.png'
    copy(icon, 'fr.decentralia.NostrNotes.png')
    copy(icon, '.DirIcon')
    payload = Path(work) / 'payload.squashfs'
    subprocess.run(['mksquashfs', str(app), str(payload), '-noappend', '-comp', 'zstd',
                    '-all-root', '-no-xattrs', '-processors', '2', '-quiet'], check=True)
    with image.open('wb') as target:
        target.write(runtime.read_bytes())
        with payload.open('rb') as source:
            shutil.copyfileobj(source, target)
    image.chmod(0o755)
checksum = hashlib.sha256(image.read_bytes()).hexdigest()
image.with_suffix('.AppImage.sha256').write_text(f'{checksum}  {image.name}\n')
print(f'Created dist/{image.name}')
