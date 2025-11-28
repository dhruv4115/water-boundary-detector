# Script to push code to GitHub
# Usage: .\push_to_github.ps1 -RepoUrl "https://github.com/USERNAME/REPO.git"

param(
    [Parameter(Mandatory=$true)]
    [string]$RepoUrl
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Pushing to GitHub" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if remote already exists
$existingRemote = git remote get-url origin 2>$null
if ($existingRemote) {
    Write-Host "Remote 'origin' already exists: $existingRemote" -ForegroundColor Yellow
    $update = Read-Host "Update it? (y/n)"
    if ($update -eq 'y') {
        git remote set-url origin $RepoUrl
        Write-Host "[OK] Remote updated" -ForegroundColor Green
    } else {
        Write-Host "Using existing remote" -ForegroundColor Yellow
    }
} else {
    git remote add origin $RepoUrl
    Write-Host "[OK] Remote added: $RepoUrl" -ForegroundColor Green
}

# Ensure we're on main branch
git branch -M main

Write-Host ""
Write-Host "Pushing to GitHub..." -ForegroundColor Yellow
Write-Host "You may be prompted for GitHub credentials" -ForegroundColor Yellow
Write-Host ""

try {
    git push -u origin main
    Write-Host ""
    Write-Host "[SUCCESS] Code pushed to GitHub!" -ForegroundColor Green
    Write-Host "Repository: $RepoUrl" -ForegroundColor Cyan
} catch {
    Write-Host ""
    Write-Host "[ERROR] Push failed: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "Troubleshooting:" -ForegroundColor Yellow
    Write-Host "1. Make sure the repository exists on GitHub" -ForegroundColor White
    Write-Host "2. Check your authentication (Personal Access Token or SSH)" -ForegroundColor White
    Write-Host "3. Verify the repository URL is correct" -ForegroundColor White
}

