#!/usr/bin/env bash
# Render build script for SmartTransport Backend
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt
