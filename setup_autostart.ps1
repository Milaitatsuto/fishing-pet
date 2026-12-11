$startupDir = [Environment]::GetFolderPath('Startup')
if ([string]::IsNullOrWhiteSpace($startupDir)) {
    $startupDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'
}
$shortcutPath = Join-Path $startupDir '2048桌边组件.lnk'
$targetPath = Join-Path $PSScriptRoot 'launch_widget.vbs'

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetPath
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = '2048 桌边小组件'
$shortcut.Save()

Write-Output "Created: $shortcutPath"
