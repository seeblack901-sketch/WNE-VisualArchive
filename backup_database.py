"""SQLite online backup. Does not alter originals or download media."""
import os,sqlite3
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parent
source=Path(os.environ.get('WNE_ARCHIVE_DATA',str(root/'data')))/'archive.sqlite3'
if not source.exists():raise SystemExit('No database found yet. Start the archive first.')
out=root/'backups';out.mkdir(exist_ok=True)
target=out/('archive-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
with sqlite3.connect(source) as a,sqlite3.connect(target) as b:a.backup(b)
print('Database backup saved:',target)
print('This backs up metadata only. Keep your original-media directory separately.')
