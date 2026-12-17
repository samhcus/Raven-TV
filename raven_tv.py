#!/usr/bin/env python3
"""Reversible, model-specific Fire TV maintenance. No server or credentials."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent
PROFILE = ROOT / 'profiles/toshiba-aftkmst12-fireos6.json'
PROTECTED = frozenset(('android', 'com.android.systemui', 'com.android.settings',
    'com.amazon.tv.settings', 'com.amazon.tv.launcher', 'com.amazon.device.software.ota',
    'com.amazon.device.software.ota.override', 'com.amazon.storm.lightning.tutorial',
    'com.amazon.fireinputdevices', 'com.amazon.firetv.remote', 'com.amazon.tv.input',
    'com.amazon.identity.auth.device.authorization', 'tv.dumbtv.home',
    'us.samhc.vikingsremote', 'org.xbmc.kodi'))


def load_profile():
    profile = json.loads(PROFILE.read_text(encoding='utf-8'))
    packages = profile['packages'] + [p for group in profile['optional'].values() for p in group]
    if len(packages) != len(set(packages)) or len(packages) > 40:
        raise ValueError('Invalid package profile')
    for package in packages:
        if not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+', package) or package in PROTECTED:
            raise ValueError('Unsafe package profile')
    return profile


class Device:
    def __init__(self, host, executable='adb'):
        address = ipaddress.IPv4Address(host)
        if not address.is_private or address.is_loopback or address.is_link_local or address.is_unspecified:
            raise ValueError('Use the TV private LAN IPv4 address')
        self.serial = str(address) + ':5555'
        self.executable = shutil.which(executable)
        if self.executable is None:
            raise ValueError('Install Android platform-tools and put adb on PATH')

    def run(self, *args):
        result = subprocess.run([self.executable, '-s', self.serial, *args],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise RuntimeError('ADB command failed. Check the TV connection and on-screen authorization.')
        return result.stdout.strip()

    def connect(self):
        subprocess.run([self.executable, 'connect', self.serial],
                       capture_output=True, text=True, timeout=30, check=True)
        if self.run('get-state') != 'device':
            raise RuntimeError('Authorize this computer on the TV before continuing')

    def inspect(self):
        model = self.run('shell', 'getprop', 'ro.product.model')
        sdk = int(self.run('shell', 'getprop', 'ro.build.version.sdk'))
        hardware = self.run('shell', 'getprop', 'ro.serialno')
        if not hardware or hardware.lower() == 'unknown':
            raise RuntimeError('The TV did not expose a usable device identity')
        identity = hashlib.sha256((model + ':' + str(sdk) + ':' + hardware).encode()).hexdigest()
        return {'model': model, 'sdk': sdk, 'identity': identity}

    def packages(self, disabled=False):
        args = ['shell', 'pm', 'list', 'packages', '-s']
        if disabled:
            args.append('-d')
        return {line[8:] for line in self.run(*args).splitlines() if line.startswith('package:')}

    def set_disabled(self, package, disabled):
        # Package must have passed the fixed profile validation before this call.
        self.run('shell', 'pm', 'disable-user' if disabled else 'enable', '--user', '0', package)
        if (package in self.packages(disabled=True)) != disabled:
            raise RuntimeError('The TV did not confirm the requested package state')


def supported(identity, profile):
    if identity['model'] != profile['model'] or identity['sdk'] != profile['sdk']:
        raise ValueError('This model has no verified debloat profile. Inspection is available; changes are blocked.')


def plan(device, profile, optional=()):
    installed, disabled = device.packages(), device.packages(disabled=True)
    chosen = list(profile['packages'])
    for group in optional:
        if group not in profile['optional']:
            raise ValueError('Unknown optional package group')
        chosen.extend(profile['optional'][group])
    return sorted(set(chosen) & installed - disabled)


def save_journal(path, journal):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.journal-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(journal, f, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        if os.name == 'posix':
            directory = os.open(path.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def apply(device, identity, profile, packages, path):
    supported(identity, profile)
    allowed = set(profile['packages']) | {p for ps in profile['optional'].values() for p in ps}
    if any(p not in allowed or p in PROTECTED for p in packages):
        raise ValueError('Package outside the verified profile')
    if path.exists():
        raise ValueError('Refusing to overwrite an existing recovery journal')
    journal = {'version': 1, 'profile': profile['id'], 'device': identity, 'changes': []}
    save_journal(path, journal)
    for package in packages:
        if package in device.packages(disabled=True):
            continue
        change = {'package': package, 'previously_enabled': True, 'state': 'pending'}
        journal['changes'].append(change)
        save_journal(path, journal)  # Persist intent before the TV mutation.
        device.set_disabled(package, True)
        change['state'] = 'applied'
        save_journal(path, journal)
    return journal


def restore(device, identity, profile, path, apply_changes=False):
    supported(identity, profile)
    with path.open('rb') as source:
        data = source.read(65_537)
    if len(data) > 65_536:
        raise ValueError('Recovery journal is too large')
    journal = json.loads(data.decode('utf-8'))
    if journal.get('version') != 1 or journal.get('profile') != profile['id'] or journal.get('device') != identity:
        raise ValueError('Recovery journal does not match this TV and profile')
    allowed = set(profile['packages']) | {p for ps in profile['optional'].values() for p in ps}
    changes = journal.get('changes')
    if not isinstance(changes, list) or len(changes) > len(allowed):
        raise ValueError('Invalid recovery journal')
    seen = set()
    for change in changes:
        if (not isinstance(change, dict) or change.get('package') not in allowed
                or change['package'] in PROTECTED or change.get('previously_enabled') is not True
                or change.get('state') not in ('pending', 'applied', 'restored')):
            raise ValueError('Recovery journal contains an unsupported change')
        if change['package'] in seen:
            raise ValueError('Duplicate package in recovery journal')
        seen.add(change['package'])
    disabled = device.packages(disabled=True)
    targets = [c for c in changes if c['package'] in disabled and c['state'] != 'restored']
    if apply_changes:
        for change in reversed(targets):
            device.set_disabled(change['package'], False)
            change['state'] = 'restored'
            save_journal(path, journal)
    return [c['package'] for c in targets]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('inspect', 'debloat', 'restore'))
    parser.add_argument('--host', required=True, help='TV private IPv4 address')
    parser.add_argument('--apply', action='store_true', help='Execute the reviewed package changes')
    parser.add_argument('--without-alexa', action='store_true', help='Also disable the tested Alexa extras')
    parser.add_argument('--journal', type=Path, help='Recovery journal path')
    args = parser.parse_args()
    profile = load_profile()
    device = Device(args.host)
    device.connect()
    identity = device.inspect()
    if args.action == 'inspect':
        result = {'model': identity['model'], 'sdk': identity['sdk'],
                  'supported': identity['model'] == profile['model'] and identity['sdk'] == profile['sdk'],
                  'disabled_system_packages': sorted(device.packages(disabled=True))}
        print(json.dumps(result, indent=2))
        return
    supported(identity, profile)
    if args.action == 'restore':
        if args.journal is None:
            raise ValueError('Restore requires the original --journal')
        targets = restore(device, identity, profile, args.journal, args.apply)
    else:
        targets = plan(device, profile, ('alexa',) if args.without_alexa else ())
        if args.apply:
            path = args.journal or Path('.raven-tv') / ('recovery-' + uuid.uuid4().hex + '.json')
            print('Recovery journal:', path)
            apply(device, identity, profile, targets, path)
    print(('Changed' if args.apply else 'Preview') + ':')
    for package in targets:
        print(' ', package)
    if not args.apply:
        print('No package changes. Add --apply only after reviewing this list.')
    print('ADB debugging was left unchanged.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        print('Raven-TV:', str(error), file=sys.stderr)
        sys.exit(1)
