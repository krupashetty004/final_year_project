"""Explicit public model acquisition for isolated research only; never called by API."""
import argparse
from pathlib import Path
from huggingface_hub import snapshot_download

MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
REVISION='e8f8c211226b894fcb81acc59f3b34ba3efd5f42'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    directory=args.output.resolve()
    if directory.exists():raise SystemExit('Choose a new empty model directory')
    snapshot_download(repo_id=MODEL,revision=REVISION,local_dir=directory,
        allow_patterns=['*.json','model.safetensors','sentencepiece.bpe.model','README.md'],
        token=False)
    if not (directory/'model.safetensors').is_file():raise SystemExit('Expected safe model weights not found')
    print('Public checkpoint revision:',REVISION)
if __name__=='__main__':main()
