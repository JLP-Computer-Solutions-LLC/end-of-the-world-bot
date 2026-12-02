# SPDX-License-Identifier: GPL-3.0-only
"""Static and isolated shell regressions for the beginner-friendly setup paths."""
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def executable(path, body):
    path.write_text(body, encoding='utf-8')
    path.chmod(0o700)


def unused_loopback_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@unittest.skipUnless(os.name == 'posix' and (os.environ.get('PWSH') or shutil.which('pwsh')),
                     'requires PowerShell and a POSIX shell for the fake Windows commands')
class WindowsSetupFlow(unittest.TestCase):
    def run_setup(self, *, answer='y', wsl=True, platform=False, default=False,
                  platform_result=0, ubuntu_result=0, ubuntu_ready=True,
                  root_ready=False, warning=False, dism_result=3010,
                  second_dism_result=None, path_warning=False, path_result=0,
                  path_output='/fixture/Project Folder'):
        with tempfile.TemporaryDirectory(prefix='Windows Setup ') as temporary:
            root = Path(temporary)
            system = root / 'System32'
            system.mkdir()
            log = root / 'commands.log'
            log.touch()
            if platform:
                (root / 'platform').touch()
            if wsl:
                executable(system / 'wsl.exe', textwrap.dedent("""\
                    #!/bin/sh
                    printf '%s\\n' "$*" >> "$FIXTURE/commands.log"
                    case "$1" in
                        --status) test -e "$FIXTURE/platform"; exit $? ;;
                        --install)
                            case "$*" in
                                *--no-distribution*) exit "$PLATFORM_RESULT" ;;
                            esac
                            if [ "$UBUNTU_RESULT" = 0 ]; then
                                touch "$FIXTURE/ubuntu"
                                if [ "$ROOT_READY" = True ]; then touch "$FIXTURE/root"; fi
                            fi
                            exit "$UBUNTU_RESULT" ;;
                        -d) shift 2
                            if [ "$1" = "-u" ]; then
                                shift 2
                                test -e "$FIXTURE/root" || exit 1
                            else
                                [ "$UBUNTU_READY" = True ] || exit 1
                            fi
                            test -e "$FIXTURE/ubuntu" || exit 1 ;;
                        *) test "$DEFAULT_READY" = True || exit 1 ;;
                    esac
                    case "$2" in
                        wslpath)
                            if [ "$PATH_WARNING" = True ]; then
                                printf 'WSL warning: stdout mentions /not/the/project\\n'
                                printf 'WSL warning: harmless native stderr\\n' >&2
                            fi
                            printf '%s\\n' "$PATH_OUTPUT"
                            exit "$PATH_RESULT" ;;
                        sh)
                            case "$3" in
                                -c)
                                    if [ "$WARNING" = True ]; then printf 'WSL warning: harmless startup message\\n'; fi
                                    printf eotwb-ready ;;
                                '/fixture/Project Folder/windows/setup-wsl.sh')
                                    test "$4" = '/fixture/Project Folder' ;;
                                *) exit 9 ;;
                            esac ;;
                        *) exit 10 ;;
                    esac
                    """))
            wrapper = root / 'run.ps1'
            wrapper.write_text(textwrap.dedent("""\
                function Read-Host([string] $Prompt) {
                    if ($Prompt -like 'Install WSL*') { return $env:ANSWER }
                }
                function Start-Process {
                    param($FilePath, $ArgumentList, $Verb, [switch] $Wait, [switch] $PassThru)
                    if ($Verb -ne 'RunAs' -or -not $Wait -or -not $PassThru) {
                        throw 'Expected a synchronous elevated Windows command'
                    }
                    $name = Split-Path -Leaf $FilePath
                    Add-Content -LiteralPath (Join-Path $env:FIXTURE 'commands.log') -Value (
                        "$name elevated " + ($ArgumentList -join ' '))
                    if ($name -eq 'dism.exe') {
                        if (Select-String -LiteralPath (Join-Path $env:FIXTURE 'commands.log') -Pattern 'VirtualMachinePlatform' -Quiet) {
                            return @{ ExitCode = [int]$env:SECOND_DISM_RESULT }
                        }
                        return @{ ExitCode = [int]$env:DISM_RESULT }
                    }
                    if ($env:PLATFORM_RESULT -eq '0') {
                        New-Item -ItemType File -Path (Join-Path $env:FIXTURE 'platform') | Out-Null
                    }
                    return @{ ExitCode = [int]$env:PLATFORM_RESULT }
                }
                & $env:ASSISTANT
                exit $LASTEXITCODE
                """), encoding='utf-8')
            result = subprocess.run(
                [os.environ.get('PWSH') or shutil.which('pwsh'), '-NoProfile',
                 '-NonInteractive', '-File', str(wrapper)],
                env={**os.environ, 'SystemRoot': str(root), 'FIXTURE': str(root),
                     'ASSISTANT': str(ROOT / 'windows/setup-windows.ps1'), 'ANSWER': answer,
                     'PLATFORM_RESULT': str(platform_result), 'UBUNTU_RESULT': str(ubuntu_result),
                     'UBUNTU_READY': str(ubuntu_ready), 'ROOT_READY': str(root_ready),
                     'DEFAULT_READY': str(default), 'WARNING': str(warning),
                     'PATH_WARNING': str(path_warning), 'PATH_RESULT': str(path_result),
                     'PATH_OUTPUT': path_output,
                     'DISM_RESULT': str(dism_result),
                     'SECOND_DISM_RESULT': str(dism_result if second_dism_result is None else second_dism_result)},
                capture_output=True, text=True, timeout=20,
            )
            return result, log.read_text().splitlines()

    def test_ready_default_distribution_is_reused(self):
        result, commands = self.run_setup(answer='n', default=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(any('--install' in cmd or 'elevated' in cmd for cmd in commands))
        self.assertTrue(commands[-1].startswith('-e sh '), commands)

    def test_install_continues_in_ubuntu_as_current_user(self):
        for platform in (False, True):
            with self.subTest(platform=platform):
                result, commands = self.run_setup(platform=platform)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual('wsl.exe elevated --install --no-distribution' in commands,
                                 not platform)
                self.assertIn('--install -d Ubuntu-24.04', commands)
                self.assertTrue(commands[-1].startswith('-d Ubuntu-24.04 -e sh '), commands)

    def test_readiness_token_survives_stdout_warning(self):
        result, commands = self.run_setup(default=True, warning=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(commands[-1].startswith('-e sh '), commands)

    def test_wslpath_warnings_select_only_absolute_path(self):
        result, commands = self.run_setup(default=True, path_warning=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(commands[-1],
                         '-e sh /fixture/Project Folder/windows/setup-wsl.sh /fixture/Project Folder')

    def test_wslpath_rejects_failure_and_missing_or_ambiguous_paths(self):
        for options in (
            {'path_result': 42},
            {'path_output': 'fixture/relative'},
            {'path_output': '/fixture/Project Folder\n/fixture/other'},
        ):
            with self.subTest(options=options):
                result, commands = self.run_setup(default=True, **options)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('Could not translate', result.stdout)
                self.assertFalse(any('setup-wsl.sh' in command for command in commands), commands)
                if 'path_result' in options:
                    self.assertIn('wslpath exit code 42', result.stdout)

    def test_older_build_falls_back_to_distribution_specific_install(self):
        result, commands = self.run_setup(platform_result=50)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('wsl.exe elevated --install --no-distribution', commands)
        self.assertIn('--install -d Ubuntu-24.04', commands)
        self.assertIn('documented distribution-specific command', result.stdout)

    def test_account_setup_pending_is_distinguished_from_install_failure(self):
        pending, commands = self.run_setup(ubuntu_ready=False, root_ready=True)
        self.assertEqual(pending.returncode, 5, pending.stdout + pending.stderr)
        self.assertIn('account setup is incomplete or was cancelled', pending.stdout)
        self.assertTrue(any('-u root -e sh -c' in command for command in commands), commands)

        failed, commands = self.run_setup(ubuntu_ready=False, root_ready=False)
        self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
        self.assertIn('no usable Linux shell was available', failed.stdout)

    def test_restart_and_decline_skip_linux_setup(self):
        for options, expected, elevated_count in (
            ({'wsl': False, 'answer': 'n'}, 2, 0),
            ({'wsl': False}, 5, 2),
            ({'platform_result': 3010}, 5, 1),
            ({'ubuntu_result': 42}, 1, 1),
            ({'ubuntu_ready': False, 'root_ready': False}, 1, 1),
        ):
            with self.subTest(options=options):
                result, commands = self.run_setup(**options)
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                self.assertEqual(sum(' elevated ' in cmd for cmd in commands), elevated_count)
                self.assertFalse(any('setup-wsl.sh' in cmd for cmd in commands), commands)
                if not options.get('wsl', True) and elevated_count:
                    self.assertIn('/FeatureName:Microsoft-Windows-Subsystem-Linux', commands[0])
                    self.assertIn('/FeatureName:VirtualMachinePlatform', commands[1])
                    self.assertTrue(all('/NoRestart' in cmd for cmd in commands))

    def test_pending_reboot_is_not_reported_as_generic_install_failure(self):
        result, commands = self.run_setup(wsl=False, dism_result=3010, second_dism_result=50)
        self.assertEqual(result.returncode, 5, result.stdout + result.stderr)
        self.assertIn('restart is required', result.stdout)
        self.assertNotIn('could not enable', result.stdout)

        generic, commands = self.run_setup(wsl=False, dism_result=50)
        self.assertEqual(generic.returncode, 1, generic.stdout + generic.stderr)
        self.assertIn('could not enable', generic.stdout)


@unittest.skipUnless(os.environ.get('PWSH') or shutil.which('pwsh'),
                     'requires PowerShell and a native command fixture')
class WindowsSetupPathConversion(unittest.TestCase):
    def run_conversion(self, scenario):
        expected_success = scenario in {'clean', 'warning'}
        with tempfile.TemporaryDirectory(prefix='wsl-path-') as temporary:
            root = Path(temporary)
            if os.name == 'nt':
                command = root / 'fixture.cmd'
                command.write_text(textwrap.dedent("""\
                    @echo off
                    if "%WSLPATH_SCENARIO%"=="clean" (
                      echo /fixture/Project Folder
                      exit /b 0
                    )
                    if "%WSLPATH_SCENARIO%"=="warning" (
                      echo WSL warning: stdout mentions /not/the/project
                      echo /fixture/Project Folder
                      echo WSL warning: harmless native stderr 1>&2
                      exit /b 0
                    )
                    if "%WSLPATH_SCENARIO%"=="failure" (
                      echo /fixture/Project Folder
                      echo WSL warning: translation failed 1>&2
                      exit /b 42
                    )
                    if "%WSLPATH_SCENARIO%"=="ambiguous" (
                      echo /fixture/Project Folder
                      echo /fixture/other
                      exit /b 0
                    )
                    if "%WSLPATH_SCENARIO%"=="relative" (
                      echo fixture/relative
                      exit /b 0
                    )
                    if "%WSLPATH_SCENARIO%"=="missing" (
                      echo WSL warning: no path was returned
                      exit /b 0
                    )
                    exit /b 99
                    """), encoding='utf-8', newline='\r\n')
                wsl = str(Path(os.environ['SystemRoot']) / 'System32' / 'cmd.exe')
                distribution_args = str(command)
            else:
                command = root / 'fake-wsl'
                executable(command, textwrap.dedent("""\
                    #!/bin/sh
                    case "$WSLPATH_SCENARIO" in
                        clean) printf '/fixture/Project Folder\\n'; exit 0 ;;
                        warning)
                            printf 'WSL warning: stdout mentions /not/the/project\\n'
                            printf '/fixture/Project Folder\\n'
                            printf 'WSL warning: harmless native stderr\\n' >&2
                            exit 0 ;;
                        failure)
                            printf '/fixture/Project Folder\\n'
                            printf 'WSL warning: translation failed\\n' >&2
                            exit 42 ;;
                        ambiguous) printf '/fixture/Project Folder\\n/fixture/other\\n'; exit 0 ;;
                        relative) printf 'fixture/relative\\n'; exit 0 ;;
                        missing) printf 'WSL warning: no path was returned\\n'; exit 0 ;;
                        *) exit 99 ;;
                    esac
                    """))
                wsl = str(command)
                distribution_args = ''

            harness = root / 'run.ps1'
            harness.write_text(textwrap.dedent("""\
                $ErrorActionPreference = 'Stop'
                Set-StrictMode -Version Latest
                $tokens = $null
                $parseErrors = $null
                $ast = [System.Management.Automation.Language.Parser]::ParseFile(
                    $env:ASSISTANT, [ref]$tokens, [ref]$parseErrors)
                if ($parseErrors.Count -ne 0) {
                    throw 'The Windows setup assistant did not parse'
                }
                $converter = $ast.Find({
                    param($node)
                    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'ConvertTo-WslPath'
                }, $true)
                if ($null -eq $converter) {
                    throw 'ConvertTo-WslPath is missing'
                }
                Invoke-Expression $converter.Extent.Text
                $wslExe = $env:FAKE_WSL
                $distributionArgs = @()
                if (-not [string]::IsNullOrEmpty($env:WSLPATH_COMMAND)) {
                    $distributionArgs = @('/c', $env:WSLPATH_COMMAND)
                }
                $expectedSuccess = $env:EXPECT_SUCCESS -eq 'True'
                try {
                    $actual = ConvertTo-WslPath 'C:\\Project Folder'
                    if ($ErrorActionPreference -ne 'Stop') {
                        throw 'The caller error preference was not restored'
                    }
                    if (-not $expectedSuccess) {
                        throw "Conversion unexpectedly succeeded: $actual"
                    }
                    if ($actual -ne '/fixture/Project Folder') {
                        throw "Wrong path: $actual"
                    }
                    Write-Host "CONVERTED:$actual"
                } catch {
                    if ($expectedSuccess) {
                        throw
                    }
                    if ($ErrorActionPreference -ne 'Stop') {
                        throw 'The caller error preference was not restored after failure'
                    }
                    if ($_.Exception.Message -notlike 'Could not translate*') {
                        throw
                    }
                    Write-Host "REJECTED:$($_.Exception.Message)"
                }
                """), encoding='utf-8')
            return subprocess.run(
                [os.environ.get('PWSH') or shutil.which('pwsh'), '-NoProfile',
                 '-NonInteractive', '-File', str(harness)],
                env={**os.environ, 'ASSISTANT': str(ROOT / 'windows/setup-windows.ps1'),
                     'FAKE_WSL': wsl, 'WSLPATH_COMMAND': distribution_args,
                     'WSLPATH_SCENARIO': scenario, 'EXPECT_SUCCESS': str(expected_success)},
                capture_output=True, text=True, timeout=20,
            )

    def test_absolute_path_survives_native_stdout_and_stderr_warnings(self):
        for scenario in ('clean', 'warning'):
            with self.subTest(scenario=scenario):
                result = self.run_conversion(scenario)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('CONVERTED:/fixture/Project Folder', result.stdout)

    def test_native_failure_is_honored_even_when_a_path_is_printed(self):
        result = self.run_conversion('failure')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('REJECTED:', result.stdout)
        self.assertIn('wslpath exit code 42', result.stdout)

    def test_missing_relative_and_ambiguous_paths_are_rejected(self):
        for scenario in ('missing', 'relative', 'ambiguous'):
            with self.subTest(scenario=scenario):
                result = self.run_conversion(scenario)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('REJECTED:Could not translate', result.stdout)


class WindowsInstallerPackaging(unittest.TestCase):
    def test_installer_sources_are_release_allowlisted(self):
        allowlist = set((ROOT / 'RELEASE_FILES.txt').read_text().splitlines())
        required = {
            'windows/setup-wsl.sh',
            'windows/setup-windows.ps1',
            'windows/EndOfWorldBot-Setup.cmd',
            'packaging/windows/EndOfWorldBot.iss',
            'docs/WINDOWS_INSTALL.md',
            'local-ai.sh',
            'tests/test_windows_installer.py',
        }
        self.assertTrue(required <= allowlist)

    def test_inno_installer_is_per_user_and_wsl_explicit(self):
        iss = (ROOT / 'packaging/windows/EndOfWorldBot.iss').read_text()
        self.assertIn('PrivilegesRequired=lowest', iss)
        self.assertIn('{localappdata}\\Programs\\EndOfWorldBot', iss)
        self.assertIn('windows\\EndOfWorldBot-Setup.cmd', iss)

        assistant = (ROOT / 'windows/setup-windows.ps1').read_text()
        self.assertIn('wsl.exe', assistant)
        self.assertIn("@('--install', '--no-distribution')", assistant)
        self.assertIn('& $wslExe --install -d $ubuntu', assistant)
        self.assertIn('does not silently enable Windows features', assistant)
        self.assertIn('https://learn.microsoft.com/windows/wsl/install', assistant)
        self.assertIn('Start-Process', assistant)
        self.assertIn('-Verb RunAs', assistant)
        self.assertIn('finally', assistant)

    def test_linux_side_reuses_verified_base_and_separates_optional_ai(self):
        assistant = (ROOT / 'windows/setup-wsl.sh').read_text()
        self.assertIn('sh ./install.sh --dest "$DEST" --mode bot', assistant)
        self.assertIn('apt-get install -y python3 python3-venv python3-pip poppler-utils ca-certificates', assistant)
        self.assertIn('dnf install -y python3 python3-pip poppler-utils ca-certificates', assistant)
        self.assertIn('sh ./local-ai.sh setup', assistant)
        self.assertIn('Base setup succeeded, but optional local AI is not ready', assistant)
        self.assertIn('Ubuntu 24.04 LTS or newer', assistant)

    def test_optional_ai_uses_bounded_trusted_sources_and_private_store(self):
        helper = (ROOT / 'local-ai.sh').read_text()
        self.assertIn('https://ollama.com/install.sh', helper)
        self.assertIn("parsed.hostname == 'github.com'", helper)
        self.assertIn("parsed.hostname == 'release-assets.githubusercontent.com'", helper)
        self.assertIn("parsed.scheme != 'https'", helper)
        self.assertIn('/ollama/ollama/releases/latest/download/install.sh', helper)
        self.assertIn('/ollama/ollama/releases/download/', helper)
        self.assertIn('1024 * 1024 + 1', helper)
        self.assertIn('OLLAMA_HOST="127.0.0.1:$PORT"', helper)
        self.assertIn('OLLAMA_MODELS="$ROOT/models"', helper)
        self.assertIn('--model-store "$ROOT/models" --ollama-url "$OLLAMA_URL"', helper)
        self.assertIn('kill "$SERVER_PID"', helper)
        self.assertIn('SERVER_LOG=$(mktemp "$ROOT/runtime/local-ai.XXXXXX")', helper)
        self.assertIn('ollama serve >>"$SERVER_LOG" 2>&1 &', helper)

    def run_ollama_downloader(self, redirects, body=b'#!/bin/sh\n# synthetic fixture; never executed\n'):
        helper = (ROOT / 'local-ai.sh').read_text()
        marker = '"$PYTHON" -I -B - "$INSTALLER_DIR/install.sh" <<\'PY\'\n'
        source = helper.split(marker, 1)[1].split('\nPY\n', 1)[0]
        handlers = []

        class Response:
            status = 200
            def __init__(self, url):
                self.url = url
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def geturl(self):
                return self.url
            def read(self, limit):
                return body[:limit]

        class Opener:
            def open(self, request, timeout):
                self.timeout = timeout
                handler = next(item for item in handlers if isinstance(item, urllib.request.HTTPRedirectHandler))
                for target in redirects:
                    request = handler.redirect_request(request, None, 302, '', {}, target)
                return Response(request.full_url)

        def build_opener(*args):
            # urllib accepts handler classes and instantiates them.
            handlers.extend(item() if isinstance(item, type) else item for item in args)
            return Opener()

        with tempfile.TemporaryDirectory(prefix='Ollama redirect fixture ') as temporary:
            output = Path(temporary) / 'install.sh'
            with patch('urllib.request.build_opener', side_effect=build_opener), \
                    patch('sys.argv', ['embedded downloader', str(output)]):
                exec(compile(source, 'local-ai.sh embedded downloader', 'exec'), {})
            return output.read_bytes()

    def test_ollama_downloader_accepts_only_official_release_chain(self):
        latest = 'https://github.com/ollama/ollama/releases/latest/download/install.sh'
        versioned = 'https://github.com/ollama/ollama/releases/download/v0.40.18/install.sh'
        asset = 'https://release-assets.githubusercontent.com/github-production-release-asset/658928958/00bc7ecf-6768-4dd7-860f-87279e2d8b44?download=1'
        body = self.run_ollama_downloader([latest, versioned, asset])
        self.assertTrue(body.startswith(b'#!'))
        self.assertIn(b'never executed', body)

        invalid_chains = {
            'repository root': ['https://github.com/ollama/ollama'],
            'skipped GitHub release': [asset],
            'wrong asset path': [latest, versioned, 'https://release-assets.githubusercontent.com/other/path?download=1'],
            'HTTPS downgrade': [latest.replace('https:', 'http:')],
            'post-asset redirect': [latest, versioned, asset, 'https://example.com/install.sh'],
        }
        for label, chain in invalid_chains.items():
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, 'trusted Ollama/GitHub'):
                self.run_ollama_downloader(chain)

    def run_readiness_probe(self, redirect=None):
        helper = (ROOT / 'local-ai.sh').read_text()
        marker = '"$PYTHON" -I -B - "$OLLAMA_URL" <<\'PY\'\n'
        source = helper.split(marker, 1)[1].split('\nPY\n', 1)[0]
        handlers = []

        class Response:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return b'{'

        class Opener:
            def open(self, url, timeout):
                self.timeout = timeout
                request = urllib.request.Request(url)
                if redirect is not None:
                    handler = next(item for item in handlers
                                   if isinstance(item, urllib.request.HTTPRedirectHandler))
                    handler.redirect_request(request, None, 302, '', {}, redirect)
                return Response()

        def build_opener(*args):
            handlers.extend(item() if isinstance(item, type) else item for item in args)
            return Opener()

        with patch('urllib.request.build_opener', side_effect=build_opener), \
                patch('sys.argv', ['readiness probe', 'http://127.0.0.1:11435']):
            exec(compile(source, 'local-ai.sh readiness probe', 'exec'), {})

    def test_readiness_probe_rejects_redirects(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_readiness_probe('https://example.com/api/tags')
        self.assertEqual(caught.exception.code, 1)

    @unittest.skipUnless(os.name == 'posix', 'requires a POSIX shell for the script syntax check')
    def test_shell_entry_points_parse(self):
        for name in ('local-ai.sh', 'windows/setup-wsl.sh'):
            with self.subTest(name=name):
                subprocess.run(['sh', '-n', str(ROOT / name)], check=True, timeout=10)
        shellcheck = shutil.which('shellcheck')
        if shellcheck:
            result = subprocess.run([shellcheck, '-s', 'sh', 'local-ai.sh', 'windows/setup-wsl.sh'],
                                    cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_release_workflow_builds_and_smoke_tests_setup_exe(self):
        workflow = (ROOT / '.github/workflows/archify.yml').read_text()
        self.assertIn('windows-installer:', workflow)
        self.assertIn('runs-on: windows-2025', workflow)
        self.assertIn('ISCC.exe', workflow)
        self.assertIn('Smoke-test silent installation', workflow)
        self.assertIn('Parse Windows setup assistant', workflow)
        self.assertIn('System.Management.Automation.Language.Parser', workflow)
        self.assertIn("'local-ai.sh'", workflow)
        self.assertIn('EndOfWorldBot-Windows-Setup-', workflow)


@unittest.skipUnless(os.name == 'posix', 'requires a POSIX shell for the helper scripts')
class LocalAiHelper(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='local ai fixture ')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / 'installed bot'
        self.root.mkdir()
        shutil.copy2(ROOT / 'local-ai.sh', self.root / 'local-ai.sh')
        (self.root / 'launch.sh').write_text('#!/bin/sh\nexit 0\n')
        (self.root / 'model_setup.py').write_text(textwrap.dedent('''\
            import json
            import os
            from pathlib import Path
            Path(os.environ['EOTW_TEST_MODEL_RECEIPT']).write_text(json.dumps({
                'arguments': __import__('sys').argv[1:],
                'models': os.environ.get('OLLAMA_MODELS'),
            }))
            raise SystemExit(int(os.environ.get('EOTW_TEST_MODEL_STATUS', '0')))
        '''))
        self.bin = self.base / 'fake bin'
        self.bin.mkdir()
        executable(self.bin / 'ollama', textwrap.dedent(f'''\
            #!{sys.executable}
            import http.server
            import os
            import sys
            if len(sys.argv) != 2 or sys.argv[1] != 'serve':
                raise SystemExit(0)
            class Handler(http.server.BaseHTTPRequestHandler):
                def do_GET(self):
                    body = b'{{"models":[]}}'
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                def log_message(self, *args):
                    pass
            port = int(os.environ['OLLAMA_HOST'].rsplit(':', 1)[1])
            http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
        '''))
        self.port = unused_loopback_port()
        self.receipt = self.base / 'model-receipt.json'
        self.env = dict(os.environ,
                        PATH=str(self.bin) + os.pathsep + os.environ.get('PATH', '/usr/bin:/bin'),
                        PYTHON=sys.executable,
                        EOTW_OLLAMA_PORT=str(self.port),
                        EOTW_TEST_MODEL_RECEIPT=str(self.receipt))

    def run_helper(self, input_text, **env):
        return subprocess.run(['sh', str(self.root / 'local-ai.sh'), 'setup'],
                              input=input_text, text=True, capture_output=True,
                              env=dict(self.env, **env), timeout=20)

    def assert_server_stopped(self):
        with socket.socket() as sock:
            sock.settimeout(1)
            self.assertNotEqual(sock.connect_ex(('127.0.0.1', self.port)), 0)

    def test_decline_preserves_offline_base_without_writes(self):
        result = self.run_helper('\n')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('Offline search is still ready', result.stdout)
        self.assertFalse((self.root / 'models').exists())
        self.assertFalse(self.receipt.exists())

    def test_project_server_passes_exact_store_and_stops_after_success(self):
        result = self.run_helper('y\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        request = json.loads(self.receipt.read_text())
        self.assertEqual(request['arguments'], [
            '--fetch', '--test', '--model-store', str(self.root / 'models'),
            '--ollama-url', f'http://127.0.0.1:{self.port}',
        ])
        self.assertIn('Local AI is verified and ready for offline use', result.stdout)
        self.assertIn(str(self.port), result.stdout)
        self.assert_server_stopped()

    def test_failed_model_keeps_base_and_stops_owned_server(self):
        result = self.run_helper('y\n', EOTW_TEST_MODEL_STATUS='1')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('Offline search still works', result.stderr)
        self.assertIn('sh local-ai.sh setup', result.stderr)
        self.assertTrue((self.root / 'models').is_dir())
        self.assert_server_stopped()

    def test_unknown_existing_server_is_neither_reused_nor_stopped(self):
        server = subprocess.Popen([str(self.bin / 'ollama'), 'serve'], env=dict(
            self.env, OLLAMA_HOST=f'127.0.0.1:{self.port}'))
        try:
            for _ in range(100):
                with socket.socket() as sock:
                    if sock.connect_ex(('127.0.0.1', self.port)) == 0:
                        break
                time.sleep(0.02)
            result = self.run_helper('y\n')
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('unknown server', result.stderr)
            self.assertIsNone(server.poll(), 'Setup must not stop a server it did not start')
            self.assertFalse(self.receipt.exists())
        finally:
            server.terminate()
            server.wait(timeout=5)

    def test_ollama_install_decline_has_no_download_or_model_store(self):
        empty_path = self.base / 'empty command path'
        empty_path.mkdir()
        executable(empty_path / 'cat', '#!/bin/sh\n/bin/cat "$@"\n')
        env = dict(self.env, PATH=str(empty_path))
        result = subprocess.run(['/bin/sh', str(self.root / 'local-ai.sh'), 'setup'],
                                input='y\nn\n', text=True, capture_output=True,
                                env=env, timeout=15)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('Ollama installation cancelled', result.stdout)
        self.assertFalse((self.root / 'models').exists())
        self.assertFalse(self.receipt.exists())


@unittest.skipUnless(os.name == 'posix', 'requires a POSIX shell for the helper scripts')
class WslBaseHelper(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='wsl base fixture ')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.source = self.base / 'packaged source'
        self.source.mkdir()
        (self.source / 'VERSION').write_text('9.9.9-alpha.1\n')
        (self.source / 'RELEASE_FILES.txt').write_text('VERSION\n')
        shutil.copy2(ROOT / 'local-ai.sh', self.source / 'local-ai.sh')
        (self.source / 'model_setup.py').write_text('# synthetic unused model setup\n')
        executable(self.source / 'launch.sh', '#!/bin/sh\n[ "${1:-}" = doctor ]\n')
        self.receipt = self.base / 'base-install-receipt.txt'
        executable(self.source / 'install.sh', textwrap.dedent('''\
            #!/bin/sh
            set -eu
            printf '%s\\n' "$@" > "$EOTW_TEST_BASE_RECEIPT"
            dest=
            while [ "$#" -gt 0 ]; do
              if [ "$1" = --dest ]; then dest=$2; shift 2; else shift; fi
            done
            mkdir -p "$dest"
            cp "$EOTW_TEST_SOURCE/VERSION" "$dest/VERSION"
            cp "$EOTW_TEST_SOURCE/launch.sh" "$dest/launch.sh"
            cp "$EOTW_TEST_SOURCE/local-ai.sh" "$dest/local-ai.sh"
            cp "$EOTW_TEST_SOURCE/model_setup.py" "$dest/model_setup.py"
        '''))
        self.home = self.base / 'home'
        self.home.mkdir()
        self.bin = self.base / 'fake bin'
        self.bin.mkdir()
        executable(self.bin / 'pdftotext', '#!/bin/sh\nexit 0\n')
        self.env = dict(os.environ,
                        HOME=str(self.home),
                        PATH=str(self.bin) + os.pathsep + '/usr/bin:/bin',
                        PYTHON=sys.executable,
                        EOTW_TEST_BASE_RECEIPT=str(self.receipt),
                        EOTW_TEST_SOURCE=str(self.source))

    def run_setup(self, input_text='\n', env=None):
        return subprocess.run(['sh', str(ROOT / 'windows/setup-wsl.sh'), str(self.source)],
                              input=input_text, text=True, capture_output=True,
                              env=env or self.env, timeout=20)

    def test_clean_base_install_and_rerun_preserve_existing_files(self):
        result = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        destination = self.home / '.local/share/end-of-world-bot/9.9.9-alpha.1'
        self.assertEqual(self.receipt.read_text().splitlines(), [
            '--dest', str(destination), '--mode', 'bot',
        ])
        self.assertEqual((self.home / '.local/share/end-of-world-bot/current').resolve(), destination)
        self.assertIn('Base setup is complete', result.stdout)
        self.assertIn('Local AI skipped', result.stdout)
        sentinel = destination / 'keep.txt'
        sentinel.write_text('synthetic user data\n')
        self.receipt.unlink()
        rerun = self.run_setup()
        self.assertEqual(rerun.returncode, 0, rerun.stdout + rerun.stderr)
        self.assertIn('already installed', rerun.stdout)
        self.assertFalse(self.receipt.exists(), 'Rerun must not reinstall over the existing folder')
        self.assertEqual(sentinel.read_text(), 'synthetic user data\n')

    def test_same_version_beta_install_repairs_only_missing_optional_helpers(self):
        result = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        destination = self.home / '.local/share/end-of-world-bot/9.9.9-alpha.1'
        (destination / 'local-ai.sh').unlink()
        (destination / 'model_setup.py').unlink()
        sentinel = destination / 'keep.txt'
        sentinel.write_text('synthetic user data\n')
        customized_launch = destination / 'launch.sh'
        customized_launch.write_text('#!/bin/sh\n# user customization\n[ "${1:-}" = doctor ]\n')
        self.receipt.unlink()

        repaired = self.run_setup()
        self.assertEqual(repaired.returncode, 0, repaired.stdout + repaired.stderr)
        self.assertIn('Restoring only the missing optional-AI helper: local-ai.sh', repaired.stdout)
        self.assertIn('Restoring only the missing optional-AI helper: model_setup.py', repaired.stdout)
        self.assertEqual((destination / 'local-ai.sh').read_bytes(), (self.source / 'local-ai.sh').read_bytes())
        self.assertEqual((destination / 'model_setup.py').read_bytes(), (self.source / 'model_setup.py').read_bytes())
        self.assertEqual(sentinel.read_text(), 'synthetic user data\n')
        self.assertIn('user customization', customized_launch.read_text())
        self.assertFalse(self.receipt.exists())

        # A later repair/rerun must not replace existing customized helpers.
        for name in ('local-ai.sh', 'model_setup.py'):
            with (destination / name).open('a') as stream:
                stream.write('\n# customized existing helper\n')
        before = {name: (destination / name).read_bytes() for name in ('local-ai.sh', 'model_setup.py')}
        rerun = self.run_setup()
        self.assertEqual(rerun.returncode, 0, rerun.stdout + rerun.stderr)
        self.assertNotIn('Restoring only', rerun.stdout)
        self.assertEqual(before, {name: (destination / name).read_bytes() for name in before})

    def test_missing_prerequisites_decline_does_not_call_package_manager(self):
        executable(self.bin / 'python3', '#!/bin/sh\nexit 1\n')
        apt_receipt = self.base / 'apt-called.txt'
        executable(self.bin / 'apt-get', f'#!/bin/sh\nprintf called > {shlex.quote(str(apt_receipt))}\n')
        result = self.run_setup('\n')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('Setup stopped before changing Linux packages', result.stdout)
        self.assertFalse(apt_receipt.exists())
        self.assertFalse(self.receipt.exists())

    def test_unsupported_package_manager_is_not_a_consent_cancellation(self):
        restricted = self.base / 'restricted command path'
        restricted.mkdir()
        for name in ('sh', 'cat', 'tr'):
            (restricted / name).symlink_to(shutil.which(name))
        executable(restricted / 'python3', '#!/bin/sh\nexit 1\n')
        executable(restricted / 'pdftotext', '#!/bin/sh\nexit 0\n')
        result = self.run_setup('\n', env=dict(self.env, PATH=str(restricted)))
        self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
        self.assertIn('No supported package manager was found', result.stdout)
        self.assertIn('without APT or DNF', result.stdout)
        self.assertNotIn('stopped before changing Linux packages', result.stdout)
        self.assertFalse(self.receipt.exists())

        powershell = (ROOT / 'windows/setup-windows.ps1').read_text()
        self.assertIn('} elseif ($code -eq 3) {', powershell)
        self.assertIn('no supported APT or DNF package manager', powershell)


if __name__ == '__main__':
    unittest.main()
