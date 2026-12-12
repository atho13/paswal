import os
import re
import time
from deep_translator import GoogleTranslator

target_folder = "luci-app-passwall"
valid_extensions = (".json", ".lua", ".sh", ".htm", ".js")
chinese_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+')

translator = GoogleTranslator(source='zh-CN', target='en')
SEPARATOR = " ||| "

def sanitize_translation(text):
    return text.replace('"', "'").strip()

def fast_bulk_translate(unique_strings, max_chars=1800):
    translation_map = {}
    
    chunks = []
    current_chunk = []
    current_len = 0
    
    for s in unique_strings:
        clean_s = s.replace('\n', ' ').replace('\r', '').strip()
        if current_len + len(clean_s) + len(SEPARATOR) > max_chars and current_chunk:
            chunks.append(current_chunk)
            current_chunk = [clean_s]
            current_len = len(clean_s)
        else:
            current_chunk.append(clean_s)
            current_len += len(clean_s) + len(SEPARATOR)
    if current_chunk:
        chunks.append(current_chunk)

    print(f"Mengirim {len(unique_strings)} frasa dalam {len(chunks)} paket...")

    for idx, group in enumerate(chunks, 1):
        combined_text = SEPARATOR.join(group)
        print(f"Paket {idx}/{len(chunks)} ({len(group)} frasa)...")
        
        for attempt in range(3):
            try:
                translated_block = translator.translate(combined_text)
                # Pecah berdasarkan pemisah '|||' (toleran terhadap spasi di sekitarnya)
                translated_parts = [p.strip() for p in translated_block.split("|||")]
                
                if len(translated_parts) == len(group):
                    for orig, trans in zip(group, translated_parts):
                        translation_map[orig] = sanitize_translation(trans)
                    print(f"  -> Paket {idx} BERHASIL ({len(group)} frasa diterjemahkan).")
                else:
                    print(f"  -> Peringatan Paket {idx}: jumlah pemisah bergeser ({len(translated_parts)} vs {len(group)}), mencoba terjemahan baris demi baris untuk paket ini...")
                    # Coba pecah pakai baris baru jika ||| bergeser
                    sub_block = translator.translate("\n".join(group))
                    sub_lines = sub_block.split("\n")
                    for orig, trans in zip(group, sub_lines):
                        translation_map[orig] = sanitize_translation(trans)
                time.sleep(1.2)
                break
            except Exception as e:
                print(f"  -> Paket {idx} error (percobaan {attempt + 1}): {e}")
                time.sleep(3)

    return translation_map

if __name__ == "__main__":
    if not os.path.exists(target_folder):
        print(f"ERROR: Folder '{target_folder}' tidak ditemukan!")
        print("Isi direktori saat ini:", os.listdir("."))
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
