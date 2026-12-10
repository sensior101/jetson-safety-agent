# Jetson 작업일 체크리스트 (비전 A)

Jetson은 빌린 날 반납해야 하므로, **그날은 준비된 스크립트만 돌립니다.** 예상 소요 2~3시간.

## 전날 준비 (노트북)

- [x] 안전모 모델 학습 (데스크톱 RTX 5060 Ti, v1) → `models/best.pt`, `models/best.onnx`는 git에 포함
- [ ] 노트북에서 레포 최신 상태로 받기 (`git pull`) → `models/best.pt`, `models/best.onnx` 있는지 확인
- [ ] `vision/data/val_set.zip`(약 130MB, git에 없음)을 USB로 옮겨 `vision/data/`에 풀기 → `vision/data/images/val`, `vision/data/labels/val` 확인
- [ ] `models/`에 `qwen3-0.6b-arduino-Q8_0.gguf` (약 610MB, 카톡에서 받은 것) USB로 넣기 (LLM 동시 실행 측정용)
- [ ] PC에서 미리 확인: `python vision/benchmark/benchmark.py --models models/best.pt models/best.onnx --runs 20`
- [ ] 챙길 것: 노트북 충전기, USB-C 케이블(노트북↔Jetson), 웹캠, 휴대폰 핫스팟

## 당일 순서

### 1. 연결 (10분)

Jetson 개발 키트는 USB-C로 노트북에 꽂으면 보통 `192.168.55.1`로 접속됩니다. 계정과 비밀번호는 학교에 확인하세요.

```bash
ssh <계정>@192.168.55.1
```

안 되면 모니터·키보드를 Jetson에 직접 연결합니다.

### 2. 환경 확인 (10분)

```bash
cat /etc/nv_tegra_release                                   # JetPack(L4T) 버전
python3 -c "import tensorrt; print(tensorrt.__version__)"   # TensorRT 버전
python3 -c "import torch; print(torch.__version__, torch.cuda.is_available())"
free -h
sudo nvpmodel -m 0 && sudo jetson_clocks                     # 최대 성능 모드 (측정 전 필수)
```

결과를 사진으로 찍어두세요. 보고서의 측정 환경에 씁니다.

### 3. 파일 복사 (10분, 노트북 PowerShell에서)

```powershell
scp -r jetson-safety-agent <계정>@192.168.55.1:~/
```

### 4. 패키지 설치 (20~40분, 인터넷 필요)

학교 와이파이가 막혀 있으면 휴대폰 핫스팟에 연결합니다.

```bash
cd ~/jetson-safety-agent
pip install ultralytics
```

2단계에서 `torch.cuda.is_available()`이 `True`가 아니면 JetPack 버전에 맞는 PyTorch를 설치합니다 ([Ultralytics Jetson 가이드](https://docs.ultralytics.com/guides/nvidia-jetson/)).

JetPack 6.1:
```bash
pip install https://github.com/ultralytics/assets/releases/download/v0.0.0/torch-2.10.0-cp310-cp310-linux_aarch64.whl
pip install https://github.com/ultralytics/assets/releases/download/v0.0.0/torchvision-0.25.0-cp310-cp310-linux_aarch64.whl
pip install https://github.com/ultralytics/assets/releases/download/v0.0.0/onnxruntime_gpu-1.23.0-cp310-cp310-linux_aarch64.whl
```
가이드에 torch 2.10용 cuDSS 설치 단계가 있으니 오류가 나면 가이드를 따르세요.

JetPack 5.1.2:
```bash
pip uninstall -y torch torchvision
pip install https://github.com/ultralytics/assets/releases/download/v0.0.0/torch-2.1.0a0+41361538.nv23.06-cp38-cp38-linux_aarch64.whl
pip install https://github.com/ultralytics/assets/releases/download/v0.0.0/torchvision-0.16.2+c6f3977-cp38-cp38-linux_aarch64.whl
pip install numpy==1.23.5
```

### 5. TensorRT 엔진 빌드 (20~40분)

```bash
python3 vision/export/build_trt.py --model models/best.pt
```

`models/best_fp32.engine`, `best_fp16.engine`, `best_int8.engine`이 생깁니다. 하나가 실패해도 나머지는 계속 빌드됩니다.
빌드를 기다리는 동안 다른 터미널에서 6단계를 진행하세요.

### 6. 웹캠 확인 (10분)

```bash
VISION_MODEL=models/best_fp16.engine python3 -m vision.detector --source 0
```

안전모를 쓰고 벗으면서 `helmet` 값이 바뀌는지 봅니다. SSH 접속 중에는 `--show`(화면 표시)를 쓰지 마세요.

### 7. 성능 측정 (20분)

```bash
python3 vision/benchmark/benchmark.py --models models/best.pt \
    models/best_fp32.engine models/best_fp16.engine models/best_int8.engine
```

결과: `vision/benchmark/results.md`, `results.json`

### 8. LLM 동시 실행 측정 (20분, llama.cpp가 있을 때)

다른 터미널에서 LLM을 띄워둔 채로 측정을 한 번 더 합니다.

```bash
# 터미널 1
llama-server -m models/qwen3-0.6b-arduino-Q8_0.gguf -ngl 99

# 터미널 2
python3 vision/benchmark/benchmark.py --models models/best_fp16.engine models/best_int8.engine \
    --out vision/benchmark/results_with_llm.md
tegrastats --interval 1000 | head -5 > vision/benchmark/tegrastats_with_llm.txt
```

llama.cpp가 설치되어 있지 않으면 B와 상의하세요. CUDA로 빌드하는 데 20~30분 걸립니다.

### 9. 결과 회수 (반납 전 필수, 노트북 PowerShell에서)

```powershell
scp -r <계정>@192.168.55.1:~/jetson-safety-agent/vision/benchmark ./jetson-safety-agent/vision/
scp <계정>@192.168.55.1:~/jetson-safety-agent/models/*.engine ./jetson-safety-agent/models/
```

엔진 파일은 **같은 보드, 같은 JetPack에서만** 동작합니다. 시연 때 같은 보드를 빌리면 다시 빌드하지 않아도 됩니다.

## 문제가 생기면

| 증상 | 해결 |
|---|---|
| INT8 빌드 실패 (TensorRT 10.3, JetPack 6 기본) | TensorRT 10.3은 INT8 빌드가 안 됩니다. cuda-keyring 저장소를 추가하고 `sudo apt-get install -y tensorrt`로 10.7 이상으로 올립니다 (가이드 FAQ 참고). 시간이 없으면 FP32·FP16만 측정하고 보고서에 "INT8은 TensorRT 버전 문제로 실패"라고 씁니다. |
| PyTorch 설치가 30분 넘게 막힘 | `trtexec`로 ONNX에서 바로 엔진을 만들고 속도만 측정합니다. `/usr/src/tensorrt/bin/trtexec --onnx=models/best.onnx --saveEngine=models/best_fp16.engine --fp16` (FP32는 `--fp16` 빼기). 출력의 `GPU Compute Time: mean`이 지연 시간입니다. 이 경우 정확도는 측정되지 않습니다. |
| 웹캠이 안 열림 | `ls /dev/video*`로 번호를 확인하고 `--source 1`처럼 바꿉니다. |
| 메모리 부족으로 종료 | LLM을 끄고 측정하거나 `--imgsz 480`으로 낮춥니다. |
| 엔진 빌드가 매우 느림 | 2단계의 `nvpmodel`, `jetson_clocks`를 실행했는지 확인합니다. |
