#!/bin/bash
pkill -f "python3 main_v2.py" 2>/dev/null || true
sleep 1
exec python3 main_v2.py
