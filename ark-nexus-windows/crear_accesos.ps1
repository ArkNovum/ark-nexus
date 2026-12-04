param([string]$Dest)
$ws = New-Object -ComObject WScript.Shell
$dirs = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))
foreach ($dir in $dirs) {
    if (-not (Test-Path $dir)) { continue }
    $lnk = $ws.CreateShortcut((Join-Path $dir 'ARK NEXUS.lnk'))
    $lnk.TargetPath = Join-Path $Dest 'venv\Scripts\pythonw.exe'
    $lnk.Arguments = '"' + (Join-Path $Dest 'app\run.py') + '"'
    $lnk.WorkingDirectory = Join-Path $Dest 'app'
    $lnk.IconLocation = (Join-Path $Dest 'app\assets\icon.ico')
    $lnk.Description = 'ARK NEXUS - Contabilidad personal y de negocio'
    $lnk.Save()
}
