#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Domain Değişiklik Kontrolü
--------------------------
Bu script, tanımlı domain(ler)in belirli bir URL/path'ini kontrol eder,
içerik değiştiyse bir dosyaya (ör. domains.txt veya state.json) yazar.
GitHub Actions bu değişikliği commit eder.
"""

import os
import sys
import json
import hashlib
import time
from pathlib import Path

import cloudscraper  # pip install cloudscraper

# ------------------------------------------------------------------
# AYARLAR  ->  # TODO: Kendi domainlerini ve hedef yollarını yaz
# ------------------------------------------------------------------
HEDEFLER = [
    # (isim, url, state_key)
    ("example", "https://example.com/", "example_home"),
    # ("site2",  "https://site2.com/giris", "site2_login"),
]

STATE_FILE = Path("state.json")      # Hash'leri burada tutar
OUTPUT_FILE = Path("domains.txt")    # Değişince buraya yazar (git takip eder)

# ------------------------------------------------------------------
# YARDIMCI FONKSİYONLAR
# ------------------------------------------------------------------
def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[!] state.json okunamadı: {e}")
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def fetch(scraper, url: str) -> str | None:
    try:
        r = scraper.get(url, timeout=30)
        if r.status_code == 200:
            return r.text
        print(f"[!] {url} -> HTTP {r.status_code}")
    except Exception as e:
        print(f"[!] {url} alınamadı: {e}")
    return None


# ------------------------------------------------------------------
# ANA AKIŞ
# ------------------------------------------------------------------
def main() -> int:
    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )

    state = load_state()
    degisenler = []

    for isim, url, key in HEDEFLER:
        print(f"[*] Kontrol: {isim} -> {url}")
        icerik = fetch(scraper, url)
        if icerik is None:
            continue

        yeni_hash = sha256(icerik)
        eski_hash = state.get(key)

        if eski_hash != yeni_hash:
            print(f"    [+] DEĞİŞİKLİK: {isim}")
            degisenler.append((isim, url))
            state[key] = yeni_hash
        else:
            print(f"    [=] Değişiklik yok: {isim}")

        time.sleep(1)  # nazik ol

    # state'i kaydet (hash güncellemeleri)
    save_state(state)

    # Değişen varsa domains.txt'ye yaz (git bunu commit edecek)
    if degisenler:
        satirlar = [f"{isim}\t{url}" for isim, url in degisenler]
        OUTPUT_FILE.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
        print(f"[✓] {len(degisenler)} değişiklik {OUTPUT_FILE} dosyasına yazıldı.")
    else:
        print("[✓] Değişiklik yok, dosya güncellenmedi.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
