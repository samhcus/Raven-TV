"""Kodi-owned lifecycle. Metadata stays in this addon's profile directory."""
import json
import os
import time

import xbmc
import xbmcaddon
import xbmcvfs

from updater import refresh

addon = xbmcaddon.Addon()
directory = xbmcvfs.translatePath(addon.getAddonInfo('profile'))
with open(os.path.join(addon.getAddonInfo('path'), 'profile.json'), encoding='utf-8') as f:
    profile = json.load(f)
monitor = xbmc.Monitor()
while not monitor.abortRequested():
    try:
        marker = os.path.join(directory, 'updated')
        age = time.time() - os.path.getmtime(marker) if os.path.exists(marker) else float('inf')
        if age >= 12 * 3600:
            result = refresh(directory, profile, abort=monitor.abortRequested)
            xbmc.log('Live TV guide: {} channels, {} programmes'.format(*result), xbmc.LOGINFO)
    except Exception:
        # Do not log URLs, external response bodies, or a Kodi user's paths.
        xbmc.log('Live TV guide: refresh failed; cached files retained', xbmc.LOGWARNING)
    if monitor.waitForAbort(3600):
        break
