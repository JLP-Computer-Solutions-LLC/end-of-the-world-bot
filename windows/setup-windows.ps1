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

# 32-bit Windows PowerShell needs Sysnative to reach native Windows binaries.
$systemDirectory = Join-Path $env:SystemRoot 'System32'
if ([Environment]::Is64BitOperatingSystem -and -not [Environment]::Is64BitProcess) {
    $systemDirectory = Join-Path $env:SystemRoot 'Sysnative'
}
$wslExe = Join-Path $systemDirectory 'wsl.exe'
$ubuntu = 'Ubuntu-24.04'
$distributionArgs = @()
$restartRequiredExitCode = 3010

function Test-WslToken([object[]] $Output) {
    foreach ($line in $Output) {
        if ([string]$line -eq 'eotwb-ready') {
            return $true
        }
    }
    return $false
}

function Test-WslReady([switch] $AsRoot) {
    # Windows PowerShell 5.1 can turn redirected native stderr into an error.
    $ErrorActionPreference = 'Continue'
    $userArgs = @()
    if ($AsRoot) {
        $userArgs = @('-u', 'root')
    }
    $probe = & $wslExe @distributionArgs @userArgs -e sh -c 'printf eotwb-ready' 2>$null
    return ($LASTEXITCODE -eq 0 -and (Test-WslToken $probe))
}

function Test-WslPlatform {
    $ErrorActionPreference = 'Continue'
    & $wslExe --status *> $null
    return ($LASTEXITCODE -eq 0)
}

function ConvertTo-WslPath([string] $WindowsPath) {
    $previousErrorActionPreference = $ErrorActionPreference
    try {
        # Windows PowerShell 5.1 can turn harmless redirected native stderr into an error.
        $ErrorActionPreference = 'Continue'
        $pathOutput = @(& $wslExe @distributionArgs -e wslpath -a $WindowsPath 2>$null)
        $pathExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }

    $absolutePaths = @(
        foreach ($line in $pathOutput) {
            $candidate = ([string]$line).Trim()
            if ($candidate -match '^/[^\x00-\x1F]*$') {
                $candidate
            }
        }
    )
    if ($pathExitCode -ne 0 -or $absolutePaths.Count -ne 1) {
        throw "Could not translate the installed Windows folder into one absolute WSL path (wslpath exit code $pathExitCode). Run wsl --status in Ubuntu/Windows troubleshooting, then retry."
    }
    return $absolutePaths[0]
}

function Invoke-ElevatedWindowsCommand([string] $Executable, [string[]] $Arguments) {
    $process = Start-Process -FilePath $Executable -ArgumentList $Arguments -Verb RunAs -Wait -PassThru
    return $process.ExitCode
}

function Stop-ForWslRestart {
    Write-Host 'Windows reports that a restart is required. Restart Windows, then run End of the World Bot Setup from the Start menu.' -ForegroundColor Yellow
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

    if (-not (Test-Path -LiteralPath $wslExe -PathType Leaf) -or -not (Test-WslReady)) {
        $distributionArgs = @('-d', $ubuntu)
        if (-not (Test-Path -LiteralPath $wslExe -PathType Leaf) -or -not (Test-WslReady)) {
            Write-Host 'Setup can install Windows Subsystem for Linux and Ubuntu 24.04 LTS.'
            Write-Host 'This uses Microsoft downloads, may prompt for Administrator approval, and may require a restart.'
            Write-Host 'Microsoft guide: https://learn.microsoft.com/windows/wsl/install'
            $answer = Read-Host 'Install WSL and Ubuntu automatically if needed? [y/N]'
            if ($answer -notmatch '^(?i:y|yes)$') {
                Write-Host 'WSL installation was declined.'
                $code = 2
                exit $code
            }

            if (-not (Test-Path -LiteralPath $wslExe -PathType Leaf)) {
                $dism = Join-Path $systemDirectory 'dism.exe'
                $restartRequired = $false
                foreach ($feature in @('Microsoft-Windows-Subsystem-Linux', 'VirtualMachinePlatform')) {
                    $result = Invoke-ElevatedWindowsCommand $dism @('/Online', '/Enable-Feature', "/FeatureName:$feature", '/All', '/NoRestart')
                    if ($result -eq $restartRequiredExitCode) {
                        $restartRequired = $true
                    } elseif ($result -ne 0) {
                        if ($restartRequired) {
                            break
                        }
                        throw "Windows could not enable ${feature} (DISM exit code $result)."
                    }
                }
                if ($restartRequired) {
                    Stop-ForWslRestart
                    $code = 5
                    exit $code
                }
            }

            if (-not (Test-WslPlatform)) {
                $result = Invoke-ElevatedWindowsCommand $wslExe @('--install', '--no-distribution')
                if ($result -eq $restartRequiredExitCode) {
                    Stop-ForWslRestart
                    $code = 5
                    exit $code
                }
                if ($result -ne 0) {
                    Write-Host "This Windows build could not use wsl --install --no-distribution (exit code $result). Trying the documented distribution-specific command for older Windows builds."
                } elseif (-not (Test-WslPlatform)) {
                    Stop-ForWslRestart
                    $code = 5
                    exit $code
                }
            }

            # Distribution registration and Linux user setup belong to the original Windows user.
            Write-Host 'Installing Ubuntu 24.04 LTS. If Ubuntu opens a shell after account setup, type exit to continue.'
            & $wslExe --install -d $ubuntu
            $result = $LASTEXITCODE
            if ($result -eq $restartRequiredExitCode) {
                Stop-ForWslRestart
                $code = 5
                exit $code
            }
            if ($result -ne 0) {
                throw "Microsoft's Ubuntu installer returned exit code $result."
            }
            if (-not (Test-WslReady)) {
                if (Test-WslReady -AsRoot) {
                    Write-Host 'Ubuntu is installed, but its Linux account setup is incomplete or was cancelled. Open Ubuntu 24.04 LTS, finish creating your Linux account, then run Setup again.' -ForegroundColor Yellow
                    $code = 5
                    exit $code
                }
                throw "Ubuntu 24.04 LTS was installed, but no usable Linux shell was available (wsl exit code $result)."
            }
        }
    }

    $linuxRoot = ConvertTo-WslPath $root

    Write-Host 'WSL is ready. The next step checks Python 3.11+, SQLite FTS5 and PDF support.'
    Write-Host 'Missing Linux packages are offered from your distribution''s configured repositories.'
    Write-Host 'Nothing is downloaded until you approve the displayed package step.'
    Write-Host ''

    & $wslExe @distributionArgs -e sh "$linuxRoot/windows/setup-wsl.sh" "$linuxRoot"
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
