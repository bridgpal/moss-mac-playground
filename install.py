"""Download pinned upstream sources and checksum-verified model files."""
import hashlib, io, json, shutil, tarfile, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / '.runtime'
SOURCES = {'ComfyUI': ('Comfy-Org/ComfyUI', '5071348042489b20e1a9b64cc178357df67ad08b'),
           'MOSS-Image': ('OpenMOSS/MOSS-Image', '6be4453024c5acae9dcd0a191e26ee524e743310')}
FILES = {
'diffusion_models/moss_image_sft_int8_convrot.safetensors': 'ffd98820ac8f0f57c48386bd98852720de50c3acb502f73fd641d0cd9df6d0af',
 'text_encoders/qwen3.5_9b_moss_image_sft_w4a8_gptq.safetensors': 'b5f31a430e4912decb152f3a0761350f52282176823b597edd43b2e3f6403da4',
 'vae/moss_image_vae_bf16.safetensors': '81a27c7135775f149648fa35a58eec6d78a3e6a9bb9273885b51895cbc212d5d'}
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()
def main():
    RUNTIME.mkdir(exist_ok=True)
    remaining = sum(1 for name in FILES if not (RUNTIME/'ComfyUI/models'/name).exists())
    if remaining and shutil.disk_usage(ROOT).free < 25 * 1024**3:
        raise SystemExit('Please free at least 25 GiB before first installation.')
    for name, (repo, rev) in SOURCES.items():
        dest = RUNTIME/name
        if dest.exists(): continue
        print('Downloading', name, flush=True)
        with urllib.request.urlopen(f'https://codeload.github.com/{repo}/tar.gz/{rev}', timeout=120) as f:
            data = f.read()
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(RUNTIME, filter='data')
        (RUNTIME/f'{name}-{rev}').rename(dest)
    for name, checksum in FILES.items():
        dest = RUNTIME/'ComfyUI/models'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and digest(dest) == checksum: continue
        print('Downloading', name, '(this can take a while)', flush=True)
        url = 'https://huggingface.co/nif0/MOSS-Image-SFT-ComfyUI/resolve/61af6917a6c23f513b0cb8167db6ca5b652263ca/' + name
        temp = dest.with_suffix('.partial')
        with urllib.request.urlopen(url, timeout=120) as src, temp.open('wb') as out:
            shutil.copyfileobj(src, out, 1024*1024)
        if digest(temp) != checksum: raise RuntimeError('Checksum mismatch: ' + name)
        temp.replace(dest)
if __name__ == '__main__': main()
