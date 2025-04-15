#!/bin/bash

# Log startup
echo "Starting VisualStruct HD with enhanced worker protection..."

# Create necessary directories
mkdir -p uploads temp/uploads logs/debug_images

# Set environment variables for larger connection buffers
export GUNICORN_BUFFER_SIZE=65536
export GUNICORN_MAX_REQUESTS=50
export GUNICORN_MAX_REQUESTS_JITTER=5

# Start Gunicorn with significantly enhanced settings for worker protection
# --timeout 300: Increase worker timeout to 300 seconds (5 minutes) for large uploads
# --worker-class gthread: Use threaded workers for better file handling
# --threads 4: Use 4 threads per worker for concurrent processing
# --workers 1: Use single worker with multiple threads to prevent memory issues
# --max-requests: Restart workers after handling this many requests to prevent memory leaks
# --max-requests-jitter: Add randomness to restarts to prevent all workers restarting at once
# --worker-tmp-dir /dev/shm: Use shared memory for temporary files to improve speed
# --log-level info: Provide informative logs
# --limit-request-line 8190: Increase request line buffer size
# --limit-request-fields 100: Allow more HTTP fields
# --limit-request-field_size 8190: Increase field size limits

# Check if gunicorn is already running and kill it if it is
pkill -f gunicorn || true
sleep 1

exec gunicorn \
  --bind 0.0.0.0:5000 \
  --timeout 300 \
  --worker-class gthread \
  --threads 4 \
  --workers 1 \
  --max-requests $GUNICORN_MAX_REQUESTS \
  --max-requests-jitter $GUNICORN_MAX_REQUESTS_JITTER \
  --worker-tmp-dir /dev/shm \
  --log-level info \
  --limit-request-line 8190 \
  --limit-request-fields 100 \
  --limit-request-field_size 8190 \
  --graceful-timeout 60 \
  --keep-alive 5 \
  --reuse-port \
  --preload \
  --reload \
  "main:app"