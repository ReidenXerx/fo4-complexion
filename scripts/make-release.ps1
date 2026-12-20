<#
.SYNOPSIS
  Packs a release archive of Complexion: the Data layout with a FOMOD installer, ready for a mod manager.

.DESCRIPTION
  Assembles build\dist\Complexion-<version>\ from the built and generated files, checks each is there and fresh,
  writes the installer (tools\fomod_pack.py, the house FOMOD standard) and zips it to
  build\dist\Complexion-<version>.zip. It does NOT publish anything: uploading is the owner's act, always.

  Run first: scripts\build-plugin.ps1, scripts\build-papyrus.ps1, python tools\paint\make_marks.py,
  python tools\make_data.py, python tools\make_esp.py data\Complexion.esp.

  ASCII only. Windows PowerShell 5.1 reads a BOM-less UTF-8 script as ANSI.
#>
[CmdletBinding()]
param([string] $Config = 'Release')

$ErrorActionPreference = 'Stop'
$root    = Split-Path -Parent $PSScriptRoot
$version = (Get-Content (Join-Path $root 'VERSION') -Raw).Trim()
$dist    = Join-Path $root 'build\dist'
$out     = Join-Path $dist "Complexion-$version"
$zip     = Join-Path $dist "Complexion-$version.zip"

$files = [ordered]@{
    'F4SE\Plugins\Complexion.dll'            = "build\$Config\Complexion.dll"
    'F4SE\Plugins\Complexion\profiles.json'  = 'data\F4SE\Plugins\Complexion\profiles.json'
    'F4SE\Plugins\Complexion\tags.json'      = 'data\F4SE\Plugins\Complexion\tags.json'
    'F4SE\Plugins\Complexion\README.md'      = 'README.md'
    'F4SE\Plugins\Complexion\LICENSE'        = 'LICENSE'
    'Scripts\Complexion\Bridge.pex'          = 'build\papyrus\Complexion\Bridge.pex'
    'Scripts\Complexion\DLL.pex'             = 'build\papyrus\Complexion\DLL.pex'
    'Scripts\Complexion\Persona.pex'              = 'build\papyrus\Complexion\Persona.pex'
    'Scripts\Complexion\API.pex'              = 'build\papyrus\Complexion\API.pex'
    'Complexion.esp'                         = 'data\Complexion.esp'
    'MCM\Config\Complexion\config.json'      = 'data\MCM\Config\Complexion\config.json'
    'MCM\Config\Complexion\settings.ini'     = 'data\MCM\Config\Complexion\settings.ini'
    'MCM\Config\Complexion\keybinds.json'    = 'data\MCM\Config\Complexion\keybinds.json'
    'Interface\ComplexionMenu.swf'            = 'build\interface\ComplexionMenu.swf'
    'F4SE\Plugins\Complexion\thumbs.json'    = 'data\F4SE\Plugins\Complexion\thumbs.json'
    # The in-game manual for Wiki Framework (Nexus 112143); without it the file does nothing.
    'WikiFramework\Complexion.json'          = 'data\WikiFramework\Complexion.json'
}
foreach ($tree in 'Textures\Overlays\Complexion', 'Textures\Complexion', 'Materials\Overlays\Complexion', 'F4SE\Plugins\F4EE\Overlays\Complexion.esp', 'F4SE\Plugins\F4EE\Tints\Complexion.esp', 'F4SE\Plugins\RobCo_Patcher\race') {
    Get-ChildItem (Join-Path $root "data\$tree") -File -Recurse | ForEach-Object {
        $files[$_.FullName.Substring((Join-Path $root 'data').Length + 1)] = $_.FullName.Substring($root.Length + 1)
    }
}

& python (Join-Path $root 'tools\make_esp.py') --check (Join-Path $root 'data\Complexion.esp')
if ($LASTEXITCODE) { throw 'Complexion.esp is refused' }
$dll = Get-Item (Join-Path $root "build\$Config\Complexion.dll")
$newest = Get-ChildItem (Join-Path $root 'src') -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($newest.LastWriteTime -gt $dll.LastWriteTime) { throw "Complexion.dll is older than src\$($newest.Name): run scripts\build-plugin.ps1" }
# The window (C-19): its movie newer than every .as, and its pictures of the build the index names.
$swf = Get-Item (Join-Path $root 'build\interface\ComplexionMenu.swf') -ErrorAction SilentlyContinue
$as = Get-ChildItem (Join-Path $root 'interface\src') -Filter *.as | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $swf -or $as.LastWriteTime -gt $swf.LastWriteTime) { throw "ComplexionMenu.swf is missing or older than $($as.Name): run scripts\build-interface.ps1" }
# Every overlay texture decoded against its painting: no patch around a mark, untouched skin exactly x1 (0.1.2).
& python (Join-Path $root 'tools\paint\check_encoding.py')
if ($LASTEXITCODE) { throw 'an overlay texture is off its painting: see tools\paint\check_encoding.py' }
# The shipped tags are the ones the build made: tools\make_data.py copies build\tags.json, and run before the build it
# shipped tags without the new fields (twice, 2026-10-04).
& python -c "import json,sys; a=json.load(open(sys.argv[1],encoding='utf-8')); b=json.load(open(sys.argv[2],encoding='utf-8')); sys.exit(0 if a==b else 1)" (Join-Path $root 'build\tags.json') (Join-Path $root 'data\F4SE\Plugins\Complexion\tags.json')
if ($LASTEXITCODE) { throw 'the shipped tags.json is not the build''s: run python tools\make_data.py after scripts\build-plugin.ps1' }
# And the shipped profiles.json is data\profiles.json as make_data resolves it (faction ids aside).
& python -c "import json,sys; a=json.load(open(sys.argv[1],encoding='utf-8')); b=json.load(open(sys.argv[2],encoding='utf-8')); strip=lambda d: {k: v for k, v in d.items() if k != 'factions' and k != 'forms'}; same=lambda x,y: strip(x)==strip(y) and [f[1] for f in x.get('factions',[])]==[f[1] for f in y.get('factions',[])]; ok=all(same(a['groups'][g],b['groups'].get(g,{})) for g in a['groups']) and {k:v for k,v in a.items() if k not in ('groups','hair_colours','characters')}=={k:v for k,v in b.items() if k not in ('groups','hair_colours','characters')} and a['hair_colours']['accept']==b['hair_colours']['accept'] and all(strip(a['characters'][c])==strip(b['characters'].get(c,{})) for c in a['characters']); sys.exit(0 if ok else 1)" (Join-Path $root 'data\profiles.json') (Join-Path $root 'data\F4SE\Plugins\Complexion\profiles.json')
if ($LASTEXITCODE) { throw 'the shipped profiles.json is not data\profiles.json: run python tools\make_data.py' }
$thumbs = Get-Content (Join-Path $root 'data\F4SE\Plugins\Complexion\thumbs.json') -Raw | ConvertFrom-Json
foreach ($sex in 'Female', 'Male') {
    if (-not (Test-Path (Join-Path $root "data\Textures\Complexion\Thumbs$($sex)_$($thumbs.build)_0.dds"))) {
        throw "no $sex picture atlas of build $($thumbs.build): run python tools\paint\thumbs.py"
    }
}

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
if (Test-Path $zip) { Remove-Item $zip -Force }
foreach ($dest in $files.Keys) {
    $src = Join-Path $root $files[$dest]
    if (-not (Test-Path $src)) { throw "missing $($files[$dest])" }
    $to = Join-Path $out $dest
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $to) | Out-Null
    Copy-Item $src $to
}
# The compiled scripts without this machine's paths in them.
& python (Join-Path $root 'scripts\strip-pex.py') (Join-Path $out 'Scripts') 'Complexion'
if ($LASTEXITCODE) { throw 'strip-pex failed' }
# Looks built but not yet approved stay out of the zip (tools\release_hold.py says which and why).
& python (Join-Path $root 'tools\release_hold.py') $out
if ($LASTEXITCODE) { throw 'a held look is still in the release (tools\release_hold.py)' }

# The overlay textures go into one archive, "Complexion - Textures.ba2", which the game loads with Complexion.esp
# (alasdairn 12-20, asked by RowanSkie). They are ~96% empty skin, so zlib takes 4.6 GB loose to ~180 MB on disk.
# BSArch's -fo4dds writes a version 1 archive, the one old-gen reads; next-gen and AE read it too. The window's
# picture atlases (Textures\Complexion) and the materials stay loose: Scaleform's img:// loads and the material
# files are tiny, so nothing gains from moving them and nothing can break.
$bsarch = 'D:\bsarch\BSArch.exe'
if (-not (Test-Path $bsarch)) { throw "no BSArch at $bsarch" }
$stage = Join-Path $dist "ba2-stage-$version"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path (Join-Path $stage 'Textures') | Out-Null
Move-Item (Join-Path $out 'Textures\Overlays') (Join-Path $stage 'Textures\Overlays')
$packed = @(Get-ChildItem $stage -File -Recurse).Count
$ba2 = Join-Path $out 'Complexion - Textures.ba2'
& $bsarch pack $stage $ba2 -fo4dds -z -share | Out-Null
if ($LASTEXITCODE -or -not (Test-Path $ba2)) { throw 'BSArch failed to pack the overlay textures' }
# Version 1, DX10, and every file in it: read from the archive's own header.
& python -c "import struct,sys; h=open(sys.argv[1],'rb').read(24); m,v,t,n=struct.unpack('<4sI4sI',h[:16]); ok=m==b'BTDX' and v==1 and t==b'DX10' and n==int(sys.argv[2]); print('ba2 v%d %s %d files (packed %s)' % (v,t.decode(),n,sys.argv[2])); sys.exit(0 if ok else 1)" $ba2 $packed
if ($LASTEXITCODE) { throw 'the texture archive is not a version 1 DX10 archive of every overlay texture' }
Remove-Item $stage -Recurse -Force
if (-not @(Get-ChildItem (Join-Path $out 'Textures') -Recurse -File).Count) { Remove-Item (Join-Path $out 'Textures') -Recurse -Force }

& python (Join-Path $root 'tools\fomod_pack.py') $out $version
if ($LASTEXITCODE) { throw 'the installer does not validate (tools\fomod_pack.py)' }

# Zipped by Python, streaming: Compress-Archive held the whole 4.6 GB in memory and died at capped-run's 8 GB cap
# (0.1.11), and Get-FileHash fails under capped-run's Windows PowerShell.
& python -c "import hashlib,pathlib,sys,zipfile; src=pathlib.Path(sys.argv[1]); z=pathlib.Path(sys.argv[2]); f=zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=6); [f.write(p,p.relative_to(src).as_posix()) for p in sorted(src.rglob('*')) if p.is_file()]; f.close(); h=hashlib.sha256(); fh=open(z,'rb'); [h.update(b) for b in iter(lambda: fh.read(1<<20), b'')]; print('packed %s  %d bytes  sha256 %s' % (z, z.stat().st_size, h.hexdigest()))" $out $zip
if ($LASTEXITCODE) { throw 'zipping failed' }
Write-Host 'Nothing was uploaded.'
