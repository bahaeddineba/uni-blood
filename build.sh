#!/usr/bin/env bash
# Render.com build script for UNI BLOOD
set -o errexit

echo "📦 Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo "📁 Collecting static files..."
python manage.py collectstatic --noinput

echo "🗄️ Running database migrations..."
python manage.py migrate --noinput

echo "🏗️ Initializing system data (University, Campuses, Faculties, Admin)..."
python manage.py init_system

echo "✅ Build complete — UNI BLOOD is ready!"
