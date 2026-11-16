"""Create a random tiny model; this validates plumbing, not model quality."""
import json
from pathlib import Path
import torch
from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

root = Path(__file__).resolve().parents[1]
destination = root / 'artifacts/tiny-llama'
words = ['<pad>', '<unk>', '<s>', '</s>', 'user', 'assistant', 'Hello', 'world', 'Good', 'morning', 'Translate', ':', '.', 'Hi']
backend = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token='<unk>'))
backend.pre_tokenizer = pre_tokenizers.Whitespace()
tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, unk_token='<unk>', bos_token='<s>', eos_token='</s>', pad_token='<pad>', model_max_length=256)
tokenizer.chat_template = "{% for message in messages %}{{ message['role'] + ': ' + message['content'] + '</s>' }}{% endfor %}{% if add_generation_prompt %}{{ 'assistant: ' }}{% endif %}"
tokenizer.save_pretrained(destination)
torch.manual_seed(42)
model = LlamaForCausalLM(LlamaConfig(vocab_size=len(words), hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2, max_position_embeddings=256, bos_token_id=2, eos_token_id=3, pad_token_id=0))
model.save_pretrained(destination)
records = [{'messages': [{'role': 'user', 'content': 'Hello world'}, {'role': 'assistant', 'content': 'Good morning.'}]} for _ in range(16)]
for name, rows in [('smoke-train', records), ('smoke-eval', records[:4])]:
    (root / 'data' / (name + '.jsonl')).write_text(''.join(json.dumps(row) + '\n' for row in rows))
base = dict(model=str(destination), model_type='llama', template='default', dataset=['data/smoke-train.jsonl'], val_dataset=['data/smoke-eval.jsonl'], tuner_type='lora', target_modules=['q_proj', 'v_proj'], lora_rank=4, lora_alpha=8, torch_dtype='bfloat16', attn_impl='eager', max_length=64, max_steps=3, per_device_train_batch_size=1, per_device_eval_batch_size=1, gradient_accumulation_steps=1, learning_rate=1e-4, save_steps=1, eval_steps=1, logging_steps=1, save_total_limit=3, report_to=['none'], dataset_num_proc=1, dataloader_num_workers=0, gradient_checkpointing=True, add_version=False)
for mode, backend_name in [('ddp', None), ('zero2', 'zero2'), ('zero3', 'zero3'), ('qlora', None)]:
    cfg = dict(base, output_dir='runs/smoke-' + mode)
    if backend_name:
        cfg['deepspeed'] = backend_name
    if mode == 'qlora':
        cfg.update(quant_method='bnb', quant_bits=4)
    (root / 'configs' / ('smoke-' + mode + '.json')).write_text(json.dumps(cfg, indent=2))
print('Created local random model, synthetic data and smoke configs.')
