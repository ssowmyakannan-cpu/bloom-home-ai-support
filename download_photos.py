"""Download the four licensed, fixed stock images to assets/ (one-time setup)."""
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO
from PIL import Image, ImageOps

URLS = {'hero': 'https://images.pexels.com/photos/5490356/pexels-photo-5490356.jpeg?cs=srgb&dl=pexels-rachel-claire-5490356.jpg&fm=jpg', 'cushion': 'https://images.pexels.com/photos/37023127/pexels-photo-37023127.jpeg?cs=srgb&dl=pexels-sami-raad-849408941-37023127.jpg&fm=jpg', 'mug': 'https://images.pexels.com/photos/6312133/pexels-photo-6312133.jpeg?cs=srgb&dl=pexels-ekaterina-bolovtsova-6312133.jpg&fm=jpg', 'board': 'https://images.pexels.com/photos/1087909/pexels-photo-1087909.jpeg?cs=srgb&dl=pexels-monicore-1087909.jpg&fm=jpg'}

def main():
    assets = Path(__file__).resolve().parent / 'assets'
    assets.mkdir(exist_ok=True)
    failures = []
    for name, url in URLS.items():
        dest = assets / (name + '.jpg')
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as response:
                raw = response.read(30_000_001)
            if len(raw) > 30_000_000:
                raise ValueError('Image exceeds size limit')
            with Image.open(BytesIO(raw)) as original:
                image = ImageOps.exif_transpose(original).convert('RGB')
                image.thumbnail((1500, 1500) if name == 'hero' else (1000, 1000))
                image.save(dest, 'JPEG', quality=85, optimize=True)
            print(f'Saved {dest.name}')
        except Exception as exc:
            failures.append(name)
            print(f'{name}: {exc}')
    if failures:
        print('Remote image fallback remains available. See PHOTO_CREDITS.md for manual download links.')
        raise SystemExit(1)

if __name__ == '__main__':
    main()
