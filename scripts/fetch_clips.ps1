# Download the open-licence demo camera clips (needs internet). Credits: data/cameras/LICENSES.md.
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\_env.ps1"
& $Py "$PSScriptRoot\fetch_clips.py"
exit $LASTEXITCODE
