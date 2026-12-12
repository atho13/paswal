import os
import re
import time
from deep_translator import GoogleTranslator

target_folder = "luci-app-passwall"
valid_extensions = (".json", ".lua", ".sh", ".htm", ".js")
chinese_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+')

translator = GoogleTranslator(source='zh-CN', target='en')

def sanitize_translation(text):
    return text.replace('"', "'").strip()

def fast_bulk_translate(unique_strings, max_chars=2500):
    translation_map = {}
    
    # Kelompokkan string berdasarkan batas karakter (aman di bawah limit 5000 karakter Google)
    chunks = []
    current_chunk = []
    current_len = 0
    
    for s in unique_strings:
        # Bersihkan newline internal jika ada agar pemisah baris tetap akurat
        clean_s = s.replace('\n', ' ').replace('\r', '')
        if current_len + len(clean_s) + 1 > max_chars and current_chunk:
            chunks.append(current_chunk)
            current_chunk = [clean_s]
            current_len = len(clean_s)
        else:
            current_chunk.append(clean_s)
            current_len += len(clean_s) + 1
    if current_chunk:
        chunks.append(current_chunk)

    print(f"Mengirim dalam {len(chunks)} paket gabungan (1 request per paket)...")

    for idx, group in enumerate(chunks, 1):
        combined_text = "\n".join(group)
        print(f"Memproses paket {idx}/{len(chunks)} ({len(group)} frasa)...")
        
        for attempt in range(3):
            try:
                translated_block = translator.translate(combined_text)
                translated_lines = translated_block.split("\n")
                
                # Pastikan jumlah baris hasil sama dengan jumlah baris asli
                if len(translated_lines) == len(group):
                    for orig, trans in zip(group, translated_lines):
                        translation_map[orig] = sanitize_translation(trans)
                else:
                    # Fallback jika Google menggabungkan/memecah baris
                    for orig in group:
                        translation_map[orig] = orig
                time.sleep(1.0)
                break
            except Exception as e:
                print(f"Paket {idx} gagal (percobaan {attempt + 1}), tunggu 3 detik...")
                time.sleep(3)
        else:
            for orig in group:
                translation_map[orig] = orig

    return translation_map

if __name__ == "__main__":
    if not os.path.exists(target_folder):
        print(f"ERROR: Folder '{target_folder}' tidak ditemukan!")
        exit(1)

    files_data = {}
    unique_phrases = set()

    for root, _, files in os.walk(target_folder):
        # Abaikan folder tersembunyi (.git) dan folder po (terjemahan bawaan LuCI)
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
                            chunk = match.group(0)
                            if re.search(r'[\u4e00-\u9fff]', chunk):
                                unique_phrases.add(chunk)
                except Exception as e:
                    print(f"Cannot read {file_path}: {e}")

    print(f"Ditemukan {len(files_data)} file dengan {len(unique_phrases)} frasa Mandarin unik.")

    if not unique_phrases:
        print("Tidak ada teks Mandarin untuk diterjemahkan.")
        exit(0)

    translation_map = fast_bulk_translate(list(unique_phrases))

    modified_count = 0
    for file_path, content in files_data.items():
        translated_content = chinese_pattern.sub(
            lambda m: translation_map.get(m.group(0).replace('\n', ' ').replace('\r', ''), m.group(0)), 
            content
        )
        if translated_content != content:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(translated_content)
            modified_count += 1

    print(f"Selesai! Total file diperbarui: {modified_count}")
