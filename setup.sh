#!/bin/bash
# Setup script for ODC Document Processing Service

set -e

echo "Setting up ODC Document Processing Service..."

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install CPU worker dependencies
echo "Installing CPU worker dependencies..."
cd cpu-worker
pip install -r requirements.txt

# Download spaCy model
echo "Downloading spaCy Dutch model..."
python -m spacy download nl_core_news_lg

cd ..

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from example..."
    cp .env.example .env
    echo "Please edit .env to configure your environment"
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env to configure MinIO and ClickHouse"
echo "2. Create ClickHouse tables: clickhouse-client < schema.sql"
echo "3. Start CPU worker: cd cpu-worker && docker-compose up"
echo ""
