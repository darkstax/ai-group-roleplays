#!/bin/bash
set -e

echo "Building frontend..."
cd frontend
npm run build
cd ..

echo "Building Docker image..."
docker compose build

echo "Done! Run 'docker compose up -d' to start."
