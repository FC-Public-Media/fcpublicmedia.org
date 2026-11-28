# bay-keys.ps1 -- a bay reaches the origin and the keychain by its own key, and that key is in the keychain.
#   bay-keys.ps1 check     same or differs, in sync's words (exit 1 when anything differs)
#   bay-keys.ps1 install   ~/.ssh/config's fcpm-origin and fcpm-keychain, origin.local's host key
#                          (../origin/known_hosts), then `fcpm keys birth` until the keychain has the key
# Held by each bay's MANIFEST (`held ../bay-keys.ps1 -`). FCPM_SSH_DIR and FCPM_KEYS stand in for a test.
param([Parameter(Position = 0)][string]$Verb = "check")
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot
$Ssh = if ($env:FCPM_SSH_DIR) { $env:FCPM_SSH_DIR } else { Join-Path $HOME ".ssh" }
$Begin, $End = "# fcpm-identity >>> (machines/bay-keys.ps1)", "# fcpm-identity <<<"

function Job {
    foreach ($n in @(Get-ChildItem (Join-Path $Root "machines\*\names"))) {
        foreach ($line in Get-Content $n) {
            $w = ($line -replace "#.*$", "").Trim() -split "\s+"
            if ($w.Count -eq 3 -and $w[0] -eq "windows" -and $w[2] -eq $env:COMPUTERNAME) { return $n.Directory.Name }
        }
    }
}

function Block($job) {
    $lines = @($Begin)
    foreach ($h in @(@("fcpm-origin", "git"), @("fcpm-keychain", "keys"))) {
        $lines += "Host $($h[0])", "  HostName origin.local", "  User $($h[1])",
                  "  IdentityFile ~/.ssh/fcpm-$job.pub", "  IdentitiesOnly yes"
    }
    ($lines + $End) -join "`n"
}

function Read-Text($path) { if (Test-Path $path) { [IO.File]::ReadAllText($path) -replace "`r`n", "`n" } else { "" } }
function Write-Text($path, $text) { [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false)) }

function Without-Block($text) { ($text -replace "(?s)$([regex]::Escape($Begin)).*?$([regex]::Escape($End))\n?", "") }

function Pin { (Read-Text (Join-Path $Root "machines\origin\known_hosts")).Trim() }

function Differs($job) {
    $why = @()
    if (-not (Read-Text "$Ssh\config").Contains((Block $job))) { $why += "~/.ssh/config lacks fcpm-origin and fcpm-keychain" }
    $known = (Read-Text "$Ssh\known_hosts") -split "`n" | Where-Object { $_ -match "^origin\.local " }
    if (@($known) -join "`n" -ne (Pin)) { $why += "~/.ssh/known_hosts does not pin origin.local as ../origin/known_hosts" }
    if (-not (Test-Path "$Ssh\fcpm-$job.keychain")) { $why += "this bay's key is not in the keychain yet" }
    $why
}

$job = Job
if (-not $job) { "same      bay keys (this computer wears no bay's names)"; exit 0 }
switch ($Verb) {
    "check" {
        $why = Differs $job
        if (-not $why) { "same      bay keys: $job reaches the origin and the keychain (held by machines/bay-keys.ps1)"; exit 0 }
        $why | ForEach-Object { "differs   bay keys: $_" }; exit 1
    }
    "install" {
        New-Item -ItemType Directory -Force $Ssh | Out-Null
        $config = Without-Block (Read-Text "$Ssh\config")
        Write-Text "$Ssh\config" ($config.TrimEnd("`n") + $(if ($config.Trim()) { "`n`n" } else { "" }) + (Block $job) + "`n")
        $known = @((Read-Text "$Ssh\known_hosts") -split "`n" | Where-Object { $_ -and $_ -notmatch "^origin\.local " }) + @(Pin)
        Write-Text "$Ssh\known_hosts" (($known -join "`n") + "`n")
        $agent = (Get-Service ssh-agent -ErrorAction SilentlyContinue).Status -eq "Running"
        if (-not $agent -and -not $env:FCPM_DESK -and -not $env:FCPM_KEYS) {
            "waiting   bay keys: the OpenSSH agent is off; the next fcpm install at the desk turns it on"
        } elseif (-not (Test-Path "$Ssh\fcpm-$job.keychain")) {
            $keys = if ($env:FCPM_KEYS) { $env:FCPM_KEYS } else { "`"$env:ProgramFiles\Git\bin\bash.exe`" `"$Root\machines\fcpm`" keys birth" }
            $env:FCPM_BIRTH_WAIT = "60"
            cmd /c "$keys" | Select-Object -Last 3
        }
        $why = Differs $job
        if ($why) { $why | ForEach-Object { "differs   bay keys: $_" }; exit 1 }
        "placed    bay keys: $job reaches the origin and the keychain"
    }
    default { "bay-keys.ps1 check | install"; exit 2 }
}
