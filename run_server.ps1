
# Start the server
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --limit-request-body-size 314572800
