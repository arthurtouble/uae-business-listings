"""List the listings whose descriptions have not been read for figures yet.
Usage: python ai_todo.py OUT_DIR AI_DIR  -> writes OUT_DIR/ai_todo.jsonl and prints how many."""
import glob, json, sys
out_dir, ai_dir = sys.argv[1].rstrip('/') + '/', sys.argv[2].rstrip('/') + '/'
done = set()
for fn in glob.glob(ai_dir + 'out_*.jsonl'):
    for line in open(fn):
        try: done.add(json.loads(line)['id'])
        except Exception: pass
todo = [x for x in json.load(open(out_dir + 'ai_input.json')) if x['id'] not in done]
with open(out_dir + 'ai_todo.jsonl', 'w') as f:
    for x in todo: f.write(json.dumps(x, ensure_ascii=False) + '\n')
print(len(todo))
