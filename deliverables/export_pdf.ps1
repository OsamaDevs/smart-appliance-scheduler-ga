# Export the report and slides to PDF with the installed Microsoft Office.
# Run from the repository root:  powershell -File deliverables\export_pdf.ps1
$dir = Join-Path (Get-Location) "deliverables"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$doc = $word.Documents.Open((Join-Path $dir "CS3501_Report_A1.docx"))
$doc.SaveAs([ref](Join-Path $dir "CS3501_Report_A1.pdf"), [ref]17)
$doc.Close()
$word.Quit()

$ppt = New-Object -ComObject PowerPoint.Application
$pres = $ppt.Presentations.Open((Join-Path $dir "CS3501_Slides_A1.pptx"), $true, $false, $false)
$pres.SaveAs((Join-Path $dir "CS3501_Slides_A1.pdf"), 32)
$pres.Close()
$ppt.Quit()
Write-Output "PDFs written to $dir"
