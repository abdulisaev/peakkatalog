# Готовит фото для статической версии: фон #f5f5f7 «впекается» в снимок (умножение, как mix-blend-mode: multiply),
# поэтому браузеру не нужно смешивать слои во время анимаций — карточки открываются и листаются легче на телефонах.
# python3 1c/bake_photos.py <папка с detail-N.jpg> <папка-выхода>
# Затем: node export-static.mjs ... <папка-выхода> webp ... --baked
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageChops, ImageFilter

BG = (245, 245, 247)
SRC, OUT = sys.argv[1], sys.argv[2]


def bake(im):
    return ImageChops.multiply(im.convert('RGB'), Image.new('RGB', im.size, BG))


def conv(name):
    n = name.split('-')[1].split('.')[0]
    src = Image.open(os.path.join(SRC, name)).convert('RGB')
    detail = src.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=2))
    bake(detail).save(os.path.join(OUT, f'detail-{n}.webp'), 'WEBP', quality=90, method=6)
    thumb = src.resize((250, 250), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=2))
    bake(thumb).save(os.path.join(OUT, f'thumb-{n}.webp'), 'WEBP', quality=88, method=6)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    files = [f for f in os.listdir(SRC) if f.startswith('detail-')]
    with ProcessPoolExecutor() as ex:
        list(ex.map(conv, files))
    print(len(files), 'фото готово')
