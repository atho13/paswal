import os
import re
import time
from deep_translator import GoogleTranslator

target_folder = "luci-app-passwall"
valid_extensions = (".txt", ".log", ".json", ".lua", ".sh", ".htm", ".js")
chinese_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+')

translator = GoogleTranslator(source='zh-CN', target='en')

def sanitize_translation(text):
    return text.replace('"', "'")

def batch_translate_strings(unique_strings, batch_size=30):
    translation_map = {}
    total = len(unique_strings)
    
    for i in range(0, total, batch_size):
        batch = unique_strings[i:i + batch_size]
        print(f"Translating batch {i // batch_size + 1} ({len(batch)} phrases)...")
        
        for attempt in range(4):
            try:
                # Kirim 30 frasa sekaligus dalam 1 request
                results = translator.translate_batch(batch)
                for orig, trans in zip(batch, results):
                    translation_map[orig] = sanitize_translation(trans) if trans else orig
                time.sleep(2.5)  # Jeda aman antar batch
                break
            except Exception as e:
                wait_time = (attempt + 1) * 5
                print(f"Rate limit kena, menunggu {wait_time} detik sebelum coba lagi...")
                time.sleep(wait_time)
        else:
            # Jika 4 kali tetap gagal, biarkan teks asli untuk batch ini
            for orig in batch:
                translation_map[orig] = orig

    return translation_map

if __name__ == "__main__":
    if not os.path.exists(target_folder):
        print(f"ERROR: Folder '{target_folder}' tidak ditemukan!")
        exit(1)

    files_data = {}
    unique_phrases = set()

    # Tahap 1: Kumpulkan semua teks Mandarin unik dari seluruh file
    for root, _, files in os.walk(target_folder):
        if "/." in root or "\\." in root:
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
                            chunk = match.group(0)
                            if re.search(r'[\u4e00-\u9fff]', chunk):
                                unique_phrases.add(chunk)
                except Exception as e:
                    print(f"Cannot read {file_path}: {e}")

    print(f"Ditemukan {len(files_data)} file dengan {len(unique_phrases)} frasa Mandarin unik.")

    if not unique_phrases:
        print("Tidak ada teks Mandarin baru untuk diterjemahkan.")
        exit(0)

    # Tahap 2: Terjemahkan sekaligus menggunakan translate_batch
    translation_map = batch_translate_strings(list(unique_phrases), batch_size=30)

    # Tahap 3: Terapkan hasil terjemahan ke semua file
    modified_count = 0
    for file_path, content in files_data.items():
        translated_content = chinese_pattern.sub(
            lambda m: translation_map.get(m.group(0), m.group(0)), 
            content
        )
        if translated_content != content:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(translated_content)
            modified_count += 1
            print(f"Updated: {file_path}")

    print(f"Selesai! Total file diperbarui: {modified_count}")
