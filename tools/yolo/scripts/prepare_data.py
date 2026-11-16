"""Strict Labelme rectangle/polygon -> YOLO detection, with reproducible image split."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile

from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def convert(source, output, classes_path, seed=20261110, ratios=(0.8, 0.1, 0.1)):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('Output exists: choose a new dataset version')
    if len(ratios) != 3 or any(x <= 0 for x in ratios) or not math.isclose(sum(ratios), 1):
        raise ValueError('Three positive ratios must sum to 1')
    names = json.loads(Path(classes_path).read_text(encoding='utf-8-sig'))
    if not names or any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) != len(names):
        raise ValueError('Classes must be a nonempty unique list of strings')
    files = sorted(source.rglob('*.json'))
    keys = {p.relative_to(source).as_posix() for p in files}
    ordered = sorted(keys, key=lambda key: (hashlib.sha256(f'{seed}:{key}'.encode()).hexdigest(), key))
    if len(ordered) < 3:
        raise ValueError('At least 3 annotated images required for train/val/test')
    nv, nt = max(1, round(len(ordered)*ratios[1])), max(1, round(len(ordered)*ratios[2]))
    if nv + nt >= len(ordered):
        raise ValueError('Not enough images for requested ratios')
    split_map = {key: ('test' if i < nt else 'val' if i < nt+nv else 'train') for i, key in enumerate(ordered)}
    records, seen = [], {}
    # Validate every sample before creating the output.
    for p in files:
        key = p.relative_to(source).as_posix()
        d = json.loads(p.read_text(encoding='utf-8-sig'))
        image = (p.parent / str(d.get('imagePath', '')).replace('\\', '/')).resolve()
        if not image.is_relative_to(source) or not image.is_file():
            raise ValueError(f'{key}: imagePath must reference an image inside source; export embedded images first')
        if image.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff', '.webp'):
            raise ValueError(f'{key}: unsupported training image extension')
        with Image.open(image) as im:
            w, h = im.size
            if im.getexif().get(274, 1) != 1:
                raise ValueError(f'{key}: normalize EXIF orientation and recheck annotations first')
            im.load()
        if (d.get('imageWidth'), d.get('imageHeight')) != (w, h):
            raise ValueError(f'{key}: image dimensions mismatch')
        sha = digest(image)
        if sha in seen:
            raise ValueError(f'Duplicate image content: {key} and {seen[sha]}')
        seen[sha] = key
        rows, counts = [], [0]*len(names)
        for s in d['shapes']:
            if s.get('shape_type') not in ('rectangle', 'polygon') or s['label'] not in names:
                raise ValueError(f'{key}: unsupported shape or unknown label: {s.get("label")}')
            pts = s['points']
            if (s['shape_type'] == 'rectangle' and len(pts) != 2) or (s['shape_type'] == 'polygon' and len(pts) < 3):
                raise ValueError(f'{key}: invalid point count')
            if any(len(pt) != 2 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in pt) or not (0 <= pt[0] <= w and 0 <= pt[1] <= h) for pt in pts):
                raise ValueError(f'{key}: nonfinite/out-of-bounds coordinates')
            xs, ys = zip(*pts)
            x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
            if x1 >= x2 or y1 >= y2:
                raise ValueError(f'{key}: zero area box')
            cls = names.index(s['label'])
            counts[cls] += 1
            rows.append(f'{cls} {(x1+x2)/2/w:.9f} {(y1+y2)/2/h:.9f} {(x2-x1)/w:.9f} {(y2-y1)/h:.9f}')
        records.append(dict(annotation=key, annotation_sha256=digest(p), image_sha256=sha,
                            split=split_map[key], counts=counts,
                            image=str(image), rows=rows))
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.prepare-', dir=output.parent))
    try:
        summary = {}
        for split in ('train', 'val', 'test'):
            (temp/'images'/split).mkdir(parents=True)
            (temp/'labels'/split).mkdir(parents=True)
            subset = [r for r in records if r['split'] == split]
            counts = [sum(r['counts'][i] for r in subset) for i in range(len(names))]
            summary[split] = dict(images=len(subset), negatives=sum(not r['rows'] for r in subset), objects=dict(zip(names, counts)))
            if any(c == 0 for c in counts):
                print(f'WARNING: {split} has missing classes; review summary before training')
        for r in records:
            ident = hashlib.sha256(r['annotation'].encode()).hexdigest()[:24]
            dst = Path('images')/r['split']/(ident+Path(r['image']).suffix.lower())
            shutil.copyfile(r.pop('image'), temp/dst)
            (temp/'labels'/r['split']/(ident+'.txt')).write_text('\n'.join(r.pop('rows'))+'\n', encoding='utf-8')
            r['destination'] = dst.as_posix()
        # Absolute target is deliberately generated in the training runtime, not on the authoring PC.
        yaml = f'path: {json.dumps(output.as_posix())}\ntrain: images/train\nval: images/val\ntest: images/test\nnames: {json.dumps(names, ensure_ascii=False)}\n'
        (temp/'data.yaml').write_text(yaml, encoding='utf-8')
        manifest = dict(schema=2, task='detect', split_unit='image', split_algorithm='sha256_seed_relative_annotation_path',
                        seed=seed, ratios=ratios, classes=names, samples=records, summary=summary)
        (temp/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        temp.rename(output)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--classes', default='configs/classes.json')
    p.add_argument('--seed', type=int, default=20261110)
    p.add_argument('--ratios', type=float, nargs=3, default=(0.8, 0.1, 0.1))
    a = p.parse_args()
    convert(a.source, a.output, a.classes, a.seed, a.ratios)
