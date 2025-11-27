# Start the server
$job = Start-Job -ScriptBlock {
    Set-Location $using:PWD
    python -m uvicorn main:app --host 127.0.0.1 --port 8000
}

Start-Sleep -Seconds 8

# Test the server
python test_server.py

# Cleanup
Stop-Job $job
Remove-Job $job

