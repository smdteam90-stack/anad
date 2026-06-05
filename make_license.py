#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, os, secrets
from datetime import date, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
LICENSE_FILE = os.path.join(BASE, "licenses.json")

def load():
    try:
        with open(LICENSE_FILE) as f: return json.load(f)
    except: return {}

def save(d):
    with open(LICENSE_FILE, "w") as f: json.dump(d, f, ensure_ascii=False, indent=2)

print("="*40)
print("🔑 ساخت لایسنس ربات روبیکا")
print("="*40)
print("1. لایسنس ۱ ماهه")
print("2. لایسنس ۳ ماهه")
print("3. لایسنس ۶ ماهه")
print("4. لایسنس ۱ ساله")
print("5. لایسنس دلخواه")

choice = input("انتخاب: ").strip()
days_map = {"1":30,"2":90,"3":180,"4":365}

if choice in days_map:
    days = days_map[choice]
elif choice == "5":
    days = int(input("چند روز: "))
else:
    print("انتخاب نامعتبر"); exit()

code = "RBT-" + secrets.token_hex(4).upper()
expires = (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")

licenses = load()
licenses[code] = {"expires":expires,"phone":"","created":date.today().strftime("%Y-%m-%d")}
save(licenses)

print()
print("="*40)
print(f"✅ لایسنس ساخته شد!")
print(f"🔑 کد: {code}")
print(f"📅 انقضا: {expires} ({days} روز)")
print("="*40)
