<#
.SYNOPSIS
  Builds the internal Windows package with the production upload key embedded.
.DESCRIPTION
  Reads COOKIE_UPLOAD_API_KEY from the production server over SSH (alias f-2api) into a temporary
  file, publishes a self-contained single-file exe, then deletes the temporary file.
  The key is never printed or written into the repository. The resulting exe contains the key:
  distribute it to authorized colleagues only.
#>
param(
    [string]$SshHost = 'f-2api',
    [string]$OutputDir = (Join-Path $PSScriptRoot '..\..\outputs')
)
$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'CookieSync.csproj'
$keyFile = Join-Path ([IO.Path]::GetTempPath()) ('upload-' + [guid]::NewGuid().ToString('N') + '.key')
$publishDir = Join-Path ([IO.Path]::GetTempPath()) ('1688sync-publish-' + [guid]::NewGuid().ToString('N'))
try {
    $line = ssh -o BatchMode=yes $SshHost 'grep ^COOKIE_UPLOAD_API_KEY= /etc/1688imagesearch/app.env'
    if ($LASTEXITCODE -ne 0 -or @($line).Count -ne 1) { throw 'Could not read COOKIE_UPLOAD_API_KEY from the server.' }
    $key = ($line -replace '^COOKIE_UPLOAD_API_KEY=', '').Trim().Trim('"', "'")
    Remove-Variable line
    if ($key.Length -lt 16) {
        throw 'Could not read COOKIE_UPLOAD_API_KEY from the server.'
    }
    [IO.File]::WriteAllText($keyFile, $key)
    Remove-Variable key

    dotnet publish $project -c Release -o $publishDir -p:UploadKeyFile=$keyFile -nologo -v:q
    if ($LASTEXITCODE -ne 0) { throw 'dotnet publish failed.' }

    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
    $exeName = '1688' + [char]0x8D26 + [char]0x53F7 + [char]0x540C + [char]0x6B65 + '-internal.exe'
    $target = Join-Path (Resolve-Path $OutputDir) $exeName
    Copy-Item -LiteralPath (Join-Path $publishDir '1688CookieSync.exe') -Destination $target -Force
    Write-Output "Built: $target"
}
finally {
    if (Test-Path -LiteralPath $keyFile) { Remove-Item -LiteralPath $keyFile -Force }
    if (Test-Path -LiteralPath $publishDir) { Remove-Item -LiteralPath $publishDir -Recurse -Force }
    # obj/ caches the embedded resource; remove it so the key does not linger in the build tree.
    $obj = Join-Path $PSScriptRoot 'obj'
    if (Test-Path -LiteralPath $obj) { Remove-Item -LiteralPath $obj -Recurse -Force }
    $bin = Join-Path $PSScriptRoot 'bin'
    if (Test-Path -LiteralPath $bin) { Remove-Item -LiteralPath $bin -Recurse -Force }
}
