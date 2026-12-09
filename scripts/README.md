# Python 1.0 kép előállítása

A `prepare_v1.py` az alkalmazás verzióját és üzenetét 1.0-ra állítja a neki átadott forrásfájlban. A GitHub Actions ugyanezt használja a kezdőverzió megépítéséhez.

A projekt gyökeréből, egy külön másolaton futtasd:

```bash
cp -r python-app /tmp/gqz4gf-python-v1
python3 scripts/prepare_v1.py /tmp/gqz4gf-python-v1/app.py
docker build -t ghcr.io/balazsden/gqz4gf-python-homework:1.0 /tmp/gqz4gf-python-v1
```

A telepítés, a terhelési profilok és a mérési eredmények a [fő README-ben](../README.md) találhatók.
