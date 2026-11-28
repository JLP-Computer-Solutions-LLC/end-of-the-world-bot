#requires -Version 5.1
# SPDX-License-Identifier: GPL-3.0-only
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$code = 1

function Pause-ForUser([string] $Message = 'Press Enter to close') {
    Write-Host ''
    [void](Read-Host $Message)
}

try {
    Write-Host ''
    Write-Host 'End of the World Bot - Windows Setup Assistant'
    Write-Host '----------------------------------------------'
    Write-Host 'The full Bot runs in Windows Subsystem for Linux (WSL), not native Windows.'
    Write-Host 'The base search works offline after setup; local AI is optional.'
    Write-Host 'This assistant does not silently enable Windows features or use the network.'
    Write-Host 'Each Microsoft, Linux package, Ollama or model download asks first.'
    Write-Host ''

    $wslCommand = Get-Command wsl.exe -ErrorAction SilentlyContinue
    $wslExe = $null
    if ($wslCommand) {
        $wslExe = $wslCommand.Source
    } else {
        $systemWsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
        if (Test-Path -LiteralPath $systemWsl -PathType Leaf) {
            $wslExe = $systemWsl
        }
    }

    if (-not $wslExe) {
        Write-Host 'Windows did not provide wsl.exe, so automatic WSL setup cannot start.' -ForegroundColor Yellow
        Write-Host 'Use a current 64-bit Windows 10/11 release and Microsoft''s official guide:'
        Write-Host '  https://learn.microsoft.com/windows/wsl/install'
        $answer = Read-Host 'Open that Microsoft guide in your browser now? This uses the Internet. [y/N]'
        if ($answer -match '^(?i:y|yes)$') {
            Start-Process 'https://learn.microsoft.com/windows/wsl/install'
        }
        Write-Host 'After WSL is available, run End of the World Bot Setup again.'
        $code = 2
    } else {
        $probe = & $wslExe -e sh -lc 'printf ready' 2>$null
        $probeCode = $LASTEXITCODE
        if ($probeCode -ne 0 -or ($probe -join '') -notmatch 'ready') {
            Write-Host 'WSL or a ready Ubuntu/Linux distribution is missing.' -ForegroundColor Yellow
            Write-Host 'Microsoft can install WSL and Ubuntu using this trusted Windows command:'
            Write-Host '  wsl --install -d Ubuntu'
            Write-Host 'This uses the Internet, may request Administrator approval, and may require a restart.'
            Write-Host 'Ubuntu 24.04 LTS or newer is recommended for Python 3.11+.'
            $answer = Read-Host 'Run Microsoft''s WSL and Ubuntu installer now? [y/N]'
            if ($answer -match '^(?i:y|yes)$') {
                $process = Start-Process -FilePath $wslExe -ArgumentList @('--install','-d','Ubuntu') -Verb RunAs -Wait -PassThru
                if ($process.ExitCode -ne 0) {
                    throw "Microsoft's WSL installer returned exit code $($process.ExitCode). No Bot files were changed."
                }
                Write-Host ''
                Write-Host 'Microsoft''s installer finished. Restart Windows if requested.' -ForegroundColor Green
                Write-Host 'Then open Ubuntu once and finish its username/password setup.'
                Write-Host 'Run End of the World Bot Setup again to install the Bot and prerequisites.'
                $code = 0
            } else {
                Write-Host 'WSL installation was cancelled. Nothing was downloaded or enabled.'
                $code = 2
            }
        } else {
            $linuxRoot = & $wslExe -e wslpath -a $root 2>$null | Select-Object -First 1
            if ($LASTEXITCODE -ne 0 -or $null -eq $linuxRoot -or [string]::IsNullOrWhiteSpace([string]$linuxRoot)) {
                throw 'Could not translate the installed Windows folder into a WSL path. Run wsl --status in Ubuntu/Windows troubleshooting, then retry.'
            }
            $linuxRoot = ([string]$linuxRoot).Trim()

            Write-Host 'WSL is ready. The next step checks Python 3.11+, SQLite FTS5 and PDF support.'
            Write-Host 'Missing Linux packages are offered from your distribution''s configured repositories.'
            Write-Host 'Nothing is downloaded until you approve the displayed package step.'
            Write-Host ''

            & $wslExe -e sh "$linuxRoot/windows/setup-wsl.sh" "$linuxRoot"
            $code = $LASTEXITCODE

            if ($code -eq 0) {
                Write-Host ''
                Write-Host 'Setup completed. Offline search is ready; AI is ready only if separately confirmed above.' -ForegroundColor Green
            } elseif ($code -eq 2) {
                Write-Host ''
                Write-Host 'Setup stopped at a consent prompt. No network approval was assumed; the offline base was not changed unless it already existed.' -ForegroundColor Yellow
            } elseif ($code -eq 3) {
                Write-Host ''
                Write-Host 'This Linux distribution has no supported APT or DNF package manager. Install Python 3.11+ with SQLite FTS5 and Poppler from its official packages, then rerun Setup. No package installation was attempted.' -ForegroundColor Yellow
            } elseif ($code -eq 4) {
                Write-Host ''
                Write-Host 'Offline search is installed, but optional AI needs attention. Rerun Setup to retry AI only.' -ForegroundColor Yellow
            } else {
                Write-Host ''
                Write-Host "Setup returned exit code $code. Existing files were kept; see the message above and WINDOWS_INSTALL.md." -ForegroundColor Red
            }
        }
    }
} catch {
    Write-Host ''
    Write-Host ('Setup could not continue: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'No recovery step deletes your documents. Fix the named issue and run Setup again.'
    Write-Host 'Guide: docs\WINDOWS_INSTALL.md in the End of the World Bot project folder.'
    $code = 1
} finally {
    Pause-ForUser
}

exit $code
