# AI_ATTACKS.md

AI used: Claude. I asked it to find ways to break my API. It proposed the attacks below, and I ran each one against `docker compose up` before changing any code.

## Summary

| # | Attack | Did it work? | Fix | Commit |
|---|---|---|---|---|
| A1 | Huge upload (300 MB file) | No, response 200 | - | - |
| A2 | Corrupt or non-image files (text file, truncated JPEG) | yes, error 500 | TODO | TODO |
| A3 | Path traversal in the upload file name (`../../etc/passwd`) | yes | TODO | TODO |
| A4 | Image bomb: tiny PNG with a huge pixel count | No, response 200 | - | - |
| A5 | Blocking the server: `/health` while a slow request runs | No, {"status":"ok"} | - | - |
| A6 | 100 requests at once | No | - | - |
| A7 | Long video disguised as an image | yes, error 500 | TODO | TODO |
| A8 | Abusing parameters (`factor`, `flags`, `subsampling`) | yes, error 000 | TODO | TODO |

Best attack that I found and fixed: TODO

## Attacks

Test files used (created once, in the folder where I run the commands):

```bash
python -c "from PIL import Image; Image.new('L',(9000,9000)).save('bomb.png')"
python -c "import numpy as np; from PIL import Image; Image.fromarray((np.random.rand(1000,1000)*255).astype('uint8')).save('noise.png')"
python3 -c "import numpy as np; from PIL import Image; arr = np.random.randint(0, 256, (8738, 12000, 3), dtype=np.uint8); Image.fromarray(arr, 'RGB').save('large_300mb.bmp')"
echo "not an image" > fake.jpg
head -c 2000 seminar1/input.png > truncated.jpg
```

### A1: Huge upload

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8000/image/resize -F "file=@large_300mb.bmp" -F "factor=2"
```

Watched with `docker stats`. Result: 200

### A2: Corrupt or non-image files

```bash
for f in fake.jpg truncated.jpg; do
  curl -s -o /dev/null -w "$f resize %{http_code}\n" -X POST localhost:8000/image/resize -F "file=@$f"
  curl -s -o /dev/null -w "$f chroma %{http_code}\n" -X POST localhost:8000/image/chroma -F "file=@$f" -F "subsampling=4:2:0"
  curl -s -o /dev/null -w "$f encode %{http_code}\n" -X POST localhost:8000/jpeg/encode -F "file=@$f"
  curl -s -o /dev/null -w "$f battle %{http_code}\n" -X POST localhost:8000/battle -F "file=@$f" -F "target_bytes=5000"
done
```

Result: 500

### A3: Path traversal in the file name

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8000/image/resize \
  -F "file=@photo.jpg;filename=../../etc/passwd" -F "factor=2"
```

Result: TODO

### A4: Image bomb

```bash
time curl -m 60 -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8000/jpeg/encode -F "file=@bomb.png"
```

Watched with `docker stats`. Result: 200

### A5: Blocking the server

Terminal 1:

```bash
curl -s -o /dev/null -X POST localhost:8000/jpeg/encode -F "file=@noise.png"
```

Terminal 2, while terminal 1 is still running:

```bash
time curl localhost:8000/health
```

Result: {"status":"ok"}

### A6: 100 requests at once

```bash
seq 100 | xargs -P 100 -I{} curl -s -o /dev/null -w "%{http_code} %{time_total}\n" \
  -X POST localhost:8000/image/resize -F "file=@photo.jpg" -F "factor=2"
docker compose exec ffmpeg sh -c 'ls /shared | wc -l'
```

The second command counts files left behind in the shared volume. Result: 0 files left behind

### A7: Long video disguised as an image

```bash
ffmpeg -f lavfi -i testsrc=duration=600:size=320x240:rate=25 long.mp4
time curl -m 120 -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8000/image/resize -F "file=@long.mp4" -F "factor=2"
```

Watched with `docker compose logs ffmpeg` and `docker stats`. Result: 500

### A8: Abusing parameters

```bash
for factor in 0 -1 999999 1e9 abc; do
  curl -s -o /dev/null -w "factor=$factor -> %{http_code}\n" -X POST localhost:8000/image/resize \
    -F "file=@photo.jpg" -F "factor=$factor"
done
curl -s -o /dev/null -w "flags newline -> %{http_code}\n" -X POST localhost:8000/image/resize \
  -F "file=@photo.jpg" -F $'flags=bicubic\nextra'
curl -s -o /dev/null -w "subsampling -> %{http_code}\n" -X POST localhost:8000/image/chroma \
  -F "file=@photo.jpg" -F "subsampling=4:2:0; ls"
```

Result: 000
