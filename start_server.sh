#!/bin/bash

# Log startup
echo "Starting VisualStruct HD with worker protection..."

# Create necessary directories
mkdir -p uploads temp/uploads logs/debug_images

# Start Gunicorn with optimized settings for worker protection
# --timeout 120: Increase worker timeout to 120 seconds
# --worker-class gthread: Use threaded workers for better file handling
# --workers 2: Use 2 worker processes for load balancing
# --log-level info: Provide informative logs
exec gunicorn \
  --bind 0.0.0.0:5000 \
  --timeout 120 \
  --worker-class gthread \
  --workers 2 \
  --log-level info \
  --reuse-port \
  --reload \
  "main:app"