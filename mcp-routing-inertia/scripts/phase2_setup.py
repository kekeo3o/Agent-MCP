"""Pinned public local inference assets. Never modifies CUDA or system packages."""
import json,hashlib,zipfile
from phase2_download import DEST,fetch

GGUF_REV='90862c4b9d2787eaed51d12237eafdfe7c5f6077'
BASE_REV='70d244cc86ccca08cf5af4e1e306ecf908b1ad5e'
GGUF_SHA='061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a'

def main():
    info=fetch(f'https://huggingface.co/api/models/Qwen/Qwen3-1.7B-GGUF/revision/{GGUF_REV}',DEST/'qwen_info.json'); model=json.loads(info.read_text(encoding='utf-8'))
    if model['sha']!=GGUF_REV: raise ValueError('Model metadata revision differs from frozen protocol')
    target=DEST/'Qwen3-1.7B-Q8_0.gguf'
    if not target.exists():
        from phase2_range_download import main as ranges
        ranges()
    with target.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=GGUF_SHA: raise ValueError('Existing model differs from official frozen LFS digest; preserve it for investigation')
    fetch(f'https://huggingface.co/api/models/Qwen/Qwen3-1.7B/revision/{BASE_REV}',DEST/'qwen_base_info.json')
    fetch(f'https://huggingface.co/Qwen/Qwen3-1.7B/resolve/{BASE_REV}/tokenizer.json',DEST/'qwen_tokenizer.json')
    release=json.loads(fetch('https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b6000',DEST/'llama_release.json').read_text(encoding='utf-8'))
    if release['tag_name']!='b6000': raise ValueError('Unexpected runtime release')
    bindir=DEST/'llama-b6000'; bindir.mkdir(exist_ok=True); needs_unpack=not (bindir/'llama-server.exe').exists()
    for asset in release['assets']:
        if 'win-cuda-12.4-x64' not in asset['name'] or not asset['name'].endswith('.zip'): continue
        archive=fetch(asset['browser_download_url'],DEST/asset['name'],asset.get('digest'))
        with archive.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
        if asset.get('digest') and actual!=asset['digest'].removeprefix('sha256:'): raise ValueError('Runtime archive differs from official asset digest')
        # Existing loaded runtime is preserved. Unpack only on clean setup.
        if needs_unpack:
            with zipfile.ZipFile(archive) as z:
                if any(not (bindir/n).resolve().is_relative_to(bindir.resolve()) for n in z.namelist()): raise ValueError('Archive path escapes project runtime')
                z.extractall(bindir)
    if not (bindir/'llama-server.exe').exists(): raise RuntimeError('Expected pinned server executable missing')
    print('Pinned official model digest, tokenizer and local runtime verified.')

if __name__=='__main__': main()
