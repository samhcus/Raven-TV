"""Bounded public metadata fetcher; no video downloading or serving endpoints."""
import datetime as dt
import ipaddress
import os
import re
import socket
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

PLAYLIST = 'https://iptv-org.github.io/iptv/countries/us.m3u'
PLAYLISTS = {country: 'https://iptv-org.github.io/iptv/countries/' + country + '.m3u'
             for country in ('us', 'in', 'my', 'sg')}
HOSTS = frozenset(('iptv-org.github.io', 'epg.pw'))


def public_url(value):
    """Reject non-web protocols, credentials, control chars and private IPs/DNS."""
    if not isinstance(value, str) or len(value) > 4096 or any(ord(c) < 33 for c in value):
        return False
    try:
        p = urllib.parse.urlsplit(value)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
            return False
        port = p.port or (443 if p.scheme == 'https' else 80)
        ips = {row[4][0] for row in socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)}
        return bool(ips) and all(ipaddress.ip_address(ip).is_global for ip in ips)
    except (ValueError, OSError):
        return False


class MetadataRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlsplit(newurl)
        if p.scheme != 'https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
            raise ValueError('Unexpected metadata redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    p = urllib.parse.urlsplit(url)
    if p.scheme != 'https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None, 443):
        raise ValueError('Unexpected metadata origin')
    opener = urllib.request.build_opener(MetadataRedirects())
    req = urllib.request.Request(url, headers={'User-Agent': 'RavenGuide/0.1', 'Accept-Encoding': 'identity'})
    with opener.open(req, timeout=10) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Metadata too large')
    return data


def select_streams(data, profile):
    wanted = {c['id']: c for c in profile}
    found = {}
    current = None
    for line in data.decode('utf-8-sig').splitlines():
        if line.startswith('#EXTINF:'):
            match = re.search(r'\btvg-id="([^"\n]+)"', line)
            current = match[1] if match and match[1] in wanted else None
        elif line and not line.startswith('#'):
            if current and current not in found and public_url(line):
                found[current] = line
            current = None
    return found


def parse_guide(data, source_id, output_id, now=None):
    text = data.decode('utf-8-sig')
    if '\x00' in text or '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('XML declarations disallowed')
    root = ET.fromstring(text)
    if root.tag != 'tv':
        raise ValueError('Expected XMLTV')
    programmes = []
    now = now or dt.datetime.now(dt.timezone.utc)
    for node in root.findall('programme'):
        if node.get('channel') != source_id:
            continue
        start, stop = node.get('start', ''), node.get('stop', '')
        try:
            a = dt.datetime.strptime(start, '%Y%m%d%H%M%S %z')
            b = dt.datetime.strptime(stop, '%Y%m%d%H%M%S %z')
            if b <= a or b - a > dt.timedelta(days=1):
                continue
            if b <= now or a > now + dt.timedelta(days=3):
                continue
        except ValueError:
            continue
        title = node.findtext('title', '').strip()[:400]
        if not title:
            continue
        item = ET.Element('programme', {'start': start, 'stop': stop, 'channel': output_id})
        ET.SubElement(item, 'title', {'lang': 'en'}).text = title
        for tag, bound in (('desc', 4000), ('category', 100)):
            text = node.findtext(tag, '').strip()[:bound]
            if text:
                ET.SubElement(item, tag, {'lang': 'en'}).text = text
        programmes.append(item)
        if len(programmes) >= 500:
            break
    return programmes


def atomic(directory, name, data):
    os.makedirs(directory, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.refresh-', dir=directory)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, os.path.join(directory, name))
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def refresh(directory, profile, fetcher=fetch, now=None, abort=lambda: False):
    if not 1 <= len(profile) <= 64:
        raise ValueError('Invalid channel count')
    for channel in profile:
        if not re.fullmatch(r'[A-Za-z0-9_.@-]{1,100}', channel['id']):
            raise ValueError('Invalid channel ID')
        if not re.fullmatch(r'[0-9]{1,12}', channel['epg']):
            raise ValueError('Invalid EPG ID')
        if not re.fullmatch(r'[A-Za-z0-9 &+()/-]{1,80}', channel['name'] + channel['group']):
            raise ValueError('Invalid channel name')
        if channel.get('country', 'us') not in PLAYLISTS:
            raise ValueError('Unsupported playlist country')
        ua = channel.get('user_agent', '')
        if not isinstance(ua, str) or len(ua) > 256 or '"' in ua or any(ord(c) < 32 or ord(c) > 126 for c in ua):
            raise ValueError('Invalid media User-Agent')
    streams = {}
    for country in sorted({c.get('country', 'us') for c in profile}):
        subset = [c for c in profile if c.get('country', 'us') == country]
        streams.update(select_streams(fetcher(PLAYLISTS[country], 4_000_000), subset))
    if len(streams) < len(profile) * .8:
        raise ValueError('Incomplete playlist; retain cache')
    guide = ET.Element('tv', {'generator-info-name': 'Raven Guide'})
    playlist = ['#EXTM3U']
    now = now or dt.datetime.now(dt.timezone.utc)
    total, success, guide_bytes = 0, 0, 0
    for number, channel in enumerate(profile, 1):
        if abort():
            raise RuntimeError('Refresh cancelled')
        cid = channel['id']
        if cid not in streams:
            continue
        node = ET.SubElement(guide, 'channel', {'id': cid})
        ET.SubElement(node, 'display-name').text = channel['name']
        playlist.append('#EXTINF:-1 tvg-id="{}" tvg-chno="{}" group-title="{}",{}'.format(
            cid, number, channel['group'], channel['name']))
        if channel.get('user_agent'):
            playlist.append('#EXTVLCOPT:"http-user-agent=' + channel['user_agent'] + '"')
        playlist.append(streams[cid])
        seen = set()
        for offset in (0, 1):
            date = (now + dt.timedelta(days=offset)).strftime('%Y%m%d')
            url = 'https://epg.pw/api/epg.xml?channel_id={}&date={}'.format(channel['epg'], date)
            try:
                data = fetcher(url, 2_000_000)
                for item in parse_guide(data, channel['epg'], cid, now):
                    key = item.get('start')
                    if key not in seen:
                        guide_bytes += len(ET.tostring(item, encoding='utf-8'))
                        if total >= 10_000 or guide_bytes > 8_000_000:
                            raise RuntimeError('Guide exceeds aggregate budget; retain cache')
                        guide.append(item)
                        seen.add(key)
                        total += 1
            except (OSError, ValueError, ET.ParseError):
                pass
        success += bool(seen)
    # Do not replace a good guide with an empty or mostly failed API response.
    if success < len(streams) * .8:
        raise ValueError('Incomplete programme guide; retain cache')
    atomic(directory, 'guide.xml', ET.tostring(guide, encoding='utf-8', xml_declaration=True))
    atomic(directory, 'live.m3u', ('\n'.join(playlist) + '\n').encode())
    atomic(directory, 'updated', now.isoformat().encode())
    return len(streams), total
