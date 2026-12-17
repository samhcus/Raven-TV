<img src="raven.svg" alt="Raven" width="64">

# Raven-TV

A lean Fire TV setup with a clean home screen, Kodi channel guide, free AirPlay
and a local phone remote. Open-source tools, explicit changes and a way back.

Raven-TV owns setup and device profiles. [Raven Remote](https://github.com/samhcus/vikings-remote)
owns the TV companion and iPhone controls. Neither needs a VPS for remote
control, AirPlay or the channel guide. Optional Stremio hosting is separate.

## What works today

- A reversible maintenance CLI. It previews changes by default, checks the
  exact model and Android SDK, and journals each package change before applying it.
- A profile for the tested Toshiba **AFTKMST12**, Fire OS 6 / Android SDK 25.
  Other TVs can be inspected, but package changes are blocked.
- A small [Kodi guide addon](kodi/README.md) with curated country groups,
  bounded metadata refresh and cached data when sources fail.
- The separate Raven Remote companion provides PIN pairing, power, navigation,
  playback, typing and utilities on the home LAN.

An app that discovers TVs and guides users through setup is planned. This
repository currently provides a CLI, not a one-click universal debloater.

## Inspect and preview

Use Python 3.9+ and Google's [Android platform-tools](https://developer.android.com/tools/releases/platform-tools).
Enable ADB Debugging on your TV, keep it on the same home network, and accept
its on-screen computer authorization. Replace the example address below.

```sh
python3 raven_tv.py inspect --host 192.168.1.50
python3 raven_tv.py debloat --host 192.168.1.50
```

Review the package list. To apply it:

```sh
python3 raven_tv.py debloat --host 192.168.1.50 --apply
```

The command prints a private recovery journal path. Keep it. Packages are
disabled for the TV's owner user; factory APKs and app data are preserved.
Packages that were already disabled are not added to the recovery changes.

Alexa extras stay enabled unless you explicitly add `--without-alexa`.
Settings, updates, networking, HDMI/tuner components, the native remote/PIN
service, Kodi and the launcher are excluded. ADB settings are never changed.

## Restore

```sh
python3 raven_tv.py restore --host 192.168.1.50 --journal .raven-tv/recovery-YOUR-ID.json
python3 raven_tv.py restore --host 192.168.1.50 --journal .raven-tv/recovery-YOUR-ID.json --apply
```

The journal must match the same TV and profile. Restore previews first and
reenables only packages changed by that journal. It does not erase app data,
reset accounts or overwrite backgrounds.

## Build the rest of the setup

1. Install [dumbtv home](https://github.com/humblemuzzu/dumbtv/tree/main/launcher)
   and follow its Fire OS Keeper/usage-access instructions. Verify the physical
   Home button after reboot. The [reference layout](config/home.example.conf)
   lists the matching visual choices and app names. Apply those choices through
   Home Options and preserve existing background settings.
2. Install and pair [Raven Remote](https://github.com/samhcus/vikings-remote).
   Add its local address to your iPhone Home Screen from Safari's Share menu.
   The [compact 0.4 preview](https://github.com/samhcus/vikings-remote/releases/tag/v0.4.0-rc.1)
   adds Settings and editable control groups.
   For gallery backgrounds, enable **Allow photo backgrounds** in the companion's
   TV settings, then use **More → Background** on the phone.
3. Install [Kodi](https://kodi.tv/download/android/) and its official IPTV
   Simple client. Follow the [guide setup](kodi/README.md), and call its Home
   tile **Kodi**.
4. For free AirPlay, use the open-source
   [Android AirPlay Server](https://github.com/jqssun/android-airplay-server).
   Verify picture, audio and startup on your particular TV.
5. Optional apps include [Stremio](https://www.stremio.com/),
   [SmartTube](https://github.com/yuliskov/SmartTube) and
   [LocalSend](https://localsend.org/). Get APKs from their official release
   sources and verify signatures/checksums before installation.

Third-party software keeps its own license. Optional proprietary casting
receivers are not part of this open-source distribution. No copyrighted
wallpaper/video collection, media files, provider accounts, playback credentials
or personal VPS configuration is bundled.

## Verification and boundaries

The original Toshiba setup has owner-confirmed AirPlay, photo backgrounds and
Kodi picture/audio, plus a bounded restart test. The public CLI has unit tests
and passed read-only inspect/preview on the original Toshiba. It has not been
used as a fresh end-to-end installer on another TV.
The currently published remote release and its verification record remain in
the controller repository. Public streams can change, stop or be restricted.
This toolkit is not a cable subscription or a license to every title.

```sh
python3 -m unittest discover -s tests -v
```

## Next

Build a guided app on the same inspect → preview → apply → verify → restore
engine. Each additional model needs its own tested profile. Pairing remains
local and requires the TV's authorization; no cloud relay or permanent ADB
control service is planned.
