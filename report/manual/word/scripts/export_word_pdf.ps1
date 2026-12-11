# Export with Microsoft Word for Windows, including heading bookmarks.
param(
    [string] $InputFile = (Join-Path $PSScriptRoot '..\..\dist\Chatbot-RSI-Lab-Manual.docx'),
    [string] $OutputFile = (Join-Path $PSScriptRoot '..\..\dist\Chatbot-RSI-Lab-Manual.pdf')
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $InputFile).ProviderPath
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputFile)
$directory = [System.IO.Path]::GetDirectoryName($target)
[System.IO.Directory]::CreateDirectory($directory) | Out-Null
$temporary = Join-Path $directory (([guid]::NewGuid()).ToString() + '.pdf')
$word = $null
$document = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open($source, $false, $true)
    # PDF (17), print quality (0), all pages (0), content (0), headings (1).
    $document.ExportAsFixedFormat($temporary, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
    Move-Item -LiteralPath $temporary -Destination $target -Force
}
finally {
    if ($null -ne $document) { $document.Close(0) }
    if ($null -ne $word) { $word.Quit() }
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
