"""Copy the exact canonical retrieval implementation into the build context."""
from pathlib import Path
from shutil import copyfile

here = Path(__file__).resolve().parent
source = here.parent.parent / 'web' / 'vercel-office' / 'scientific_knowledge.py'
copyfile(source, here / 'scientific_knowledge.py')

# Use only a verifier of a separately generated 384-bit random bearer key.
# No API credential is needed or embedded in the deployment build.
import os
import re
verifier = os.environ.get('FERMYON_RANKING_KEY_SHA256', '')
if not re.fullmatch(r'[0-9a-f]{64}', verifier):
    raise SystemExit('FERMYON_RANKING_KEY_SHA256 must be a SHA-256 verifier')
(here / 'auth_digest.py').write_text(f'RANKING_KEY_SHA256 = {verifier!r}\n', encoding='utf-8')
