param([string]$file)
$env:PYTHONPATH="C:\Users\Marcin\Desktop\moj-ai\.venv\Lib\site-packages;C:\Users\Marcin\Desktop\moj-ai"
& 'C:\Python315\python.exe' -m $file $args
exit $LASTEXITCODE
