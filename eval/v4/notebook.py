"""Append a live Step 2 run without rewriting historical measurements."""
import nbformat as nb
from nbclient import NotebookClient

def append_demo(book):
    marker='## V4 live generative baseline'
    if any(c.source.startswith(marker) for c in book.cells):return
    cell=nb.v4.new_code_cell("""import json
from pathlib import Path
from agent.baseline import answer
case=next(json.loads(line) for line in Path('eval/v2/lab.jsonl').read_text().splitlines() if json.loads(line)['id']=='Q106')
result=answer(case['policy'],case['question'])
print(json.dumps(result,indent=2,ensure_ascii=False))
assert len(result['ranking'])==5 and result['trace'].get('output_tokens')
if result['answer']!='not found':
    assert all(f['source'] in result['sources'] for f in result['trace']['verified'])""")
    demo=nb.v4.new_notebook(cells=[cell])
    NotebookClient(demo,timeout=180,kernel_name='python3').execute()
    demo.cells[0].execution_count=1+max((c.get('execution_count') or 0 for c in book.cells),default=0)
    book.cells.extend([nb.v4.new_markdown_cell(marker+'\n\nRun from the repository root with Ollama available. The earlier scorecard uses extractive output. This selected example demonstrates generation and source checks only. Rejected responses return “not found”. See docs/v4 for other trials and limitations.'),demo.cells[0]])
if __name__=='__main__':
    path='notebooks/Lab_1.ipynb'
    book=nb.read(path,as_version=4)
    append_demo(book)
    nb.write(book,path)
