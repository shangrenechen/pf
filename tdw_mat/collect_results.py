import json
import os

# 读取PF Rule结果
pf_rule_file = 'results_pf_rule_pf/eval_result.json'
pf_rule_results = {}
if os.path.exists(pf_rule_file):
    with open(pf_rule_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
        for ep in data.get('episodes', []):
            ep_id = ep.get('episode')
            pf_rule_results[ep_id] = {
                'finish': ep.get('finish', 0),
                'total': ep.get('total', 10),
                'completion_rate': ep.get('completion_rate', 0.0),
                'steps': ep.get('steps', 0),
                'episode_time': ep.get('episode_time', 0.0)
            }

# 读取PF Debug结果（从各个episode目录）
pf_debug_results = {}
debug_dir = 'results_pf_debug_pf'
episodes = [0, 1, 2, 3, 11, 17, 18, 21, 22, 23]

for ep in episodes:
    ep_file = f'{debug_dir}/{ep}/result_episode.json'
    if os.path.exists(ep_file):
        try:
            with open(ep_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                pf_debug_results[ep] = {
                    'finish': data.get('finish', 0),
                    'total': data.get('total', 10),
                    'completion_rate': data.get('completion_rate', 0.0),
                    'steps': data.get('steps', 0),
                    'episode_time': data.get('episode_time', 0.0)
                }
        except Exception as e:
            print(f"Error reading {ep_file}: {e}")

# 也尝试读取eval_result.json
debug_eval_file = f'{debug_dir}/eval_result.json'
if os.path.exists(debug_eval_file):
    with open(debug_eval_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
        for ep in data.get('episodes', []):
            ep_id = ep.get('episode')
            if ep_id not in pf_debug_results:
                pf_debug_results[ep_id] = {
                    'finish': ep.get('finish', 0),
                    'total': ep.get('total', 10),
                    'completion_rate': ep.get('completion_rate', 0.0),
                    'steps': ep.get('steps', 0),
                    'episode_time': ep.get('episode_time', 0.0)
                }

print("PF Rule Results:")
for ep in sorted(pf_rule_results.keys()):
    r = pf_rule_results[ep]
    print(f"  Episode {ep}: finish={r['finish']}, total={r['total']}, rate={r['completion_rate']:.1%}")

print("\nPF Debug Results:")
for ep in sorted(pf_debug_results.keys()):
    r = pf_debug_results[ep]
    print(f"  Episode {ep}: finish={r['finish']}, total={r['total']}, rate={r['completion_rate']:.1%}")

# 输出为JSON格式便于使用
output = {
    'pf_rule': pf_rule_results,
    'pf_debug': pf_debug_results
}
with open('collected_results.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print("\n结果已保存到 collected_results.json")

