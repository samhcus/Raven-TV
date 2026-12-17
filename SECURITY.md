# Security

Raven-TV is a local maintenance tool, not a public API or an authentication
system. Keep network ADB on the trusted home LAN. Never expose it through
router forwarding. The tool leaves the owner's debugging preference unchanged.

Package changes are restricted to the checked-in profile and exact model/SDK.
Every change is journaled first. Unsupported devices and recovery journals for
other devices are rejected. Reversible disabling is used rather than deleting
system APKs or app data. Protect recovery journals and keep `.raven-tv/` private.

Report vulnerabilities privately using the repository's GitHub security
advisory workflow. Never include TV account data, private keys, pairing cookies,
personal photos or playable bearer URLs in an issue.

The Kodi addon validates and bounds metadata, but Kodi still trusts media
servers and their redirects/HLS resources. A listed public stream does not
establish its licensing or make the player a network sandbox.
