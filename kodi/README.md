# Optional live TV guide

This is separate from the phone remote. Kodi and its official IPTV Simple
client play live streams directly on the TV. The small `service.raven.channels`
Python addon refreshes a focused playlist and programme guide while Kodi runs.
It adds no VPS service and does not run when Kodi is closed.

The checked-in profile lists channel IDs and programme-guide mappings, not
stream URLs. Generated files belong only in Kodi's addon data directory.
The default profile curates 46 channels across the US, India/Bollywood,
Malaysia and Singapore. This is a focused selection, not a full-country dump.
The earlier 41-channel TV setup passed a restart check; the owner confirmed
picture/audio through Kodi. The international profile is now installed on that
TV with all 46 current programme rows and an automatic on-TV refresh. Its final
post-update restart check remains pending while the TV is offline.

Channel 5 Singapore is not enabled: the public source tested returned a fixed
48-second playlist, and the alternative license-based source rejected playback.
A decoded frame is not evidence of a continuous live channel. Do not enable it
until a working continuous source is verified.

## Sources and limits

- Playlist metadata: [iptv-org](https://github.com/iptv-org/iptv), using only the
  fixed US, India, Malaysia and Singapore country playlists.
- Programme metadata: [EPG.PW XMLTV](https://epg.pw/xmltv.html), fetched only for selected channels.
- Player: [Kodi Android](https://kodi.tv/download/android/) and the official
  [IPTV Simple client](https://kodi.wiki/view/Add-on:PVR_IPTV_Simple_Client).

These are independent public sources. Listing a URL does not establish its
licensing, permanence, content identity, regional availability, or entitlement.
This is not a subscription or a promise of full cable. Quality labels in source
playlists are not proof of resolution. Streams can fail or disappear.

The updater bounds metadata sizes, restricts metadata origins to HTTPS,
rejects DTD/entity XML, filters stale programmes, and replaces output files
atomically. Failed or mostly incomplete refreshes retain the previous files.
It checks initial media URLs for web protocols and public destinations.
Kodi still trusts media hosts, redirects and HLS child resources: this is not
a media sandbox or complete network isolation. Keep Kodi updated.

## Installation

On the tested ARMv7 Fire OS TV, use the official Kodi 21.3 Android package and
matching Omega ARMv7 builds of `pvr.iptvsimple`, `inputstream.ffmpegdirect`,
`inputstream.adaptive` and `inputstream.rtmp`. Verify their official SHA256 files.
Do not install unrelated addon repositories.

Install `service.raven.channels` in Kodi's own addons directory and enable it.
Its profile directory is `special://profile/addon_data/service.raven.channels/`.
Configure one IPTV Simple instance with local playlist `live.m3u` and local
XMLTV `guide.xml` from that directory, refresh interval 60 minutes, and use
Kodi's TV guide. The updater refreshes on launch when older than 12 hours,
checks hourly, and writes only inside its own profile directory. No remote
web server is needed. Initial generation can take several minutes.

Copy `raven-live-tv.xml` into `special://profile/keymaps/` and restart Kodi.
During live playback, Up/Down change channels, OK opens the channel list, and
Back/Menu open the guide. Ordinary navigation elsewhere keeps Kodi's defaults.
Set **Settings → Interface → Startup window → TV guide** so a fresh Kodi launch
opens the guide. Add Kodi to the TV launcher as **Kodi**. The phone can also
open it through **More → Apps → Browse → Kodi**.

For laptop preparation, import `updater.refresh(directory, profile)` with the
checked-in `profile.json`. Keep generated output out of Git and transfer it
only into the matching Kodi addon data directory. This is not part of the
Android remote APK and does not alter pairing, photo backgrounds or ADB settings.

Tests: `python3 -m unittest discover -s tests -p 'test_channels.py' -v`.
