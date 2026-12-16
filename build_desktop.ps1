[CmdletBinding()]
param(
    [ValidatePattern('^\d+\.\d+\.\d+(?:-[A-Za-z0-9]+)?$')]
    [string]$Version,
    [string]$BrainUrl,
    [string]$InnoSetupCompiler
)

$ErrorActionPreference = 'Stop'

if ($BrainUrl) {
    $brainOrigin = $null
    if (-not [uri]::TryCreate($BrainUrl, [UriKind]::Absolute, [ref]$brainOrigin) -or
        $brainOrigin.Scheme -ne 'https' -or -not $brainOrigin.Host -or
        $BrainUrl.Trim() -ne $BrainUrl -or $BrainUrl -match '[?#\\]' -or
        $brainOrigin.UserInfo -or $brainOrigin.AbsolutePath -ne '/') {
        throw 'BrainUrl must be an HTTPS origin, such as https://brain.example.com.'
    }
    $BrainUrl = $brainOrigin.GetLeftPart([UriPartial]::Authority)
}

if (-not $InnoSetupCompiler) {
    $compilerOnPath = Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $uninstallKeys = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    $innoLocations = Get-ItemProperty $uninstallKeys -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -like 'Inno Setup*' -and $_.InstallLocation } |
        ForEach-Object { Join-Path $_.InstallLocation 'ISCC.exe' }
    $InnoSetupCompiler = @($compilerOnPath.Source) + @($innoLocations) |
        Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } |
        Select-Object -First 1
}
if (-not $InnoSetupCompiler -or -not (Test-Path -LiteralPath $InnoSetupCompiler -PathType Leaf)) {
    throw 'ISCC.exe was not found. Pass its full path with -InnoSetupCompiler.'
}
$InnoSetupCompiler = (Resolve-Path -LiteralPath $InnoSetupCompiler).Path

$desktop = Join-Path $PSScriptRoot 'desktop'
$output = Join-Path $desktop 'dist'
$python = $env:TONGYU_DESKTOP_PYTHON
if (-not $python) {
    $python = Join-Path $desktop '.venv\Scripts\python.exe'
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Desktop Python was not found. Create desktop\.venv with Python x64 or set TONGYU_DESKTOP_PYTHON.'
}

$pythonArchitecture = & $python -c 'import sysconfig; print(sysconfig.get_platform())'
if ($LASTEXITCODE -ne 0 -or $pythonArchitecture -ne 'win-amd64') {
    throw 'The Windows desktop installer requires an x64 Python interpreter.'
}

& $python -m pip install --disable-pip-version-check -r (Join-Path $desktop 'requirements.txt') 'PyInstaller>=6.16,<7'
if ($LASTEXITCODE -ne 0) {
    throw 'Installing desktop build dependencies failed.'
}

$workDir = Join-Path $output 'pyinstaller'
New-Item -ItemType Directory -Path $workDir -Force | Out-Null
$brainConfig = Join-Path $workDir 'brain-url.txt'
[IO.File]::WriteAllText($brainConfig, $BrainUrl)

& $python -m PyInstaller --noconfirm --onedir --windowed --name TongyuDesktop `
    --distpath $output --workpath $workDir --specpath $workDir --paths $desktop `
    --add-data "${brainConfig}:." (Join-Path $desktop 'packaging\launch_desktop.py')
if ($LASTEXITCODE -ne 0) {
    throw 'PyInstaller build failed.'
}

$compilerArguments = @()
if ($Version) {
    $compilerArguments += "/DAppVersion=$Version"
}
$compilerArguments += Join-Path $desktop 'packaging\TongyuDesktop.iss'
& $InnoSetupCompiler @compilerArguments
if ($LASTEXITCODE -ne 0) {
    throw 'Inno Setup compilation failed.'
}
