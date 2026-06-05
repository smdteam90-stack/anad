#!/usr/bin/env python3
import subprocess, sys, os
BASE = os.path.dirname(os.path.abspath(__file__))
print("="*40)
print("🤖 ربات روبیکا")
print("📱 http://localhost:5000")
print("Ctrl+C برای خروج")
print("="*40)
os.chdir(BASE)
try:
    subprocess.run([sys.executable, "server.py"])
except KeyboardInterrupt:
    print("\n👋 خروج")
