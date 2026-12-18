# Camera clips: sources and licences

The demo cameras play recorded clips. Nothing here is a live feed. The video files are downloaded by
`scripts/fetch_clips` and are not committed. Without them the app shows a generated placeholder
labelled "SYNTHETIC PLACEHOLDER".

| Clip id | File | Source | Licence | Required credit |
|---|---|---|---|---|
| interchange | Jane M. Byrne Interchange Traffic.webm (480p transcode) | https://commons.wikimedia.org/wiki/File:Jane_M._Byrne_Interchange_Traffic.webm | CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/) | "Jane M. Byrne Interchange Traffic" by Sea Cow, CC BY-SA 4.0, via Wikimedia Commons |
| lakeshore | Lake Shore Drive Traffic.webm (480p transcode) | https://commons.wikimedia.org/wiki/File:Lake_Shore_Drive_Traffic.webm | CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/) | "Lake Shore Drive Traffic" by Sea Cow, CC BY-SA 4.0, via Wikimedia Commons |

Licence and author were read from the Commons API (`extmetadata`) on 2026-12-18. Check them again before
any public showing. The clips are shown unmodified apart from the Commons 480p transcode; at that size
number plates are not readable. Both clips are wide views of a road in Chicago, not India, and show
ordinary traffic: the "possible crash" labels in `detections/` are synthetic demo labels.

Accident datasets (ACCIDENT benchmark, TAD, Roboflow cctv-accident) were not used: their licences could
not be confirmed for redistribution here, and they mostly hold images, not wide fixed-view clips.
