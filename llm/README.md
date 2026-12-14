# LLM (B)

함수 호출용 Qwen3 0.6B LoRA 파인튜닝과 Jetson 배포

## 함수 정의

[functions.json](functions.json)

## 데이터

지시문-함수 호출 데이터 600건 이상: [dataset/](dataset/)

## 파인튜닝

Colab LoRA → GGUF 변환 → llama.cpp 배포

## 평가

튜닝 전후 함수 호출 정확도: [eval/](eval/)
