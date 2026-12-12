import os
import re
import time
from deep_translator import GoogleTranslator

# Ubah menjadi "." jika file-file Passwall langsung ada di root repositori
target_folder = "luci-app-passwall"

valid_extensions = (".txt", ".log", ".json", ".lua", ".sh", ".htm", ".js")
chinese_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+')

translation_cache = {}
translator = GoogleTranslator(source='zh-CN', target='en')

def sanitize_translation(text):
    # Mengganti tanda kutip ganda di dalam hasil terjemahan menjadi tunggal agar tidak merusak string Lua/JSON/Shell
    return text.replace('"', "'")

def translate_text(text):
    if text in translation_cache:
        return translation_cache[text]
    
    for attempt in range(3):
        try:
            time.sleep(0.15)
            result = translator.translate(text)
            if result:
                clean_result = sanitize_translation(result)
                translation_cache[text] = clean_result
                return clean_result
        except Exception as e:
            print(f"Error translating '{text}' (attempt {attempt + 1}): {e}")
            time.sleep(1.5)
            
    return text

def translate_file(file_path):
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except Exception as e:
        print(f"Cannot read {file_path}: {e}")
        return False

    if not re.search(r'[\u4e00-\u9fff]', content):
        return False

    print(f"Translating: {file_path}")

    def replace_match(match):
        chunk = match.group(0)
        if re.search(r'[\u4e00-\u9fff]', chunk):
            return translate_text(chunk)
        return chunk

    translated_content = chinese_pattern.sub(replace_match, content)

    if translated_content != content:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(translated_content)
        return True
    return False

if __name__ == "__main__":
    if not os.path.exists(target_folder):
        print(f"ERROR: Folder '{target_folder}' tidak ditemukan! Cek nama foldernya.")
        exit(1)

    files_to_check = []
    for root, _, files in os.walk(target_folder):
        if "/." in root or "\\." in root:
            continue
        for file_name in files:
            if file_name.endswith(valid_extensions):
                files_to_check.append(os.path.join(root, file_name))

    print(f"Checking {len(files_to_check)} files...")
    modified_count = 0
    for file_path in files_to_check:
        if translate_file(file_path):
            modified_count += 1

    print(f"Done! Total files translated: {modified_count}")
