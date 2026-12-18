@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "TEMP=%CD%\temp"
set "TMP=%TEMP%"
set "HF_HOME=%CD%\cache\hf"
set "TORCH_HOME=%CD%\cache\torch"
set "TORCHINDUCTOR_CACHE_DIR=%CD%\cache\inductor"
set "CUDA_CACHE_PATH=%CD%\cache\cuda"
set "TRITON_CACHE_DIR=%CD%\cache\triton"
set "XDG_CACHE_HOME=%CD%\cache"
set "PYTHONNOUSERSITE=1"
set "NO_PROXY=127.0.0.1,localhost"
env\Scripts\python.exe ComfyUI\main.py --listen 127.0.0.1 --port 8188 --input-directory input --output-directory output --temp-directory temp\comfy --disable-auto-launch %*
