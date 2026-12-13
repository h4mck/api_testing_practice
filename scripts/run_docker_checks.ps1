param([switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
$taskProject = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $taskProject
$taskComparison = 'docker-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
$env:COMPARISON_ID = $taskComparison
$taskOutput = Join-Path $taskProject 'artifacts'
New-Item -ItemType Directory -Path $taskOutput -Force | Out-Null
$taskLog = Join-Path $taskOutput ($taskComparison + '.log')

function Invoke-PracticeCompose {
    param([string[]]$TaskArguments)
    & docker compose @TaskArguments 2>&1 | Tee-Object -FilePath $taskLog -Append
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed with exit code $LASTEXITCODE" }
}

if (-not $SkipBuild) { Invoke-PracticeCompose -TaskArguments @('build') }
Invoke-PracticeCompose -TaskArguments @('up','-d','--wait','db')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests')
Invoke-PracticeCompose -TaskArguments @('run','--rm','java-tests')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','ruff','check','src','quality','scripts')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','coverage','run','--append','--branch','--source=src/api','-m','pytest','quality','-q','--junitxml=/artifacts/python/quality.xml')
Invoke-PracticeCompose -TaskArguments @('run','--rm','-e','AUDIT_KIND=diagnostic','python-tests','python','scripts/verify_result_pipeline.py')
Invoke-PracticeCompose -TaskArguments @('run','--rm','java-tests','sh','-c','mvn -B -ntp -Djacoco.destFile=/artifacts/java/coverage.exec -Djacoco.dataFile=/artifacts/java/coverage.exec verify && mkdir -p /artifacts/java/quality && cp target/surefire-reports/TEST-*.xml /artifacts/java/quality/ && cp -r target/site/jacoco /artifacts/java/quality/')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','coverage','report')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','coverage','xml','-o','/artifacts/python/coverage.xml')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','python','scripts/verify_database.py')
Invoke-PracticeCompose -TaskArguments @('run','--rm','python-tests','python','scripts/report_quality.py')
Write-Output "Verified comparison: $taskComparison. PostgreSQL remains available through docker compose exec db."
