# Makefile - common developer commands
.PHONY: help install pip-install npm-install migrate run-backend run-frontend dev clean

help:
	@echo "Available targets: install, pip-install, npm-install, migrate, run-backend, run-frontend, dev, clean"

install: pip-install npm-install

pip-install:
	@echo "Installing Python dependencies..."
	pip install -r requirements.txt

npm-install:
	@echo "Installing frontend dependencies..."
	npm install

migrate:
	@echo "Running Django migrations..."
	python manage.py migrate

run-backend:
	@echo "Starting Django development server..."
	python manage.py runserver

run-frontend:
	@echo "Starting frontend dev server..."
	npm run dev

dev: install migrate run-backend

clean:
	@echo "Cleaning pycache and build artifacts..."
	-find . -type d -name "__pycache__" -exec rm -rf {} + || true
	-find . -type f -name "*.pyc" -delete || true
	-rm -f *.sqlite3 *.log || true

