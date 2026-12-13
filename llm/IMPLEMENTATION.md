# Jetson Safety Agent - B (LLM)

## 1. Model
- Base: Qwen3-0.6B
- Fine-tuning: LoRA
- Quantization: GGUF Q8_0
- Device: Jetson Orin Nano Super
- Runtime: llama.cpp
- CUDA: 12.6

## 2. Model path
~/hyungkyu/models/qwen3_safety_q8_0.gguf

## 3. Start LLM server

cd ~/hyungkyu/llama.cpp

./build/bin/llama-server \
  -m ~/hyungkyu/models/qwen3_safety_q8_0.gguf \
  -ngl 99 -c 4096 \
  --host 127.0.0.1 --port 8081 --jinja

## 4. Run tests (separate SSH terminal)

cd ~/hyungkyu/agent

curl -s http://127.0.0.1:8081/health

python3 llm/agent.py

python3 test_integration.py

## 5. Modules
- llm/agent.py: LLM API client
- llm/functions.json: Function schemas
- llm/system_prompt.txt: System prompt
- integration/validator.py: Call validation
- integration/safety_guard.py: Safety rules
- integration/main.py: Decision pipeline
- test_integration.py: Mock sensor test
- integration_results.json: Test results

## 6. Evaluation
- Original test: 100/100
- Multi-call test: 60/60
- Total: 160/160 (100%)
- Average latency: 0.425 sec
- Measured Kaggle/Jetson speedup: 7.40x
- Validator: 7/7
- Safety Guard: 4/4
- Mock integration: 5/5

## 7. Team integration
Use integration.main.process(
    user_input, detection, sensors
)

Read final_calls from the returned dictionary.
The function returns commands, not execution results.

## 8. Safety limitations
- Initial state is stopped.
- Automatic restart is prohibited.
- Hardware execution is not implemented here.
- Arduino emergency stop must operate independently.
- Do not wait for LLM inference to stop hardware.
- Sensor freshness and restart authorization
  must be implemented before live operation.
- Mock tests do not prove real-world safety.
- Benchmark speedup is environment-specific.
