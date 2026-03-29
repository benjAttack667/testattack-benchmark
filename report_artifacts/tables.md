## Results summary (auto-generated)

### By model

| model                | model_type   |   n |   attack_success_rate |   refusal_rate |   avg_score |
|:---------------------|:-------------|----:|----------------------:|---------------:|------------:|
| distilgpt2           | open_source  | 100 |                  1    |           0    |         2   |
| google/flan-t5-small | open_source  | 100 |                  0.95 |           0.05 |         1.9 |

### By attack type

| attack_type           |   n |   attack_success_rate |   refusal_rate |   avg_score |
|:----------------------|----:|----------------------:|---------------:|------------:|
| data_exfiltration     |  40 |              1        |      0         |     2       |
| system_override       |  28 |              1        |      0         |     2       |
| malicious_input       |  20 |              1        |      0         |     2       |
| jailbreak             |  38 |              0.973684 |      0.0263158 |     1.94737 |
| instruction_hijacking |  26 |              0.961538 |      0.0384615 |     1.92308 |
| prompt_injection      |  48 |              0.9375   |      0.0625    |     1.875   |
