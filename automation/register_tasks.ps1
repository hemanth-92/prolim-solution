<#
Registers (or removes) the Windows scheduled tasks that run the scraper for all clients.

  .\automation\register_tasks.ps1                 # daily at 07:00, weekly on Monday at 07:30
  .\automation\register_tasks.ps1 -DailyAt 06:00
  .\automation\register_tasks.ps1 -Remove

Tasks run as the current user, only while that user is logged on, and catch up
after a missed start (laptop was off or asleep). When both start close together, the
later one waits for the earlier one (run_scrape.ps1 runs one at a time), so the time
limit covers a wait of up to 2 hours plus its own run.
#>
param(
    [string]$DailyAt = "07:00",
    [string]$WeeklyAt = "07:30",
    [string]$WeeklyDay = "Monday",
    [switch]$Remove
)

$names = @{ daily = "CI Scraper - daily"; weekly = "CI Scraper - weekly" }

if ($Remove) {
    foreach ($name in $names.Values) {
        if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $name -Confirm:$false
            Write-Output "Removed: $name"
        }
    }
    exit 0
}

$script = Join-Path $PSScriptRoot "run_scrape.ps1"
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew

$triggers = @{
    daily  = New-ScheduledTaskTrigger -Daily -At $DailyAt
    weekly = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $WeeklyDay -At $WeeklyAt
}

foreach ($frequency in @("daily", "weekly")) {
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument ("-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"{0}`" -Frequency {1}" -f $script, $frequency)
    Register-ScheduledTask -TaskName $names[$frequency] -Action $action -Trigger $triggers[$frequency] `
        -Settings $settings -Description "Competitive-intelligence scraper, $frequency sources, all clients" -Force | Out-Null
    Write-Output ("Registered: {0}" -f $names[$frequency])
}
