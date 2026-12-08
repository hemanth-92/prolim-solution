<#
Runs the scraper for every client config (or one client), then loads the output into
Snowflake, appending everything to a dated log.

  .\automation\run_scrape.ps1 -Frequency daily
  .\automation\run_scrape.ps1 -Frequency weekly -Client dishtv
  .\automation\run_scrape.ps1 -LocalOnly            # skip the Snowflake load

Scraping always writes local JSON lines first; the Snowflake load (sf-load) runs after
and skips runs already loaded, so a Snowflake outage never blocks scraping and the
next run catches up.

After a successful load, new rows are scored with Cortex AI (sf-enrich; skip with
-NoEnrich), then data-quality checks run (sf-check); warnings are logged only.

Exit code: 0 = all ok, 1 = a source, the Snowflake load or an error-level check failed,
2 = config or setup error.
#>
param(
    [string]$Frequency = "daily",
    [string]$Client = "",
    [switch]$LocalOnly,
    [switch]$NoEnrich
)

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "Virtualenv not found at $python"
    exit 2
}

$logDir = Join-Path $root "data\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir ("{0}.log" -f (Get-Date -Format "yyyy-MM-dd"))
$outTmp = Join-Path $logDir "_stdout.tmp"
$errTmp = Join-Path $logDir "_stderr.tmp"

if ($Client) { $target = "--client $Client" } else { $target = "--all" }

$env:PYTHONPATH = Join-Path $root "src"
$env:PYTHONIOENCODING = "utf-8"

function Invoke-CiScraper([string]$arguments) {
    $proc = Start-Process -FilePath $python -ArgumentList "-m ci_scraper -v $arguments" `
        -WorkingDirectory $root -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $outTmp -RedirectStandardError $errTmp
    foreach ($tmp in @($errTmp, $outTmp)) {
        if (Test-Path $tmp) {
            Get-Content $tmp -Encoding utf8 | Add-Content -Path $log -Encoding utf8
            Remove-Item $tmp -Confirm:$false
        }
    }
    return $proc.ExitCode
}

Add-Content -Path $log -Encoding utf8 -Value ("`n===== {0}  frequency={1}  target={2} =====" -f (Get-Date -Format "s"), $Frequency, $target)
$exitCode = Invoke-CiScraper "run $target --frequency $Frequency"

if (-not $LocalOnly -and $exitCode -ne 2) {
    Add-Content -Path $log -Encoding utf8 -Value "----- loading into Snowflake -----"
    $loadExit = Invoke-CiScraper "sf-load $target"
    if ($loadExit -ne 0) { $exitCode = [Math]::Max($exitCode, 1) }

    if ($loadExit -eq 0 -and -not $NoEnrich) {
        Add-Content -Path $log -Encoding utf8 -Value "----- AI enrichment (Cortex) -----"
        $enrichExit = Invoke-CiScraper "sf-enrich"
        if ($enrichExit -ne 0) { $exitCode = [Math]::Max($exitCode, 1) }
    }

    if ($loadExit -eq 0) {
        Add-Content -Path $log -Encoding utf8 -Value "----- data-quality checks -----"
        $checkExit = Invoke-CiScraper "sf-check"
        if ($checkExit -ne 0) { $exitCode = [Math]::Max($exitCode, 1) }
    }
}

Add-Content -Path $log -Encoding utf8 -Value ("===== finished {0}  exit={1} =====" -f (Get-Date -Format "s"), $exitCode)
exit $exitCode
