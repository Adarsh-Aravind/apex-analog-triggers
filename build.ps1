# Builds dist\APEX Analog Triggers.exe (single file, no console window).
# PyInstaller logs to stderr, so success is judged by the exit code, not by stderr output.
Set-Location $PSScriptRoot
$args_ = @('-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed',
           '--name', 'APEX Analog Triggers', '--icon', 'app.ico', '--add-data', 'app.ico;.',
           '--collect-all', 'vgamepad', '--hidden-import', 'hid', 'run.pyw')
& cmd /c "python $($args_ -join ' ' -replace 'APEX Analog Triggers', '"APEX Analog Triggers"') 2>&1"
if ($LASTEXITCODE -ne 0) { Write-Host "Build FAILED ($LASTEXITCODE)"; exit $LASTEXITCODE }
Write-Host "Built: $PSScriptRoot\dist\APEX Analog Triggers.exe"
