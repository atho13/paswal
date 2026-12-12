import os
import re
import time
import requests

target_folder = "luci-app-passwall"
valid_extensions = (".json", ".lua", ".sh", ".htm", ".js")
chinese_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+')

def sanitize_translation(text):
    return text.replace('"', "'").strip()

def get_api_url():
    # Dirakit dari potongan teks biasa agar tidak diubah otomatis saat disalin
    parts = ["https", "://", "translate", ".", "googleapis", ".", "com", "/translate_a/single"]
    return "".join(parts)

def google_translate_post(text):
    url = get_api_url()
    params = {
        "client": "gtx",
        "sl": "zh-CN",
        "tl": "en",
        "dt": "t",
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    response = requests.post(url, params=params, data={"q": text}, headers=headers, timeout=15)
    response.raise_for_status()
    data = response.json()
    return "".join(part[0] for part in data[0] if part[0])

def fast_bulk_translate(unique_strings, max_chars=450):
    translation_map = {}
    
    chunks = []
    current_chunk = []
    current_len = 0
    
    for s in unique_strings:
        clean_s = s.replace('\n', ' ').replace('\r', '').strip()
        if current_len + len(clean_s) + 1 > max_chars and current_chunk:
            chunks.append(current_chunk)
            current_chunk = [clean_s]
            current_len = len(clean_s)
        else:
            current_chunk.append(clean_s)
            current_len += len(clean_s) + 1
    if current_chunk:
        chunks.append(current_chunk)

    print(f"Mengirim {len(unique_strings)} frasa dalam {len(chunks)} paket...")

    for idx, group in enumerate(chunks, 1):
        combined_text = "\n".join(group)
        
        for attempt in range(2):
            try:
                translated_block = google_translate_post(combined_text)
                translated_lines = [line.strip() for line in translated_block.split("\n")]
                
                if len(translated_lines) == len(group):
                    for orig, trans in zip(group, translated_lines):
                        translation_map[orig] = sanitize_translation(trans)
                    print(f"Paket {idx}/{len(chunks)} BERHASIL ({len(group)} frasa).")
                else:
                    print(f"Paket {idx}/{len(chunks)} baris bergeser, memproses satuan...")
                    for orig in group:
                        try:
                            res = google_translate_post(orig)
                            translation_map[orig] = sanitize_translation(res)
                            time.sleep(0.15)
                        except Exception:
                            translation_map[orig] = orig
                time.sleep(0.5)
                break
            except Exception as e:
                if idx == 1 and attempt == 1:
                    print(f"FATAL ERROR di Paket 1: {e}")
                    print("Menghentikan skrip segera agar tidak membuang menit GitHub Actions.")
                    exit(1)
                print(f"Paket {idx}/{len(chunks)} error ({e}), coba lagi dalam 2 detik...")
                time.sleep(2)

    return translation_map

if __name__ == "__main__":
    if not os.path.exists(target_folder):
        print(f"ERROR: Folder '{target_folder}' tidak ditemukan!")
        exit(1)

    files_data = {}
    unique_phrases = set()

    for root, _, files in os.walk(target_folder):
        if "/." in root or "\\." in root or "/po" in root or "\\po" in root:
            continue
        for file_name in files:
            if file_name.endswith(valid_extensions):
                file_path = os.path.join(root, file_name)
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    if re.search(r'[\u4e00-\u9fff]', content):
                        files_data[file_path] = content
                        for match in chinese_pattern.finditer(content):
                            chunk = match.group(0).replace('\n', ' ').replace('\r', '').strip()
                            if re.search(r'[\u4e00-\u9fff]', chunk):
                                unique_phrases.add(chunk)
                except Exception as e:
                    print(f"Cannot read {file_path}: {e}")

    print(f"Ditemukan {len(files_data)} file berisi Mandarin dengan total {len(unique_phrases)} frasa unik.")

    if not unique_phrases:
        print("Semua file sudah bersih dari karakter Mandarin!")
        exit(0)

    translation_map = fast_bulk_translate(list(unique_phrases))

    modified_count = 0
    for file_path, content in files_data.items():
        def replace_fn(m):
            key = m.group(0).replace('\n', ' ').replace('\r', '').strip()
            return translation_map.get(key, m.group(0))

        translated_content = chinese_pattern.sub(replace_fn, content)
        if translated_content != content:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(translated_content)
            modified_count += 1

    print(f"Selesai! Total file diperbarui: {modified_count}")
