# Build for Android

1. First, execute all steps in the [How to compile](https://github.com/paulocoutinhox/pdfium-lib/tree/master?tab=readme-ov-file#how-to-compile) section

2. Get PDFium:
```python3 make.py build-pdfium-android```

3. Patch (Promethean notes: if you're updating Pdfium version, this might require updating our patches first, see `modules/patch.py`):
```python3 make.py patch-android```

4. PDFium Android dependencies (Promethean notes: the file might be `install-build-deps.sh`):
```./build/android/pdfium/build/install-build-deps-android.sh```

5. Compile (Promethean notes: you may need to **run `ensure_bootstrap` before**; you may limit archs being build by editing `/modules/config.py`):
```python3 make.py build-android```

6. Install libraries:
```python3 make.py install-android```

Promethean notes: the library is `libeepdfium.so` (also its soname), not `libpdfium.so`: Android has its own `/system/lib64/libpdfium.so`, used by system libraries, and a plain executable that loads ours first would make them use ours (see `apply_android_library_name` in `modules/patch.py`).

7. Test:
```python3 make.py test-android```

Obs:
- The file **make.py** need be executed with python version 3.
- You need run all steps in a Linux machine (real, vm or docker) to it works.
- With docker you can skip step 2.


## Docker

You can use docker to build and test on local machine before deploy.

Build the image with command:

```docker build -t pdfium-android -f docker/android/Dockerfile docker/android```

Test with command:

```docker run -v ${PWD}:/app -it pdfium-android echo "test"```

Now you can execute any command with pattern:

```docker run -v ${PWD}:/app -it pdfium-android [COMMAND]```

## Docker (macOS arm64)

If you are in a macOS with arm64 processors (M*), build with command:

```docker build --platform linux/amd64 -t pdfium-android -f docker/android/Dockerfile docker/android```

and

```docker run --platform linux/amd64 -v ${PWD}:/app -it pdfium-android echo "test"```
