"""Generate a short, ordered list of handle candidates from a full name."""
import re
import unicodedata

import requests


def github_name_matches(name):
    response = requests.get(
        "https://api.github.com/search/users",
        params={"q": f'"{" ".join(name.split())}" in:fullname type:user', "per_page": 10},
        timeout=(3, 7),
        allow_redirects=False,
        headers={"Accept": "application/vnd.github+json"},
    )
    if response.status_code in {403, 429}:
        raise ValueError("GitHub arama sınırına ulaşıldı. Bir süre sonra tekrar dene.")
    if response.status_code != 200:
        raise ValueError("GitHub isim araması tamamlanamadı.")
    return [item["login"] for item in response.json()["items"]
            if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", item["login"])]


def username_candidates(name, *, preserve_accents=False):
    normalized = unicodedata.normalize("NFKD", name.casefold().replace("ı", "i"))
    folded = "".join(char for char in normalized if not unicodedata.combining(char))
    if not all(char.isalpha() or char.isspace() or char in "'’-‐‑" for char in folded):
        raise ValueError("Ad ve soyad için yalnızca harf, boşluk, tire ve kesme işareti kullanın.")
    words = re.sub(r"['’\-‐‑]", "", folded).split()
    if len(words) < 2 or any(not re.fullmatch("[a-z]+", word) for word in words):
        raise ValueError("Latin harfleriyle bir ad ve soyad girin.")
    if preserve_accents:
        native = unicodedata.normalize("NFC", name)
        if re.search("[çğıİöşüÇĞÖŞÜ]", native):
            native = native.replace("I", "ı").replace("İ", "i")
        native = native.lower()
        words = re.sub(r"['’\-‐‑]", "", native).split()
        if not all(word.isalpha() for word in words):
            return []
    first, last = words[0], words[-1]
    all_names = "".join(words)
    variants = (
        first + last,
        f"{first}.{last}",
        f"{first}_{last}",
        f"{first}-{last}",
        first[0] + last,
        first + last[0],
        all_names,
        "".join(word[0] for word in words[:-1]) + last,
    )
    return list(dict.fromkeys(value for value in variants if len(value) <= 64))
