#!/bin/bash
# MindTrace startup script

echo "🌿 Starting MindTrace Mental Health Tracker..."
echo ""

# Check if inside the right directory
if [ ! -f "app.py" ]; then
    cd mental_health_tracker 2>/dev/null || { echo "❌ Run this from the mental_health_tracker directory"; exit 1; }
fi

# Install deps if needed
if ! python -c "import flask" 2>/dev/null; then
    echo "📦 Installing dependencies..."
    pip install -r requirements.txt -q
fi

echo "✅ Starting Flask on http://localhost:5000"
echo "   Press Ctrl+C to stop"
echo ""
python app.py
