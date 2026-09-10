# ! Bu araç @keyiflerolsun tarafından | @KekikAkademi için yazılmıştır.

try:
    from Kekik.cli import konsol
except ImportError:
    class _Konsol:
        @staticmethod
        def log(msg):
            print(msg)
        @staticmethod
        def print(msg):
            print(msg)
    konsol = _Konsol()

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    cffi_requests = None

try:
    from cloudscraper import CloudScraper
except ImportError:
    import requests
    CloudScraper = requests.Session

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from urllib.parse import urlparse
import os, re, base64, json

class MainUrlUpdater:
    def __init__(self, base_dir="."):
        self.base_dir = base_dir
        self.oturum   = CloudScraper()
        self.oturum.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        })

    @property
    def eklentiler(self):
        return sorted([
            dosya for dosya in os.listdir(self.base_dir)
                if os.path.isdir(os.path.join(self.base_dir, dosya))
                    and not dosya.startswith(".")
                        and dosya not in {"gradle", "CanliTV", "OxAx", "__Temel", "SineWix", "YouTube", "NetflixMirror", "HQPorner", "CineStream", "shadowtv-bc", "Shadow TV BC", "RecTV"}
        ])

    def _kt_dosyasini_bul(self, dizin, dosya_adi):
        for kok, alt_dizinler, dosyalar in os.walk(dizin):
            if dosya_adi in dosyalar:
                return os.path.join(kok, dosya_adi)

        return None

    @property
    def kt_dosyalari(self):
        return [
            kt_dosya_yolu for eklenti in self.eklentiler
                if (kt_dosya_yolu := self._kt_dosyasini_bul(eklenti, f"{eklenti}.kt"))
        ]

    def _mainurl_bul(self, kt_dosya_yolu):
        with open(kt_dosya_yolu, "r", encoding="utf-8") as file:
            icerik = file.read()
            if mainurl := re.search(r'override\s+var\s+mainUrl\s*=\s*"([^"]+)"', icerik):
                return mainurl[1]

        return None

    def _mainurl_guncelle(self, kt_dosya_yolu, eski_url, yeni_url):
        with open(kt_dosya_yolu, "r+", encoding="utf-8") as file:
            icerik = file.read()
            yeni_icerik = icerik.replace(eski_url, yeni_url)
            file.seek(0)
            file.write(yeni_icerik)
            file.truncate()

    def _versiyonu_artir(self, build_gradle_yolu, eski_url=None, yeni_url=None):
        if not os.path.exists(build_gradle_yolu):
            return None

        with open(build_gradle_yolu, "r+", encoding="utf-8") as file:
            icerik = file.read()
            if eski_url and yeni_url:
                icerik = icerik.replace(eski_url, yeni_url)
            if version_match := re.search(r'version\s*=\s*(\d+)', icerik):
                eski_versiyon = int(version_match[1])
                yeni_versiyon = eski_versiyon + 1
                yeni_icerik = re.sub(r'version\s*=\s*\d+', f"version = {yeni_versiyon}", icerik, count=1)
                file.seek(0)
                file.write(yeni_icerik)
                file.truncate()
                return yeni_versiyon

        return None

    def _req_get(self, url, timeout=12, allow_redirects=True, headers=None):
        req_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        if headers:
            req_headers.update(headers)

        if cffi_requests:
            try:
                return cffi_requests.get(url, impersonate="chrome120", timeout=timeout, allow_redirects=allow_redirects, headers=req_headers)
            except Exception:
                pass

        return self.oturum.get(url, timeout=timeout, allow_redirects=allow_redirects, headers=req_headers)

    def _golgetv_ver(self):
        istek = self._req_get("https://raw.githubusercontent.com/sevdaliyim/sevdaliyim/refs/heads/main/ssl2.key").text
        cipher = AES.new(b"trskmrskslmzbzcnfstkcshpfstkcshp", AES.MODE_CBC, b"trskmrskslmzbzcn")
        encrypted_data = base64.b64decode(istek)
        decrypted_data = unpad(cipher.decrypt(encrypted_data), AES.block_size).decode("utf-8")
        return json.loads(decrypted_data, strict=False)["apiUrl"]

    def _dizipal_kontrol(self, mainurl):
        # DiziPal (Klon olan, /yabanci-dizi-izle, AES decrypt ve DizipalPlayer kullanan altyapı)
        dizipal_pattern = re.compile(r"^(?:www\.)?dizipal\d+\.[a-z]{2,24}$", re.IGNORECASE)

        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if dizipal_pattern.fullmatch(hostname) and istek.status_code == 200 and ("yabanci-dizi-izle" in istek.text or "dizipal" in istek.text.lower()):
                return final_url
        except Exception:
            pass

        # 2. Numara bazlı geri yönlendirmeleri ve ileriye dönük adayları dene
        mevcut_num = None
        if num_match := re.search(r'dizipal(\d+)', mainurl, re.IGNORECASE):
            mevcut_num = int(num_match[1])

        anchors = [1579]
        if mevcut_num and mevcut_num not in anchors:
            anchors.append(mevcut_num)

        for anchor in anchors:
            numaralar = [anchor - 1, anchor - 2, anchor] + [anchor + i for i in range(1, 30)]
            for num in numaralar:
                if num <= 0:
                    continue
                test_url = f"https://dizipal{num}.com"
                try:
                    istek = self._req_get(test_url, timeout=6)
                    final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                    hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
                    if dizipal_pattern.fullmatch(hostname) and istek.status_code == 200 and ("yabanci-dizi-izle" in istek.text or "dizipal" in istek.text.lower()):
                        return final_url
                except Exception:
                    continue

        raise ValueError(f"DiziPal için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    def _dizipal_original_kontrol(self, mainurl):
        # DiziPalOriginal (Klasik orijinal DiziPal altyapısı: /bolumler, /diziler, /filmler, /platform/ vb.)
        dizipal_pattern = re.compile(r"^(?:www\.)?dizipal\d+\.[a-z]{2,24}$", re.IGNORECASE)

        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if dizipal_pattern.fullmatch(hostname) and istek.status_code == 200 and "dizipal" in istek.text.lower() and len(istek.text) > 500:
                return final_url
        except Exception:
            pass

        # 2. Numara bazlı geri yönlendirmeleri ve ileriye dönük adayları dene
        mevcut_num = None
        if num_match := re.search(r'dizipal(\d+)', mainurl, re.IGNORECASE):
            mevcut_num = int(num_match[1])

        anchors = [2128]
        if mevcut_num and mevcut_num not in anchors:
            anchors.append(mevcut_num)

        for anchor in anchors:
            numaralar = [anchor - 1, anchor - 2, anchor] + [anchor + i for i in range(1, 30)]
            for num in numaralar:
                if num <= 0:
                    continue
                test_url = f"https://dizipal{num}.com"
                try:
                    istek = self._req_get(test_url, timeout=6)
                    final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                    hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
                    if dizipal_pattern.fullmatch(hostname) and istek.status_code == 200 and "dizipal" in istek.text.lower() and len(istek.text) > 500:
                        return final_url
                except Exception:
                    continue

        raise ValueError(f"DiziPalOriginal için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    def _dizimom_kontrol(self, mainurl):
        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if istek.status_code == 200 and "dizimom" in hostname and len(istek.text) > 500:
                return final_url
        except Exception:
            pass

        # 2. Kalıcı kök tohum domainleri dene (güncel adrese 301/302 yönlendirir)
        tohumlar = [
            "https://dizimom.com",
            "https://www.dizimom.com",
            "https://dizimom.org",
            "https://dizimom.net",
            "https://www.dizimom.diy",
        ]
        for tohum in tohumlar:
            try:
                istek = self._req_get(tohum, timeout=10)
                final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
                if istek.status_code == 200 and "dizimom" in hostname and len(istek.text) > 500:
                    return final_url
            except Exception:
                continue

        raise ValueError(f"DiziMom için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    def _setfilmizle_kontrol(self, mainurl):
        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if istek.status_code == 200 and "setfilmizle" in hostname and len(istek.text) > 500:
                return final_url
        except Exception:
            pass

        # 2. Aday mirror ve tohum domainleri dene
        adaylar = [
            "https://www.setfilmizle.ltd",
            "https://setfilmizle.ltd",
            "https://setfilmizle.vip",
            "https://setfilmizle.tv",
            "https://setfilmizle.site",
            "https://setfilmizle.org",
            "https://setfilmizle.net",
            "https://setfilmizle.com",
        ]
        for aday in adaylar:
            try:
                istek = self._req_get(aday, timeout=8)
                final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
                if istek.status_code == 200 and "setfilmizle" in hostname and len(istek.text) > 500:
                    return final_url
            except Exception:
                continue

        raise ValueError(f"SetFilmIzle için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    def _webteizle_kontrol(self, mainurl):
        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if istek.status_code in (200, 403) and "webteizle" in hostname:
                return final_url
        except Exception:
            pass

        # 2. Alternatif yönlendirici tohum domainleri dene
        adaylar = [
            "https://webteizle.info",
            "https://webteizle3.xyz",
            "https://webteizle4.xyz",
            "https://webteizle.vip",
            "https://webteizle.com",
        ]
        for aday in adaylar:
            try:
                istek = self._req_get(aday, timeout=8)
                final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
                if istek.status_code in (200, 403) and "webteizle" in hostname:
                    return final_url
            except Exception:
                continue

        raise ValueError(f"WebteIzle için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    def _fullhdfilmizlesene_kontrol(self, mainurl):
        # 1. Mevcut adresi dene
        try:
            istek = self._req_get(mainurl, timeout=12)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if istek.status_code == 200 and "fullhdfilmizlesene" in hostname:
                return final_url
        except Exception:
            pass

        # 2. Kalıcı yönlendirme tohumunu dene
        try:
            istek = self._req_get("https://www.fullhdfilmizlesene.pw", timeout=10)
            final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
            hostname = (urlparse(final_url).hostname or "").lower().rstrip(".")
            if istek.status_code == 200 and "fullhdfilmizlesene" in hostname:
                return final_url
        except Exception:
            pass

        raise ValueError(f"FullHDFilmizlesene için çalışan aktif domain bulunamadı (Son denenen: {mainurl})")

    @property
    def mainurl_listesi(self):
        return {
            dosya: self._mainurl_bul(dosya) for dosya in self.kt_dosyalari
        }

    def guncelle(self):
        for dosya, mainurl in self.mainurl_listesi.items():
            if not mainurl:
                continue

            eklenti_adi = os.path.normpath(dosya).split(os.sep)[0]

            print("\n")
            konsol.log(f"[~] Kontrol Ediliyor : {eklenti_adi}")

            if eklenti_adi == "GolgeTV":
                try:
                    final_url = self._golgetv_ver()
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "DiziPal":
                try:
                    final_url = self._dizipal_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "DiziPalOriginal":
                try:
                    final_url = self._dizipal_original_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "DiziMom":
                try:
                    final_url = self._dizimom_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "SetFilmIzle":
                try:
                    final_url = self._setfilmizle_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "WebteIzle":
                try:
                    final_url = self._webteizle_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            elif eklenti_adi == "FullHDFilmizlesene":
                try:
                    final_url = self._fullhdfilmizlesene_kontrol(mainurl)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue
            else:
                try:
                    istek = self._req_get(mainurl, allow_redirects=True, timeout=15)
                    konsol.log(f"[+] Kontrol Edildi   : {mainurl}")
                except Exception as hata:
                    konsol.log(f"[!] Kontrol Edilemedi : {mainurl}")
                    konsol.log(f"[!] {type(hata).__name__} : {hata}")
                    continue

                final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url

            if mainurl == final_url:
                continue

            self._mainurl_guncelle(dosya, mainurl, final_url)

            if eklenti_adi == "SetFilmIzle":
                temel_kt = os.path.join(self.base_dir, "__Temel", "src", "main", "kotlin", "com", "keyiflerolsun", "Temel.kt")
                if os.path.exists(temel_kt):
                    self._mainurl_guncelle(temel_kt, mainurl, final_url)

            gradle_yolu = os.path.join(self.base_dir, eklenti_adi, "build.gradle.kts")
            if self._versiyonu_artir(gradle_yolu, mainurl, final_url):
                konsol.log(f"[»] {mainurl} -> {final_url}")

        self._urls_json_guncelle()

    def _urls_json_guncelle(self):
        urls_json_yolu = os.path.join(self.base_dir, "urls.json")
        if not os.path.exists(urls_json_yolu):
            return

        konsol.log("\n[~] Kontrol Ediliyor : urls.json (CineStream Dinamik Domainleri)")
        with open(urls_json_yolu, "r", encoding="utf-8") as f:
            mevcut_urls = json.load(f)

        degisti = False
        # 1. Saurabh'ın reposundaki olası güncellemeleri çekmeyi dene
        try:
            istek = self._req_get("https://raw.githubusercontent.com/SaurabhKaperwan/Utils/refs/heads/main/urls.json", timeout=10)
            if istek.status_code == 200:
                yeni_urls = istek.json()
                for k, v in yeni_urls.items():
                    if k and v and mevcut_urls.get(k) != v:
                        konsol.log(f"[»] [urls.json - {k}] Güncellendi: {mevcut_urls.get(k)} -> {v}")
                        mevcut_urls[k] = v
                        degisti = True
        except Exception:
            pass

        # 2. Her domainin güncel yönlendirmesini test et
        for key, url in list(mevcut_urls.items()):
            try:
                istek = self._req_get(url, allow_redirects=True, timeout=10)
                final_url = istek.url[:-1] if istek.url.endswith("/") else istek.url
                if final_url and final_url != url:
                    konsol.log(f"[»] [urls.json - {key}] {url} -> {final_url}")
                    mevcut_urls[key] = final_url
                    degisti = True
            except Exception:
                continue

        if degisti:
            with open(urls_json_yolu, "w", encoding="utf-8") as f:
                json.dump(mevcut_urls, f, indent=2)
            self._versiyonu_artir(os.path.join(self.base_dir, "CineStream", "build.gradle.kts"))
            konsol.log("[+] urls.json ve CineStream versiyonu başarıyla güncellendi.")


if __name__ == "__main__":
    updater = MainUrlUpdater()
    updater.guncelle()
