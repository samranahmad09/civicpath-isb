param([string]$Docx = "$PSScriptRoot\AI3001_Iteration1_CivicPath-ISB_Report.docx")
$pdf = [System.IO.Path]::ChangeExtension($Docx, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($Docx)
    foreach ($t in $doc.TablesOfContents) { $t.Update() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)
    Write-Output ("pages: " + $doc.ComputeStatistics(2))
    $doc.Close()
} finally {
    $word.Quit()
}
Write-Output "written $pdf"
